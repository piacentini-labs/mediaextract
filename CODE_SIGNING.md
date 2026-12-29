# Code signing policy / Politique de signature

**État au 29/12/2026 : les fichiers de MediaExtract ne sont pas signés par l'éditeur.** Une candidature à un programme gratuit pour logiciels libres est envisagée. Cette page sera mise à jour si elle aboutit.

***Status: MediaExtract files are not signed by the publisher.** An application to a free programme for open source software is planned. This page will be updated if it succeeds.*

## Vérifier un fichier / Check a file

1. Comparez son empreinte SHA-256 avec `SHA256SUMS.txt`. / Compare its SHA-256 hash with `SHA256SUMS.txt`.
2. Vérifiez qu'il a été construit par ce dépôt / Check that this repository built it:

```
gh attestation verify FICHIER --repo piacentini-labs/mediaextract
```

## Règles / Rules

- Seul l'installeur Windows, construit par GitHub à partir de ce dépôt, serait signé. Python, Deno et FFmpeg gardent les fichiers de leurs auteurs, sans modification. / Only the Windows installer, built by GitHub from this repository, would be signed. Python, Deno and FFmpeg stay as their authors released them.
- Chaque signature est approuvée à la main. / Every signature is approved by hand.
- Rôles / Roles : [GOVERNANCE.md](GOVERNANCE.md). Confidentialité / Privacy: [PRIVACY.md](PRIVACY.md).
