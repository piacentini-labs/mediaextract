# User guide

The user interface is in French. This guide gives the French labels.

## Install

| Edition | What to do |
|---|---|
| Windows installed | Open `MediaExtract-1.0.0-Windows-installeur.exe`. No administrator rights are needed. |
| Windows portable | Extract the whole ZIP, then open `MediaExtract.exe`. |
| Linux installed | `sudo apt install ./MediaExtract-1.0.0-Linux-amd64.deb`, then open MediaExtract from your applications. |
| Linux portable | Extract the archive, then run `./MediaExtract.sh`. Python 3.11 or later is required. |

The files are not signed by the publisher, so Windows may show a warning. If Windows 11 Smart App Control blocks the installer, keep that protection on and use the portable edition. To install it afterwards like a regular program: Paramètres › Général › « Installer sur cet ordinateur ».

### Check your download

Each release includes `SHA256SUMS.txt`. In PowerShell, compare the value shown with the one in that file:

```
Get-FileHash .\MediaExtract-1.0.0-Windows-portable.zip -Algorithm SHA256
```

## Download a video or audio

1. Copy the address of the page that contains the video or audio.
2. In **Télécharger**, paste with Ctrl+V. The analysis starts.
3. Choose **Vidéo + son** (video with sound), **Vidéo sans le son** (no sound) or **Son seul** (audio only).
4. Choose the quality. Each tile shows its size.
5. Leave the format and codecs on « Automatique », or choose them.
6. Read the **À la sortie** panel, then click **Télécharger**.

![Choosing a format](images/apercu.png)

### Which format?

| Need | Suggested choice |
|---|---|
| Play anywhere: phone, TV, computer | MP4 |
| Best picture | « Maximale » quality, MKV |
| Music that plays anywhere | Audio only, MP3 |
| Original audio, no added loss | Audio only, « Son d'origine » |
| Audio editing | WAV or FLAC |

The panel tells you when a conversion is needed, which takes longer. The size is an estimate, less accurate for excerpts and converted audio.

## Choose the folder

By default, videos go to your Videos folder, audio to Music and pictures to Pictures. Change these folders in Paramètres › Général.

For a single order, click the folder button in the « À la sortie » panel and pick a USB stick or another folder. If the stick is missing, MediaExtract tells you before starting.

## Download many links

Paste all your links, one per line. Duplicates are ignored. Then create groups, each with its own folder and format.

![Links sorted into groups](images/groupes.png)

You can also write the groups in the pasted text. A line starting with `#` names the group, and `>` sets its folder:

```
# Music > E:\Car
https://example.org/song-1
https://example.org/song-2
# Videos
https://example.org/video-1
```

Finally choose the pace: one after another, or 3, 5 or 10 at a time. You can keep using the application meanwhile.

## Follow and find your files

**File d'attente** (queue) shows progress, speed and time left. You can pause, resume or cancel. « Afficher le fichier » opens the folder with the file selected.

**Bibliothèque** (library) gathers the saved files, to play, rename or move to the bin.

## Convert and compress

- **Conversion** changes the format of a file on your computer: MP4, MKV, MP3, FLAC, animated GIF and more.
- **Compresseur** reduces a video to a target size, for example for email.

## Your data

| Edition | Settings folder |
|---|---|
| Windows installed | `%LOCALAPPDATA%\MediaExtract` |
| Linux installed | `~/.local/share/MediaExtract` |
| Portable | `Donnees`, next to the program |

To update a portable edition, replace the program and keep the `Donnees` folder. Site logins made in the built-in browser stay on the computer without extra encryption: do not lend a stick that contains this folder.

## Troubleshooting

| Problem | Solution |
|---|---|
| A download fails | Paramètres › Moteurs: update yt-dlp, then try again. Sites change often. |
| The video requires a login | Log in to the site in the built-in browser (Navigateur), then try again. |
| The USB stick is not found | Plug it in again. Windows may have given it another letter. |
| File too large for the stick | FAT32 sticks refuse files over 4 GB. Choose a lower quality or another drive. |
| Windows blocks the installer | Use the portable edition. |
| Anything else | File d'attente › ⋮ › « Journal détaillé » shows the exact message. |

## FAQ

**Is it free?** Yes. MediaExtract is free software, with no ads and no account.

**Is it legal?** The software is, but its use depends on the content. Only download what you are allowed to copy, and follow the terms of the sites.

**Does the publisher know what I download?** No. MediaExtract sends nothing to Piacentini Labs.

## Author and license

Creator and developer: **Jessy Piacentini**. Publisher: Piacentini Labs. Copyright © 2026 Jessy Piacentini. Free software under GPL-3.0-only, without any warranty.

Source code and downloads: [github.com/piacentini-labs/mediaextract](https://github.com/piacentini-labs/mediaextract)
