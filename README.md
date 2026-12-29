# MediaExtract

[Version française](README.fr.md)

<img src="static/img/icon.png" alt="MediaExtract logo" width="96">

**Videos and music, the way you want them, where you want them.**

MediaExtract is a free, open source application for Windows and Linux. It saves videos, audio and images from more than 1,800 sites. Before downloading, it shows what you will get: estimated size, resolution, codecs, compatible devices and folder.

Created and developed by **Jessy Piacentini** · Published by **Piacentini Labs** · Version **1.0.0** · **GPL-3.0-only**

The user interface is in French only.

![Choosing a format in MediaExtract](docs/images/apercu.png)

## Download

Four editions, in the [latest release](https://github.com/piacentini-labs/mediaextract/releases/latest):

| System | Installed edition | Portable edition |
|---|---|---|
| Windows 10 and 11, 64-bit | `MediaExtract-1.0.0-Windows-installeur.exe` | `MediaExtract-1.0.0-Windows-portable.zip` |
| Linux 64-bit (Ubuntu 24.04, Debian 12 or later) | `MediaExtract-1.0.0-Linux-amd64.deb` | `MediaExtract-1.0.0-Linux-portable-x86_64.tar.gz` |

If Windows 11 blocks the installer (Smart App Control), use the portable edition: it runs on the official Python build, signed by its publisher. It can then install itself: Paramètres › Général › « Installer sur cet ordinateur ».

## Features

- **Choose everything**: video with or without sound, or audio only; quality, format, codecs, bitrate and language.
- **"À la sortie" panel**: estimated size and file details before downloading, then a check of the actual file.
- **Sorted by type**: videos, music and pictures go to their usual folders. Pick a USB stick or another folder at any time.
- **50 links at once**, in groups: each group has its own folder and format. From 1 to 10 downloads at a time.
- **Playlists**, channel subscriptions, excerpts, subtitles and scheduling.
- **Conversion**, and **compression** to a target size.
- **Built-in browser** with download buttons, and a library of saved files.

## Documentation

- [User guide](docs/user-guide.en.md) ([PDF](docs/pdf/MediaExtract-1.0.0-Guide-EN.pdf)): installation, downloads, troubleshooting, FAQ
- [Building from source](BUILD.md) · [Privacy](PRIVACY.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

## The story

I have had this software in mind for several years. For two years I built and improved it for my own use. I then decided to recreate it from scratch, with new features and today's technologies, and to put it online.

— Jessy Piacentini

## Responsible use

Only download what you are allowed to copy: your own content, freely licensed works, or with the author's permission. Also follow the terms of the sites. You are responsible for what you download. MediaExtract is not affiliated with any supported site.

## Known limitations

- French user interface only.
- Files carry no publisher signature: Windows may show a warning or block the installer. See the [code signing policy](CODE_SIGNING.md).
- The announced size is an estimate, less accurate for excerpts and converted audio.
- Sites change often: a download may fail until the engine updates, which happens automatically.
- The window opens in Edge, Chrome, Chromium or Brave. With Firefox it opens in a tab, without the built-in browser.

## License and credits

Copyright © 2026 Jessy Piacentini. Free software under [GPL-3.0-only](LICENSE), without any warranty. Third-party components keep their own licenses: [licences/COMPOSANTS.md](licences/COMPOSANTS.md). The license does not cover the logos. See also [CREDITS.md](CREDITS.md).
