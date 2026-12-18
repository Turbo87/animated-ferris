# Animated Ferris

Animated Ferris is a pack of 24 wordless animated Telegram stickers featuring Ferris the crab. This repository contains the vector sources and the scripts that build the Telegram stickers, Slack GIFs, videos and the pack icon. [Browse and download the stickers](https://turbo87.github.io/animated-ferris/) or [add them to Telegram](https://t.me/addstickers/ferris_rs).

| | Sticker | Emoji |
|---|---|---|
| 01 | Hello | 👋 🙋 🦀 |
| 02 | Love | ❤️ 🥰 💖 🤗 |
| 03 | Hooray | 🎉 🎊 🙌 |
| 04 | Side-eye | 👀 |
| 05 | Phew | 😅 😮‍💨 |
| 06 | Sleepy | 😴 💤 🥱 😪 |
| 07 | Ship it | 📦 🚢 🚚 ✅ |
| 08 | Joy | 😂 🤣 😆 |
| 09 | Investigating | 🔎 🔍 🕵️ 🧐 |
| 10 | Freezing | 🥶 ❄️ 🧊 |
| 11 | Gotta go | 🏃 💨 |
| 12 | Popcorn | 🍿 🎬 |
| 13 | Thank you | 🙏 🙇 |
| 14 | Heart eyes | 😍 😻 💕 |
| 15 | Dizzy | 😵‍💫 😵 🥴 |
| 16 | Cool | 😎 🕶️ |
| 17 | Ugly cry | 😭 😢 😿 |
| 18 | Mind blown | 🤯 |
| 19 | Party horn | 🥳 |
| 20 | Shrug | 🤷 🤷‍♀️ 🤷‍♂️ |
| 21 | Moon | 🌕 🌙 🌝 |
| 22 | Rocket | 🚀 |
| 23 | Astronaut | 🧑‍🚀 👩‍🚀 👨‍🚀 🤩 |
| 24 | Heads up | 👷 ⚠️ 🚧 🦺 |

## Sources

Each numbered JSON document in `animations/` contains the complete vector drawing, keyframes, easing and timing of one sticker. Open it in [Glaxnimate](https://docs.glaxnimate.org/en/formats.html) or a text editor. The `fr` field is the frame rate, `ip` is the first frame and `op` is the exclusive end frame. At 60 fps, 168 frames make a 2.8-second loop and 180 frames make a 3-second loop. Use only the shape and animation features that [Telegram supports](https://core.telegram.org/stickers#animated-stickers-and-emoji).

The SVGs in `artwork/` are the starting poses, based on Karen Rustad Tölva's Flat, Happy and Gesturing Ferris drawings, which are dedicated to the public domain. [Ferris artwork gallery](https://rustacean.net/)

## Build

The scripts run with [uv](https://docs.astral.sh/uv/) and write everything to `dist/`.

```sh
uv run build_tgs.py
uv run export.py dist/tgs dist/gifs
uv run export_videos.py dist/tgs dist/videos
uv run export_icon.py dist/tgs dist/pack-icon.png
uv run build_site.py dist dist/site
```

`build_tgs.py` compacts each JSON document and compresses it with gzip into a `.tgs` sticker. Run `gzip -dc dist/tgs/12-popcorn.tgs | python3 -m json.tool` to inspect one.

`export.py` renders two sets of transparent GIFs. Use the larger `messages/` files for Slack attachments and the smaller `emoji/` files for Slack custom emoji. Emoji that would exceed the Slack size limit use a lower frame rate and fewer colors.

`export_videos.py` needs FFmpeg and ffprobe with the libvpx-vp9 and libx264 encoders. It writes transparent VP9 video to `webm/` and H.264 video on a warm off-white background to `mp4/`. Use `--only popcorn` to render a single sticker and `--format mp4` to export a single format.

`export_icon.py` renders a static waving Ferris as a 100 × 100 PNG for the pack icon.

`build_site.py` assembles the landing page from the other exports, `stickers.json` and the page sources in `site/`. Preview it with `python3 -m http.server --directory dist/site`. Every push to `main` deploys the page to GitHub Pages. Pull requests run the same build without deploying it and provide the page as an artifact that can be downloaded for one day.

## Add a sticker

1. Add the animation to `animations/`. Its filename consists of the next number and a short name, such as `24-wink.json`.
2. Add the short name, the display name and the emoji to `stickers.json`, such as `"wink": {"name": "Wink", "emoji": ["😉", "😜"]}`. List the best match first and do not use an emoji for more than one sticker. The landing page uses the middle frame as the thumbnail. Set `still` to a value from 0 up to 1 to choose another point in the loop.
3. Add the sticker to the table at the top of this README.

## Update the Telegram pack

`sync_telegram.py` builds the stickers from `animations/` and lists the differences from the published pack. Add `--apply` to publish them. The pack uses the same order as the numbers in `animations/`.

```sh
uv run sync_telegram.py
uv run sync_telegram.py --apply
```

The script reads these environment variables:

- `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` are the values from [my.telegram.org](https://my.telegram.org/apps).
- `TELEGRAM_SESSION` is the login of the account that owns the pack. Set the other two variables and run `uv run sync_telegram.py --login` to log in and print it. Keep it secret, because it grants full access to the account.

## License

Like the original Ferris artwork, this project is dedicated to the public domain under [CC0 1.0](LICENSE).
