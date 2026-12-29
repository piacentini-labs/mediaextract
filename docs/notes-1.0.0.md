# MediaExtract 1.0.0

Logiciel libre et gratuit pour enregistrer des vidéos, des sons et des images, et les convertir. Il annonce le poids, la définition et le format du fichier avant de commencer.

*Free, open source desktop app to save and convert video, audio and images. It shows size, resolution and format before downloading. French interface, [English guide](https://github.com/piacentini-labs/mediaextract/blob/v1.0.0/docs/user-guide.en.md).*

Créateur et développeur : **Jessy Piacentini** · Éditeur : **Piacentini Labs** · Licence **GPL-3.0-only**

Jessy Piacentini pense à ce logiciel depuis plusieurs années. Pendant deux ans, il l'a construit et amélioré pour son usage personnel. Il l'a ensuite recréé à zéro, avec de nouvelles fonctions, pour le mettre en ligne.

## Choisir son édition

| Système | Classique | Portable |
|---|---|---|
| Windows 10 et 11, 64 bits | `MediaExtract-1.0.0-Windows-installeur.exe` | `MediaExtract-1.0.0-Windows-portable.zip` : extrayez tout, puis ouvrez `MediaExtract.exe` |
| Linux 64 bits, Ubuntu 24.04, Debian 12 ou plus récent | `MediaExtract-1.0.0-Linux-amd64.deb` | `MediaExtract-1.0.0-Linux-portable-x86_64.tar.gz` : extrayez tout, puis ouvrez `MediaExtract.sh` |

Si Windows 11 bloque l'installeur, utilisez l'édition portable.

[Guide d'utilisation](https://github.com/piacentini-labs/mediaextract/blob/v1.0.0/docs/guide-utilisateur.fr.md) · [PDF](https://github.com/piacentini-labs/mediaextract/blob/v1.0.0/docs/pdf/MediaExtract-1.0.0-Guide-FR.pdf) · [Confidentialité](https://github.com/piacentini-labs/mediaextract/blob/v1.0.0/PRIVACY.md) · [Composants de tiers](https://github.com/piacentini-labs/mediaextract/blob/v1.0.0/licences/COMPOSANTS.md)

## Vérifier un fichier

- Windows : `Get-FileHash .\nom-du-fichier`. Linux : `sha256sum -c SHA256SUMS.txt --ignore-missing`. Comparez avec `SHA256SUMS.txt`.
- Origine : `gh attestation verify nom-du-fichier --repo piacentini-labs/mediaextract`

## Limites connues

- Interface en français uniquement.
- Fichiers non signés par l'éditeur : Windows peut afficher un avertissement ([politique de signature](https://github.com/piacentini-labs/mediaextract/blob/v1.0.0/CODE_SIGNING.md)).
- Le poids annoncé est une estimation. Les sites changent souvent : un téléchargement peut échouer jusqu'à la mise à jour automatique du moteur.
- Téléchargez uniquement ce que vous avez le droit de copier.
