"""Installe l'édition portable sur l'ordinateur, sans programme compilé.

Pourquoi : le Contrôle intelligent des applications de Windows 11 bloque un installeur non signé. Ici, tout est fait
par MediaExtract.exe (le Python officiel, signé) : copie, raccourcis, entrée « Applications installées ».
"""
import logging
import os
import shutil
import subprocess
import sys

from . import APP_VERSION, paths

log = logging.getLogger("installer")
KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\MediaExtract"
ROOT = os.path.dirname(paths.APP_DIR)              # dossier qui contient MediaExtract.exe et « programme »


def available():
    """Vrai dans l'édition portable de Windows."""
    return sys.platform == "win32" and os.path.isfile(os.path.join(paths.APP_DIR, "portable.flag")) \
        and os.path.isfile(os.path.join(ROOT, "MediaExtract.exe"))


def default_dir():
    return os.path.join(os.environ["LOCALAPPDATA"], "Programs", "MediaExtract")


def _powershell(script, **env):
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True,
                       timeout=60, env={**os.environ, **env})
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[-300:] or "PowerShell a échoué")
    return r.stdout.strip()


def _shortcut_dirs():
    out = _powershell("[Console]::OutputEncoding=[Text.Encoding]::UTF8;[Environment]::GetFolderPath('Desktop');[Environment]::GetFolderPath('Programs')")
    return [d for d in out.splitlines() if d]


def install(dest=None, shortcut_dirs=None):
    dest = dest or default_dir()
    if not available():
        raise RuntimeError("Déjà installé, ou lancé depuis le code source.")
    if os.path.isdir(dest) and os.listdir(dest) and not os.path.isfile(os.path.join(dest, "programme", "installed.flag")):
        raise RuntimeError(f"Le dossier {dest} contient déjà autre chose.")
    tmp = dest + ".nouveau"
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(ROOT, tmp, ignore=lambda d, names: [n for n in names if n in ("__pycache__", "portable.flag") or (d == ROOT and n == "Donnees")])
    with open(os.path.join(tmp, "programme", "installed.flag"), "w", encoding="ascii") as f:
        f.write("Edition installee.\n")
    old = dest + ".ancien"
    shutil.rmtree(old, ignore_errors=True)
    if os.path.isdir(dest):
        try:
            os.rename(dest, old)
        except OSError:
            shutil.rmtree(tmp, ignore_errors=True)
            raise RuntimeError("Fermez d'abord la version installée de MediaExtract.")
    os.rename(tmp, dest)
    shutil.rmtree(old, ignore_errors=True)

    exe = os.path.join(dest, "MediaExtract.exe")
    icon = os.path.join(dest, "programme", "static", "img", "icon.ico")
    links = [os.path.join(d, "MediaExtract.lnk") for d in shortcut_dirs or _shortcut_dirs()]
    for link in links:
        _powershell("$l=(New-Object -ComObject WScript.Shell).CreateShortcut($env:ME_LNK);$l.TargetPath=$env:ME_EXE;"
                    "$l.WorkingDirectory=Split-Path $env:ME_EXE;$l.IconLocation=$env:ME_ICO;$l.Save()", ME_LNK=link, ME_EXE=exe, ME_ICO=icon)
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        for n, v in {"DisplayName": "MediaExtract", "DisplayVersion": APP_VERSION, "Publisher": "Piacentini Labs", "DisplayIcon": icon,
                     "InstallLocation": dest, "MediaExtractLinks": "|".join(links),
                     "UninstallString": f'"{exe}" "{os.path.join(dest, "programme", "launcher.py")}" --desinstaller'}.items():
            winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)
        for n in ("NoModify", "NoRepair"):
            winreg.SetValueEx(k, n, 0, winreg.REG_DWORD, 1)
    log.info("installé dans %s", dest)
    return exe


def uninstall():
    """Retire le programme et ses raccourcis. Ni les réglages, ni les téléchargements."""
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        dest, links = (winreg.QueryValueEx(k, n)[0] for n in ("InstallLocation", "MediaExtractLinks"))
    if os.path.normcase(dest) != os.path.normcase(ROOT) or not os.path.isfile(os.path.join(dest, "programme", "installed.flag")):
        raise RuntimeError("Ce dossier n'est pas celui qui a été installé.")
    for link in links.split("|"):
        if os.path.basename(link) == "MediaExtract.lnk" and os.path.isfile(link):
            os.remove(link)
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY)
    # Un programme ne peut pas s'effacer lui-même : PowerShell termine après sa fermeture
    subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                      "Wait-Process -Id $env:ME_PID -Timeout 30 -ErrorAction SilentlyContinue; Start-Sleep 1; Remove-Item -LiteralPath $env:ME_DIR -Recurse -Force"],
                     cwd=os.path.dirname(dest), env={**os.environ, "ME_PID": str(os.getpid()), "ME_DIR": dest})
