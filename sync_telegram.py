"""Compare the stickers with the published Telegram pack and optionally update it."""

import argparse
import asyncio
import gzip
import json
import os
from pathlib import Path
from typing import NamedTuple

from telethon import TelegramClient, utils
from telethon.errors import RPCError
from telethon.sessions import StringSession
from telethon.tl.functions.messages import GetStickerSetRequest, UploadMediaRequest
from telethon.tl.functions.stickers import (
    AddStickerToSetRequest,
    ChangeStickerPositionRequest,
    ChangeStickerRequest,
    ReplaceStickerRequest,
)
from telethon.tl.types import (
    Document,
    DocumentAttributeSticker,
    InputMediaUploadedDocument,
    InputPeerSelf,
    InputStickerSetEmpty,
    InputStickerSetItem,
    InputStickerSetShortName,
)

from build_tgs import build

ROOT = Path(__file__).resolve().parent
PACK = "ferris_rs"


class Sticker(NamedTuple):
    tgs: bytes
    emoji: tuple[str, ...]
    document: Document | None = None

    def animation(self):
        return json.loads(gzip.decompress(self.tgs))

    def emoji_set(self):
        # Telegram drops the variation selectors of some emoji.
        return {emoji.replace("\ufe0f", "") for emoji in self.emoji}


class Change(NamedTuple):
    slug: str
    sticker: Sticker
    published: Sticker | None

    def emoji_only(self):
        return self.published is not None and self.sticker.animation() == self.published.animation()

    def __str__(self):
        if self.published is None:
            return f"add {self.slug}"
        if self.emoji_only():
            return f"set emoji {self.slug}: {' '.join(self.published.emoji)} → {' '.join(self.sticker.emoji)}"
        return f"replace {self.slug}"


class Move(NamedTuple):
    slug: str
    previous: str | None
    position: int
    document: Document | None

    def __str__(self):
        return f"move {self.slug} " + (f"after {self.previous}" if self.previous else "to the front")


def match(local, remote):
    """Map each local sticker to its index in the pack, or to None if it is new.

    Stickers are matched by animation. Changed animations are matched by emoji.
    """
    unmatched = dict(enumerate(remote))
    indexes = dict.fromkeys(local)
    for slug, sticker in local.items():
        animation = sticker.animation()
        for index, candidate in unmatched.items():
            if candidate.animation() == animation:
                indexes[slug] = index
                del unmatched[index]
                break
    for slug, sticker in local.items():
        if indexes[slug] is not None:
            continue
        candidates = [index for index, other in unmatched.items() if sticker.emoji_set() & other.emoji_set()]
        if len(candidates) > 1:
            positions = ", ".join(str(index + 1) for index in candidates)
            raise ValueError(f"{slug} matches several stickers in the pack: {positions}")
        if candidates:
            indexes[slug] = candidates[0]
            del unmatched[candidates[0]]
    if unmatched:
        unknown = ", ".join(f"{index + 1} {' '.join(sticker.emoji)}" for index, sticker in unmatched.items())
        raise ValueError(f"The pack contains unknown stickers: {unknown}")
    return indexes


def plan_moves(current, target):
    """List the fewest moves that sort the current slugs into the target order, as (slug, previous, position)."""
    chains = {}
    for rank in map(target.index, current):
        chains[rank] = max((chains[other] for other in chains if other < rank), key=len, default=[]) + [rank]
    unmoved = max(chains.values(), key=len, default=[])
    order = list(current)
    moves = []
    for rank, slug in enumerate(target):
        if rank not in unmoved:
            previous = target[rank - 1] if rank else None
            order.remove(slug)
            position = order.index(previous) + 1 if previous else 0
            order.insert(position, slug)
            moves.append((slug, previous, position))
    return moves


def plan(local, remote):
    """List the content changes and the moves that bring the remote stickers up to date."""
    indexes = match(local, remote)
    published = {slug: None if index is None else remote[index] for slug, index in indexes.items()}
    changes = [
        Change(slug, sticker, published[slug])
        for slug, sticker in local.items()
        if not (other := published[slug])
        or sticker.animation() != other.animation()
        or sticker.emoji_set() != other.emoji_set()
    ]
    # Telegram adds new stickers at the end.
    current = sorted(local, key=lambda slug: len(remote) if indexes[slug] is None else indexes[slug])
    moves = [
        Move(slug, previous, position, published[slug] and published[slug].document)
        for slug, previous, position in plan_moves(current, list(local))
    ]
    return changes, moves


def load_local():
    """Build the stickers from their sources, so that an outdated export cannot replace newer stickers."""
    details = json.loads((ROOT / "stickers.json").read_text(encoding="utf-8"))
    stickers = {}
    for source in sorted((ROOT / "animations").glob("*.json")):
        slug = source.stem.partition("-")[2]
        emoji = details.get(slug, {}).get("emoji")
        if not emoji:
            raise ValueError(f"Add the emoji of {slug} to stickers.json")
        stickers[slug] = Sticker(build(source), tuple(emoji))
    return stickers


def environment(*names):
    if missing := [name for name in names if not os.environ.get(name)]:
        raise ValueError("Set these environment variables: " + ", ".join(missing))
    return [os.environ[name] for name in names]


def connect(api_id, api_hash, session=""):
    return TelegramClient(StringSession(session), int(api_id), api_hash, receive_updates=False)


async def fetch_pack(client):
    pack = await client(GetStickerSetRequest(InputStickerSetShortName(PACK), hash=0))
    if not pack.set.creator:
        raise ValueError(f"This Telegram account does not own {PACK}")
    return [
        Sticker(
            await client.download_media(document, file=bytes),
            tuple(entry.emoticon for entry in pack.packs if document.id in entry.documents),
            document,
        )
        for document in pack.documents
    ]


async def upload(client, slug, sticker):
    emoji = "".join(sticker.emoji)
    file = await client.upload_file(sticker.tgs, file_name=f"{slug}.tgs")
    attributes = [DocumentAttributeSticker(emoji, InputStickerSetEmpty())]
    media = InputMediaUploadedDocument(file, "application/x-tgsticker", attributes)
    uploaded = await client(UploadMediaRequest(InputPeerSelf(), media))
    # Telethon does not convert documents that are nested in other objects.
    return InputStickerSetItem(utils.get_input_document(uploaded.document), emoji)


async def apply(client, step):
    if isinstance(step, Move):
        await client(ChangeStickerPositionRequest(step.document, step.position))
        return
    slug, sticker, published = step
    if step.emoji_only():
        await client(ChangeStickerRequest(published.document, emoji="".join(sticker.emoji)))
    elif published:
        await client(ReplaceStickerRequest(published.document, await upload(client, slug, sticker)))
    else:
        await client(AddStickerToSetRequest(InputStickerSetShortName(PACK), await upload(client, slug, sticker)))


async def publish(client, steps):
    for step in steps:
        try:
            await apply(client, step)
        except (OSError, RPCError) as exc:
            raise ValueError(f"Could not {step}: {exc}") from exc
        print(step, flush=True)


async def sync(client, local, apply_changes):
    # Entering the client as a context manager would start an interactive login for an invalid session.
    await client.connect()
    try:
        if not await client.is_user_authorized():
            raise ValueError("The Telegram session is not valid. Use --login to create a new one")
        changes, moves = plan(local, await fetch_pack(client))
        if not changes and not moves:
            print(f"{PACK} is up to date")
            return
        if not apply_changes:
            print(*changes, *moves, sep="\n")
            return
        if changes:
            await publish(client, changes)
            # Moves need the documents of the added and replaced stickers.
            changes, moves = plan(local, await fetch_pack(client))
        if moves and not changes:
            await publish(client, moves)
            changes, moves = plan(local, await fetch_pack(client))
        if changes or moves:
            raise ValueError("The pack still differs: " + ", ".join(map(str, changes + moves)))
    finally:
        await client.disconnect()


async def login(client):
    async with client:
        print(client.session.save())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="publish the listed changes")
    mode.add_argument("--login", action="store_true", help="log in interactively and print the session for TELEGRAM_SESSION")
    args = parser.parse_args()
    try:
        if args.login:
            asyncio.run(login(connect(*environment("TELEGRAM_API_ID", "TELEGRAM_API_HASH"))))
        else:
            client = connect(*environment("TELEGRAM_API_ID", "TELEGRAM_API_HASH", "TELEGRAM_SESSION"))
            asyncio.run(sync(client, load_local(), args.apply))
    except (OSError, ValueError, RPCError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
