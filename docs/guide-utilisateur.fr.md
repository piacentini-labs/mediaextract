# Guide d'utilisation

## Installer

| Édition | Ce qu'il faut faire |
|---|---|
| Windows classique | Ouvrez `MediaExtract-1.0.0-Windows-installeur.exe`. Aucun droit administrateur n'est demandé. |
| Windows portable | Extrayez tout le ZIP, puis ouvrez `MediaExtract.exe`. |
| Linux classique | `sudo apt install ./MediaExtract-1.0.0-Linux-amd64.deb`, puis ouvrez MediaExtract dans vos applications. |
| Linux portable | Extrayez l'archive, puis lancez `./MediaExtract.sh`. Python 3.11 ou plus récent est nécessaire. |

Les fichiers ne sont pas signés par l'éditeur. Windows peut donc afficher un avertissement. Si le « Contrôle intelligent des applications » de Windows 11 bloque l'installeur, laissez cette protection active et prenez l'édition portable. Pour l'installer ensuite comme un programme habituel : Paramètres › Général › « Installer sur cet ordinateur ».

### Vérifier le fichier téléchargé

Chaque version est publiée avec `SHA256SUMS.txt`. Dans PowerShell, comparez l'empreinte affichée avec celle du fichier :

```
Get-FileHash .\MediaExtract-1.0.0-Windows-portable.zip -Algorithm SHA256
```

## Télécharger une vidéo ou un son

1. Copiez l'adresse de la page qui contient la vidéo ou le son.
2. Dans l'écran **Télécharger**, collez avec Ctrl+V. L'analyse démarre.
3. Choisissez **Vidéo + son**, **Vidéo sans le son** ou **Son seul**.
4. Choisissez la qualité. Chaque tuile affiche son poids.
5. Gardez le format et les codecs sur « Automatique », ou choisissez-les.
6. Lisez l'encadré **À la sortie**, puis cliquez sur **Télécharger**.

![Choix du format et encadré « À la sortie »](images/apercu.png)

### Quel format choisir ?

| Besoin | Choix conseillé |
|---|---|
| Lire partout : téléphone, télévision, ordinateur | MP4 |
| Garder la meilleure image | Qualité « Maximale », format MKV |
| Écouter de la musique partout | Son seul, MP3 |
| Garder le son d'origine, sans perte ajoutée | Son seul, « Son d'origine » |
| Montage audio | WAV ou FLAC |

L'encadré « À la sortie » indique quand une conversion est nécessaire : elle prend plus de temps. Le poids est une estimation. L'écart est plus grand pour les extraits et le son converti.

## Choisir le dossier

Par défaut, les vidéos vont dans **Vidéos**, le son dans **Musique** et les images dans **Images**. Ces dossiers se changent dans Paramètres › Général.

Pour une seule commande, cliquez sur le bouton dossier de l'encadré « À la sortie », puis choisissez une clé USB ou un autre dossier. Si la clé est absente, MediaExtract le signale avant de commencer.

## Télécharger beaucoup de liens

Collez tous vos liens, un par ligne. Les doublons sont ignorés. Créez ensuite des groupes : chacun a son dossier et son format.

![Des liens répartis en groupes](images/groupes.png)

Vous pouvez aussi écrire les groupes dans le texte collé. Une ligne qui commence par `#` donne le nom du groupe, et `>` donne son dossier :

```
# Musique > E:\Voiture
https://exemple.org/chanson-1
https://exemple.org/chanson-2
# Vidéos
https://exemple.org/video-1
```

Choisissez enfin le rythme : l'un après l'autre, ou 3, 5 ou 10 à la fois. Vous pouvez continuer à utiliser l'application pendant ce temps.

## Suivre et retrouver ses fichiers

La **File d'attente** montre la progression, la vitesse et le temps restant. Vous pouvez mettre en pause, reprendre ou annuler. « Afficher le fichier » ouvre son dossier et le sélectionne.

La **Bibliothèque** rassemble les fichiers récupérés. Vous pouvez les lire, les renommer ou les mettre à la corbeille.

![La file d'attente](images/file.png)

## Convertir et compresser

- **Conversion** change le format d'un fichier déjà présent sur l'ordinateur : MP4, MKV, MP3, FLAC, GIF animé et d'autres.
- **Compresseur** réduit une vidéo à la taille voulue, par exemple pour un e-mail.

![La conversion](images/conversion.png)

## Mode Pro

Le bouton « Pro », en bas du menu, ajoute les extraits, les sous-titres, la programmation à une heure précise, un fichier par chapitre et le passage automatique des séquences sponsorisées.

## Vos données

| Édition | Dossier des réglages |
|---|---|
| Windows classique | `%LOCALAPPDATA%\MediaExtract` |
| Linux classique | `~/.local/share/MediaExtract` |
| Portables | `Donnees`, à côté du programme |

Pour mettre à jour une édition portable, remplacez le programme et gardez le dossier `Donnees`. Les connexions que vous faites dans le navigateur intégré restent sur l'ordinateur, sans chiffrement supplémentaire : ne prêtez pas une clé qui contient ce dossier.

## Dépannage

| Problème | Solution |
|---|---|
| Un téléchargement échoue | Paramètres › Moteurs › mettez yt-dlp à jour, puis réessayez. Les sites changent souvent. |
| La vidéo demande une connexion | Connectez-vous au site dans le Navigateur intégré, puis réessayez. |
| La clé USB est introuvable | Rebranchez-la. Windows lui a peut-être donné une autre lettre. |
| Fichier trop gros pour la clé | Une clé au format FAT32 refuse les fichiers de plus de 4 Go. Choisissez une qualité plus basse ou un autre support. |
| Windows bloque l'installeur | Prenez l'édition portable. |
| Autre cas | File d'attente › ⋮ › « Journal détaillé » donne le message exact. |

## Questions fréquentes

**Est-ce gratuit ?** Oui. MediaExtract est un logiciel libre, sans publicité ni compte.

**Est-ce légal ?** Le logiciel est légal, mais son usage dépend du contenu. Téléchargez seulement ce que vous avez le droit de copier, et respectez les conditions des sites.

**Que se passe-t-il si je ferme la fenêtre pendant un téléchargement ?** Il se termine en arrière-plan. Ce choix se change dans Paramètres › Général.

**Mes téléchargements sont-ils connus de l'éditeur ?** Non. MediaExtract ne transmet rien à Piacentini Labs.

## Auteur et licence

Créateur et développeur : **Jessy Piacentini**. Éditeur : Piacentini Labs. Copyright © 2026 Jessy Piacentini. Logiciel libre sous licence GPL-3.0-only, sans aucune garantie.

Code source et téléchargement : [github.com/piacentini-labs/mediaextract](https://github.com/piacentini-labs/mediaextract)
