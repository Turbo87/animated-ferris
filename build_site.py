"""Build the landing page from the exported stickers, stickers.json and the sources in site/."""

import argparse
import gzip
import json
from pathlib import Path
import shutil

from rlottie_python import LottieAnimation

from export import framing, sticker_sources

ROOT = Path(__file__).resolve().parent


def load_stickers(exports):
    details = json.loads((ROOT / "stickers.json").read_text(encoding="utf-8"))
    sources = {stem.partition("-")[2]: raw for stem, raw in sticker_sources(exports / "tgs")}
    if missing := sources.keys() - details.keys():
        raise ValueError("Add these stickers to stickers.json: " + ", ".join(sorted(missing)))
    if unknown := details.keys() - sources.keys():
        raise ValueError("stickers.json lists stickers without an animation: " + ", ".join(sorted(unknown)))
    return [(slug, raw, details[slug]) for slug, raw in sources.items()]


def add_sticker(exports, output, slug, raw, details):
    source = gzip.decompress(raw).decode("utf-8")
    doc = json.loads(source)
    count = round(doc["op"] - doc["ip"])
    with LottieAnimation.from_data(data=source) as animation:
        box = framing(animation, count)
    (output / "vector" / f"{slug}.json").write_text(source, encoding="utf-8")
    gif = shutil.copy(exports / "gifs" / "messages" / f"ferris-{slug}.gif", output / "gif")
    mp4 = shutil.copy(exports / "videos" / "mp4" / f"ferris-{slug}.mp4", output / "mp4")
    left, top, right, bottom = box
    return {
        "slug": slug,
        "name": details["name"],
        "stillFrame": int(count * details.get("still", 0.5)),
        "viewBox": [left, top, right - left, bottom - top],
        "size": {"gif": Path(gif).stat().st_size, "mp4": Path(mp4).stat().st_size},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", type=Path, help="directory with the tgs/, gifs/ and videos/ exports")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        sources = load_stickers(args.exports)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
    shutil.copytree(ROOT / "site", args.output, dirs_exist_ok=True)
    for folder in ("vector", "gif", "mp4"):
        (args.output / folder).mkdir(exist_ok=True)
    stickers = [add_sticker(args.exports, args.output, *source) for source in sources]
    data = json.dumps(stickers, ensure_ascii=False, indent=2)
    (args.output / "stickers.js").write_text(f"const STICKERS = {data};\n", encoding="utf-8")
    print(f"Wrote {len(stickers)} stickers to {args.output}")


if __name__ == "__main__":
    main()
