# MediaExtract

[English version](README.md)

<img src="static/img/icon.png" alt="Logo MediaExtract" width="96">

**Vidéos et musique, comme vous les voulez, là où vous les voulez.**

MediaExtract est un logiciel libre et gratuit pour Windows et Linux. Il enregistre des vidéos, des sons et des images depuis plus de 1 800 sites. Avant de télécharger, il affiche ce que vous obtiendrez : poids estimé, définition, codecs, appareils compatibles et dossier.

Créateur et développeur : **Jessy Piacentini** · Édité par **Piacentini Labs** · Version **1.0.0** · Licence **GPL-3.0-only**

![Choix du format et encadré « À la sortie » dans MediaExtract](docs/images/apercu.png)

## Télécharger

Quatre éditions, dans la [dernière version](https://github.com/piacentini-labs/mediaextract/releases/latest) :

| Système | Édition classique | Édition portable |
|---|---|---|
| Windows 10 et 11, 64 bits | `MediaExtract-1.0.0-Windows-installeur.exe` | `MediaExtract-1.0.0-Windows-portable.zip` |
| Linux 64 bits (Ubuntu 24.04, Debian 12 ou plus récent) | `MediaExtract-1.0.0-Linux-amd64.deb` | `MediaExtract-1.0.0-Linux-portable-x86_64.tar.gz` |

Si Windows 11 bloque l'installeur (« Contrôle intelligent des applications »), prenez l'édition portable : elle utilise le Python officiel, signé par son éditeur. Elle peut ensuite s'installer elle-même : Paramètres › Général › « Installer sur cet ordinateur ».

## Fonctions

- **Tout se choisit** : vidéo avec ou sans le son, ou son seul ; qualité, format, codecs, débit et langue.
- **« À la sortie »** : le poids estimé et le détail du fichier avant de télécharger, puis une mesure du fichier obtenu.
- **Rangement par type** : vidéos dans Vidéos, son dans Musique, images dans Images. Une clé USB ou un autre dossier se choisit à tout moment.
- **50 liens d'un coup**, en groupes : chaque groupe a son dossier et son format. De 1 à 10 téléchargements à la fois.
- **Playlists**, abonnements à des chaînes, extraits, sous-titres et programmation.
- **Conversion** et **compression** vers une taille précise.
- **Navigateur intégré** avec des boutons de téléchargement, et bibliothèque des fichiers récupérés.

## Documentation

- [Guide d'utilisation](docs/guide-utilisateur.fr.md) ([PDF](docs/pdf/MediaExtract-1.0.0-Guide-FR.pdf)) : installation, téléchargements, dépannage, questions fréquentes
- [Présentation en PDF](docs/pdf/MediaExtract-1.0.0-Presentation-FR.pdf)
- [Construire depuis le code source](BUILD.md) · [Confidentialité](PRIVACY.md) · [Sécurité](SECURITY.md) · [Journal des versions](CHANGELOG.md) · [Contribuer](CONTRIBUTING.md)

## L'histoire du projet

Je pense à ce logiciel depuis plusieurs années. Pendant deux ans, je l'ai construit et amélioré pour mon usage personnel. J'ai ensuite décidé de le recréer à zéro, avec de nouvelles fonctions et les technologies d'aujourd'hui, et de le mettre en ligne.

— Jessy Piacentini

## Usage responsable

Téléchargez uniquement ce que vous avez le droit de copier : vos propres contenus, des œuvres libres, ou avec l'accord de leur auteur. Respectez aussi les conditions des sites. Vous êtes responsable de vos téléchargements. MediaExtract n'est lié à aucun des sites pris en charge.

## Limites connues

- Interface en français uniquement.
- Fichiers sans signature d'éditeur : Windows peut afficher un avertissement ou bloquer l'installeur. Voir la [politique de signature](CODE_SIGNING.md).
- Le poids annoncé est une estimation, moins précise pour les extraits et le son converti.
- Les sites changent souvent : un téléchargement peut échouer jusqu'à la mise à jour du moteur, qui est automatique.
- La fenêtre s'ouvre dans Edge, Chrome, Chromium ou Brave. Avec Firefox, elle s'ouvre dans un onglet, sans le navigateur intégré.

## Licence et crédits

Copyright © 2026 Jessy Piacentini. Logiciel libre sous [GPL-3.0-only](LICENSE), sans aucune garantie. Les composants de tiers gardent leur licence : [licences/COMPOSANTS.md](licences/COMPOSANTS.md). La licence ne couvre pas les logos. Voir aussi [CREDITS.md](CREDITS.md).
