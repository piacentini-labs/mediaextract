#!/usr/bin/env python3
"""Fabrique les éditions du système en cours, dans versions/.

Windows : installeur (Inno Setup 6) et ZIP portable, avec le Python officiel signé et FFmpeg.
  Linux : paquet .deb et archive portable .tar.gz.
Usage : python release.py [portable|installeur]     (sans argument : les deux)
"""
import glob
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "versions"
WINDOWS = os.name == "nt"
NAME = "MediaExtract"
VERSION = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', (ROOT / "core/__init__.py").read_text(encoding="utf-8")).group(1)
CODE = ("app.py", "launcher.py", "MediaExtract.pyw")
# Binaires Linux statiques, pris dans les registres officiels (versions fixées)
IMAGEIO = "imageio-ffmpeg==0.6.0"
FFPROBE = "@ffprobe-installer/linux-x64@5.2.0"


def run(*cmd, **kw):
    print("»", " ".join(map(str, cmd))[:170], flush=True)
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def requirements(work: Path) -> Path:
    """Dépendances livrées : tout requirements.txt, sauf Deno (copié à part) et les accélérateurs facultatifs."""
    lines = [l for l in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.startswith("#") and not re.match(r"(deno|brotli)\b", l)]
    f = work / "req.txt"
    f.write_text("\n".join(l.split("#")[0].strip() for l in lines), encoding="utf-8")
    return f


def program(dest: Path, work: Path):
    """Code de l'application et dépendances, communs aux quatre éditions."""
    dest.mkdir(parents=True)
    for f in CODE:
        shutil.copy2(ROOT / f, dest / f)
    for d in ("core", "static", "templates"):
        shutil.copytree(ROOT / d, dest / d, ignore=shutil.ignore_patterns("__pycache__", "*.bak", "*.save"))
    site = dest / "site-packages"
    # Sous Linux, des versions qui conviennent au plus ancien Python accepté (3.11.2, Debian 12)
    old = [] if WINDOWS else ["--python-version", "3.11.2", "--implementation", "cp", "--abi", "cp311", "--abi", "abi3", "--abi", "none",
                              "--platform", "manylinux2014_x86_64", "--platform", "manylinux_2_28_x86_64", "--platform", "any"]
    run(sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-compile", "--only-binary", ":all:", *old,
        "--target", site, "-r", requirements(work))
    shutil.rmtree(site / "bin", ignore_errors=True)
    for f in [*site.rglob("*.so"), *site.rglob("*.pyd")]:
        f.unlink()                     # accélérateurs facultatifs, propres à une version de Python (et non signés sous Windows)
    for d in site.rglob("__pycache__"):
        shutil.rmtree(d, ignore_errors=True)


def docs(root: Path, prog: Path, extra: dict):
    shutil.copy2(ROOT / "LISEZ-MOI.txt", root / "LISEZ-MOI.txt")
    lic = root / "licences"
    lic.mkdir()
    for f in ("licences/COMPOSANTS.md", "LICENSE", "NOTICE", "CREDITS.md", "PRIVACY.md"):
        shutil.copy2(ROOT / f, lic)
    for info in sorted((prog / "site-packages").glob("*.dist-info")):
        for f in info.rglob("*"):
            if f.is_file() and re.match(r"(LICEN[CS]E|COPYING|NOTICE)", f.name, re.I):
                shutil.copy2(f, lic / f"{info.name.split('-')[0]}-{f.name}")
    for name, src in extra.items():
        if src and Path(src).is_file():
            shutil.copy2(src, lic / name)


def deno(dest: Path, work: Path):
    """Deno résout les défis JavaScript de YouTube : programme officiel (signé sous Windows) publié sur PyPI."""
    t = work / "deno"
    run(sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-deps", "--target", t, "deno")
    exe = next(p for p in t.rglob("deno.exe" if WINDOWS else "deno") if p.is_file() and p.stat().st_size > 10e6)
    shutil.copy2(exe, dest / exe.name)
    (dest / exe.name).chmod(0o755)


# ── Windows ──────────────────────────────────────────────────────────────
def signed(path: Path, who: str):
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "$s = Get-AuthenticodeSignature $env:ME_EXE; \"$($s.Status) $($s.SignerCertificate.Subject)\""],
                       env={**{k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}, "ME_EXE": str(path)},
                       capture_output=True, text=True).stdout
    if not r.startswith("Valid ") or who not in r:
        sys.exit(f"Signature inattendue pour {path.name} : {r}")


def ffmpeg_windows() -> Path:
    found = [os.environ.get("MEDIAEXTRACT_FFMPEG", "")] + [os.path.dirname(shutil.which("ffmpeg") or "")] + glob.glob(
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft/WinGet/Packages/Gyan.FFmpeg*/*/bin"))
    for d in found:
        if d and (Path(d) / "ffmpeg.exe").is_file() and (Path(d) / "ffprobe.exe").is_file() and (Path(d) / "ffmpeg.exe").stat().st_size > 50e6:
            return Path(d)
    sys.exit("FFmpeg complet introuvable : winget install Gyan.FFmpeg")


def windows_tree(work: Path) -> Path:
    base = Path(sys.base_prefix)
    root = work / NAME
    prog = root / "programme"
    program(prog, work)
    skip = shutil.ignore_patterns("__pycache__", "test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip", "site-packages", "lib2to3", "config-*")
    shutil.copytree(base / "Lib", prog / "python/Lib", ignore=skip)
    shutil.copytree(base / "DLLs", prog / "python/DLLs", ignore=shutil.ignore_patterns("_test*", "_tkinter*", "tcl*", "tk*", "*.ico", "*.pdb"))
    v = f"python{sys.version_info[0]}{sys.version_info[1]}"
    shutil.copy2(base / "pythonw.exe", root / f"{NAME}.exe")
    for f in (f"{v}.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        shutil.copy2(base / f, root / f)
    (root / f"{v}._pth").write_text("programme\\python\\Lib\nprogramme\\python\\DLLs\nprogramme\nprogramme\\site-packages\nimport site\n", encoding="ascii")
    shutil.copy2(ROOT / "packaging/demarrage.py", prog / "sitecustomize.py")
    signed(root / f"{NAME}.exe", "Python Software Foundation")
    (prog / "bin").mkdir()
    ff = ffmpeg_windows()
    for f in ("ffmpeg.exe", "ffprobe.exe"):
        shutil.copy2(ff / f, prog / "bin" / f)
    deno(prog / "bin", work)
    signed(prog / "bin/deno.exe", "Deno Land")
    docs(root, prog, {"Python-LICENSE.txt": base / "LICENSE.txt", "FFmpeg-LICENSE.txt": ff.parent / "LICENSE"})
    return root


def windows(work: Path, what: str):
    root = windows_tree(work)
    if what in ("", "portable"):
        flag = root / "programme/portable.flag"
        flag.write_text("Edition portable : les reglages restent dans le dossier Donnees.\n", encoding="ascii")
        target = OUT / f"{NAME}-{VERSION}-Windows-portable.zip"
        target.unlink(missing_ok=True)
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for f in sorted(root.rglob("*")):
                if f.is_file():
                    z.write(f, Path(f"{NAME}-portable") / f.relative_to(root))
        flag.unlink()
    if what in ("", "installeur"):
        iscc = next((p for p in (shutil.which("iscc"), Path(os.environ["LOCALAPPDATA"]) / "Programs/Inno Setup 6/ISCC.exe",
                                 Path(os.environ["ProgramFiles(x86)"]) / "Inno Setup 6/ISCC.exe") if p and Path(p).exists()), None)
        if not iscc:
            sys.exit("Inno Setup 6 est requis : https://jrsoftware.org/isdl.php")
        (root / "programme/installed.flag").write_text("Edition installee.\n", encoding="ascii")
        run(iscc, "/Qp", f"/DVersion={VERSION}", f"/DSource={root}", f"/DOut={OUT}", ROOT / "packaging/windows.iss")


# ── Linux ────────────────────────────────────────────────────────────────
def ffmpeg_linux(dest: Path, work: Path):
    """FFmpeg et ffprobe autonomes pour l'édition portable (le .deb utilise ceux de la distribution)."""
    t = work / "ff"
    run(sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-deps", "--target", t, IMAGEIO)
    shutil.copy2(next(t.rglob("ffmpeg-linux*")), dest / "ffmpeg")
    r = run("npm", "pack", "--silent", FFPROBE, cwd=work, capture_output=True, text=True).stdout.strip().splitlines()[-1]
    with tarfile.open(work / r) as z:
        with z.extractfile("package/ffprobe") as src, open(dest / "ffprobe", "wb") as dst:
            shutil.copyfileobj(src, dst)
    for f in ("ffmpeg", "ffprobe"):
        (dest / f).chmod(0o755)
        run(dest / f, "-hide_banner", "-version", stdout=subprocess.DEVNULL)


def linux_script(dest: Path):
    dest.write_text((ROOT / "packaging/linux/mediaextract.sh").read_text(encoding="utf-8").replace("\r", ""), encoding="utf-8", newline="\n")
    dest.chmod(0o755)


def linux(work: Path, what: str):
    prog = work / "programme"
    program(prog, work)
    (prog / "bin").mkdir()
    deno(prog / "bin", work)
    if what in ("", "installeur"):
        deb = work / "deb"
        app = deb / "usr/lib/mediaextract"
        shutil.copytree(prog, app)
        (app / "installed.flag").write_text("Edition installee.\n")
        linux_script(app / "mediaextract.sh")
        for d in ("usr/bin", "usr/share/applications", "usr/share/icons/hicolor/256x256/apps", "usr/share/doc/mediaextract", "DEBIAN"):
            (deb / d).mkdir(parents=True)
        (deb / "usr/bin/mediaextract").symlink_to("/usr/lib/mediaextract/mediaextract.sh")
        (deb / "usr/share/applications/mediaextract.desktop").write_text(
            (ROOT / "packaging/linux/mediaextract.desktop").read_text(encoding="utf-8").replace("\r", ""), encoding="utf-8")
        shutil.copy2(ROOT / "static/img/icon.png", deb / "usr/share/icons/hicolor/256x256/apps/mediaextract.png")
        docs(deb / "usr/share/doc/mediaextract", prog, {})
        (deb / "usr/share/doc/mediaextract/copyright").write_text(
            "MediaExtract - Copyright (C) 2026 Jessy Piacentini (Piacentini Labs)\nLicense: GPL-3.0-only\nTexte de la licence : /usr/share/doc/mediaextract/licences/LICENSE\nComposants de tiers : /usr/share/doc/mediaextract/licences\n", encoding="utf-8")
        size = sum(f.stat().st_size for f in deb.rglob("*") if f.is_file() and not f.is_symlink()) // 1024
        (deb / "DEBIAN/control").write_text(
            f"Package: mediaextract\nVersion: {VERSION}\nArchitecture: amd64\nSection: video\nPriority: optional\nInstalled-Size: {size}\n"
            "Maintainer: Jessy Piacentini <jessypiacentini1984@gmail.com>\nHomepage: https://jessy-piacentini.com/mediaextract\n"
            "Depends: python3 (>= 3.11), ffmpeg, xdg-utils\n"
            "Recommends: chromium | chromium-browser | google-chrome-stable | microsoft-edge-stable, libnotify-bin\n"
            "Description: Videos et musique depuis plus de 1 800 sites\n Choix du format, des codecs et du dossier, avec le poids du fichier annonce avant le telechargement.\n"
            " Createur et developpeur : Jessy Piacentini (Piacentini Labs).\n")
        for p in [deb, *deb.rglob("*")]:            # droits normaux même si les sources viennent d'un disque Windows
            if not p.is_symlink():
                p.chmod(0o755 if p.is_dir() or p.name in ("deno", "mediaextract.sh") else 0o644)
        run("desktop-file-validate", deb / "usr/share/applications/mediaextract.desktop")
        run("dpkg-deb", "--root-owner-group", "-Zxz", "-z4", "--build", deb, OUT / f"{NAME}-{VERSION}-Linux-amd64.deb")
    if what in ("", "portable"):
        root = work / f"{NAME}-portable"
        shutil.copytree(prog, root / "programme")
        ffmpeg_linux(root / "programme/bin", work)
        (root / "programme/portable.flag").write_text("Edition portable : les reglages restent dans le dossier Donnees.\n")
        linux_script(root / f"{NAME}.sh")
        docs(root, prog, {})

        def normal(t):
            t.uid = t.gid = 0
            t.uname = t.gname = "root"
            t.mode = 0o755 if t.isdir() or os.path.basename(t.name) in ("deno", "ffmpeg", "ffprobe", f"{NAME}.sh") else 0o644
            return t
        with tarfile.open(OUT / f"{NAME}-{VERSION}-Linux-portable-x86_64.tar.gz", "w:gz", compresslevel=6) as z:
            z.add(root, root.name, filter=normal)


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what not in ("", "portable", "installeur"):
        sys.exit(__doc__)
    OUT.mkdir(exist_ok=True)
    t = time.time()
    with tempfile.TemporaryDirectory(prefix="mediaextract-", ignore_cleanup_errors=True) as tmp:
        (windows if WINDOWS else linux)(Path(tmp), what)
    files = sorted(f for f in OUT.iterdir() if f.is_file() and f.name.startswith(f"{NAME}-{VERSION}"))
    sums = []
    for f in files:
        with open(f, "rb") as h:
            sums.append(f"{hashlib.file_digest(h, 'sha256').hexdigest()}  {f.name}\n")
        print(f"{f.name} : {f.stat().st_size / 1e6:.0f} Mo")
    (OUT / "SHA256SUMS.txt").write_text("".join(sums), encoding="ascii", newline="\n")
    print(f"Terminé en {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
