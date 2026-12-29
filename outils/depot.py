#!/usr/bin/env python3
"""Produit la copie propre destinée à GitHub, à partir d'une liste d'éléments autorisés. Ne publie rien.

Usage : python outils/depot.py DOSSIER_DU_DEPOT (03-Piacentini-Labs-GitHub/MediaExtract/mediaextract)
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FICHIERS = (".gitattributes", ".gitignore", "app.py", "launcher.py", "MediaExtract.pyw", "INSTALLER.bat", "requirements.txt", "release.py", "LISEZ-MOI.txt",
            "README.md", "README.fr.md", "LICENSE", "NOTICE", "CREDITS.md", "CONTRIBUTING.md", "SECURITY.md", "PRIVACY.md", "BUILD.md", "GOVERNANCE.md", "CODE_SIGNING.md")
DOSSIERS = (".github", "core", "static", "templates", "tests", "packaging", "licences", "docs", "outils")
TYPES = {".py", ".pyw", ".js", ".css", ".html", ".png", ".ico", ".md", ".pdf", ".txt", ".iss", ".sh", ".desktop", ".yml", ".svg"}
# Rien de personnel : chemins de cet ordinateur, adresses autres que celle de contact, clés
INTERDIT = re.compile(r"[A-Z]:[\\/]+Users[\\/]+\w+|/home/(?!runner)\w+|\b(?!jessypiacentini1984@)[\w.]+@(?:gmail|hotmail|outlook)\.\w+|gh[pousr]_\w{20}|AIza[\w-]{30}|sk-\w{20}")


def main():
    cible = Path(sys.argv[1]).resolve()
    cible.mkdir(parents=True, exist_ok=True)
    if any(p.name != ".git" for p in cible.iterdir()) and not (cible / "outils/depot.py").is_file():
        sys.exit("Ce dossier n'est pas une copie de MediaExtract : rien n'a été modifié.")
    for p in cible.iterdir():                         # l'historique Git est gardé
        if p.name not in (".git", "versions"):
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    liste = [ROOT / f for f in FICHIERS] + [p for d in DOSSIERS for p in (ROOT / d).rglob("*")
                                          if p.is_file() and p.suffix in TYPES and "__pycache__" not in p.parts]
    ecarts = []
    for p in sorted(liste):
        d = cible / p.relative_to(ROOT)
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, d)
        if p.suffix not in (".png", ".ico", ".pdf"):
            ecarts += [f"{p.relative_to(ROOT)} : {m.group()}" for m in INTERDIT.finditer(p.read_text(encoding="utf-8"))]
    # Le journal public commence à la première version publiée ; les défauts corrigés avant elle restent dans le journal interne
    journal = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").split("\n## 2.0.0")[0]
    nouveautes = journal.split("### Nouveautés\n", 1)[1]
    (cible / "CHANGELOG.md").write_text("# Journal des versions / Changelog\n\n## 1.0.0 (2026-12-29)\n\nPremière version publique, en quatre éditions : Windows classique et portable, "
                                        "Linux classique et portable.\n\n*First public release, in four editions: Windows installed and portable, Linux installed and portable.*\n\n"
                                        + nouveautes.strip() + "\n", encoding="utf-8", newline="\n")
    print(len(liste) + 1, "fichiers")
    if ecarts:
        sys.exit("À retirer avant publication :\n" + "\n".join(ecarts))


if __name__ == "__main__":
    main()
