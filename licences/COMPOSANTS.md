# Composants de tiers

MediaExtract est livré avec ces programmes, utilisés tels quels et séparément :

| Composant | Rôle | Licence | Source |
|---|---|---|---|
| Python (éditions Windows) | exécution du programme | PSF-2.0 | https://www.python.org |
| FFmpeg et ffprobe (sauf .deb) | assemblage, conversion | GPL-3.0 | https://ffmpeg.org — Windows : https://www.gyan.dev/ffmpeg/builds — Linux : https://johnvansickle.com/ffmpeg |
| Deno | défis JavaScript de YouTube | MIT | https://deno.com |
| yt-dlp | lecture des sites | Unlicense | https://github.com/yt-dlp/yt-dlp |
| yt-dlp-ejs | défis JavaScript de YouTube | Unlicense, MIT, ISC | https://github.com/yt-dlp/ejs |
| Flask, Werkzeug, Jinja2, Click, ItsDangerous, MarkupSafe | interface locale | BSD-3-Clause | https://palletsprojects.com |
| Requests, urllib3, idna, charset-normalizer, certifi, PySocks | réseau | Apache-2.0, MIT, BSD, MPL-2.0 | https://pypi.org |
| Beautiful Soup, soupsieve | lecture des pages | MIT | https://pypi.org |
| openpyxl, et-xmlfile | lecture des classeurs Excel | MIT | https://pypi.org |
| blinker, typing_extensions | outils de Flask et de Beautiful Soup | MIT, PSF-2.0 | https://pypi.org |
| websockets | pilotage de la fenêtre | BSD-3-Clause | https://pypi.org |
| mutagen | pochettes et titres | GPL-2.0-or-later | https://github.com/quodlibet/mutagen |

Tous ces composants sont gratuits et sous licence libre. FFmpeg est compilé sans composant « non libre ».

**Une exception sous Windows** : `vcruntime140.dll` et `vcruntime140_1.dll`, de Microsoft, sont livrés avec le Python officiel. Ils sont gratuits et redistribuables, mais leur code n'est pas ouvert.

**Formats et brevets** : MP4, H.264, H.265 et AAC sont des formats, pas des logiciels. Les outils qui les lisent ici sont libres, mais des brevets peuvent couvrir certains formats dans certains pays. AV1, VP9, Opus, Vorbis et FLAC sont conçus pour être utilisés sans redevance.

*All these components are free and open source, except two Microsoft runtime files shipped with official Python for Windows, which are free to redistribute. Some formats, such as H.264, H.265 and AAC, may be covered by patents in some countries.*

Les textes de licence fournis par ces composants sont dans ce dossier.
