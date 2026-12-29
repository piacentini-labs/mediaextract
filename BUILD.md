# Construire MediaExtract / Building MediaExtract

Python 3.13, 64 bits (3.11 ou plus récent pour lancer le code source).

## Lancer depuis le code source / Run from source

```
python -m venv .venv
# Windows : .venv\Scripts\activate      Linux : . .venv/bin/activate
pip install -r requirements.txt
python launcher.py
```

FFmpeg est nécessaire / FFmpeg is required: `winget install Gyan.FFmpeg`, ou `sudo apt install ffmpeg`.

`MEDIAEXTRACT_HOME` choisit un autre dossier de données / selects another data folder.

## Tests

```
python tests/test_backend.py             # hors ligne / offline
python tests/test_backend.py --network   # avec de vrais téléchargements / with real downloads
```

## Les quatre éditions / The four editions

```
python release.py
```

- **Windows** (avec [Inno Setup 6](https://jrsoftware.org/isdl.php)) : installeur et ZIP portable.
- **Linux** (avec `dpkg-deb`, `desktop-file-utils` et `npm`) : paquet `.deb` et archive portable.

Les fichiers et leurs empreintes arrivent dans `versions/`. `outils/essai_edition.py` essaie ensuite une édition : lancement, moteurs, conversion, téléchargements, arrêt. Le flux [versions.yml](.github/workflows/versions.yml) fait la même chose sur GitHub, sans les téléchargements.

Documents PDF : `python outils/pdf.py`.
