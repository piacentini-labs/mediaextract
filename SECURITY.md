# Sécurité / Security

## Signaler une faille / Report a vulnerability

Utilisez **Security → Report a vulnerability** sur la page GitHub du projet, ou écrivez à jessypiacentini1984@gmail.com. N'ouvrez pas de ticket public.

*Use **Security → Report a vulnerability** on GitHub, or write to the address above. Please do not open a public issue.*

Version suivie / Supported version: 1.0.x.

## Ce qui est protégé / Design

- Le serveur interne n'écoute que sur `127.0.0.1`. Son interface de commande exige un jeton, renouvelé à chaque lancement ; seules la vérification de présence et la réception d'une page envoyée par votre favori n'en demandent pas.
- Les mises à jour du moteur yt-dlp viennent de PyPI et leur empreinte SHA-256 est contrôlée.
- Les connexions aux sites, faites dans le navigateur intégré, restent dans un profil séparé sur votre ordinateur. Elles ne sont pas protégées contre une personne qui a accès à votre session ou à votre dossier portable.
- Réglages, historique et journaux ne sont pas chiffrés.
- Les fichiers publiés ne sont pas signés par l'éditeur. Comparez leur empreinte avec `SHA256SUMS.txt` : voir [CODE_SIGNING.md](CODE_SIGNING.md).
