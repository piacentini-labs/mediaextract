"""Emplacements : dossiers Musique / Images / Vidéos du système, clés USB, espace libre, exploration, « afficher dans le dossier »."""
import logging
import os
import shutil
import subprocess
import sys

from . import paths

log = logging.getLogger("places")
_known = {}
_GUID = {"video": "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}", "audio": "{4BD8D571-6D19-48D3-BE97-422220080E43}",
         "image": "{33E28130-4E1E-4676-835A-98395C3BC3BB}", "desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
         "downloads": "{374DE290-123F-4565-9164-39C4925E467B}", "documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}"}
_XDG = {"video": "VIDEOS", "audio": "MUSIC", "image": "PICTURES", "desktop": "DESKTOP", "downloads": "DOWNLOAD", "documents": "DOCUMENTS"}
_FALLBACK = {"video": "Videos", "audio": "Music", "image": "Pictures", "desktop": "Desktop", "downloads": "Downloads", "documents": "Documents"}
LABELS = {"video": "Vidéos", "audio": "Musique", "image": "Images", "desktop": "Bureau", "downloads": "Téléchargements", "documents": "Documents"}


class PlaceError(RuntimeError):
    pass


def known(kind):
    """Dossier système réel (suit un déplacement sur un autre disque ou OneDrive)."""
    if kind in _known:
        return _known[kind]
    if os.environ.get("MEDIAEXTRACT_HOME"):          # tests : jamais les vrais dossiers
        p = os.path.join(paths.HOME, "Dossiers", LABELS[kind])
        os.makedirs(p, exist_ok=True)
        _known[kind] = p
        return p
    p = None
    try:
        if sys.platform == "win32":
            import ctypes
            import uuid
            from ctypes import wintypes
            fn = ctypes.windll.shell32.SHGetKnownFolderPath
            fn.argtypes = [ctypes.c_char_p, wintypes.DWORD, wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
            out = ctypes.c_void_p()
            if fn(uuid.UUID(_GUID[kind]).bytes_le, 0, None, ctypes.byref(out)) == 0:
                p = ctypes.wstring_at(out.value)
            ctypes.windll.ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
            ctypes.windll.ole32.CoTaskMemFree(out)
        elif shutil.which("xdg-user-dir"):
            p = subprocess.run(["xdg-user-dir", _XDG[kind]], capture_output=True, text=True, timeout=5).stdout.strip()
            if os.path.normpath(p or "/") == os.path.normpath(os.path.expanduser("~")):
                p = None                              # xdg renvoie ~ quand le dossier n'est pas défini
    except Exception as e:
        log.warning("dossier %s : %s", kind, e)
    p = p or os.path.join(os.path.expanduser("~"), _FALLBACK[kind])
    _known[kind] = p
    return p


def folder_for(kind, s):
    """Destination par défaut selon le type : son → Musique, image → Images, vidéo → Vidéos."""
    if s.get("folder_mode") == "single" and s.get("download_folder"):
        return s["download_folder"]
    kind = kind if kind in ("audio", "image") else "video"
    return (s.get("folders") or {}).get(kind) or known(kind)


def _existing(path):
    p = os.path.abspath(path)
    while p and not os.path.exists(p):
        up = os.path.dirname(p)
        if up == p:
            return None
        p = up
    return p


def fs_type(path):
    root = _existing(path)
    if not root:
        return ""
    try:
        if sys.platform == "win32":
            import ctypes
            buf = ctypes.create_unicode_buffer(64)
            ctypes.windll.kernel32.GetVolumeInformationW(os.path.splitdrive(root)[0] + "\\", None, 0, None, None, None, buf, 64)
            return buf.value.upper()
        best = ("", "")
        with open("/proc/mounts", encoding="utf-8") as f:
            for line in f:
                _, mnt, typ = line.split()[:3]
                mnt = mnt.replace("\\040", " ")
                if (root + "/").startswith(mnt.rstrip("/") + "/") and len(mnt) > len(best[0]):
                    best = (mnt, typ)
        return {"vfat": "FAT32"}.get(best[1], best[1].upper())
    except Exception:
        return ""


def space(path):
    root = _existing(path)
    try:
        return shutil.disk_usage(root).free if root else None
    except OSError:
        return None


def prepare(folder, need=0):
    """Crée la destination et vérifie qu'elle peut recevoir le fichier. Lève PlaceError avec un message clair."""
    root = _existing(folder)
    if root is None:
        d = os.path.splitdrive(folder)[0] or folder
        raise PlaceError(f"Destination absente : {d} n'est pas branché. Branchez la clé ou le disque, puis cliquez sur Réessayer.")
    if sys.platform != "win32" and folder.startswith(("/media/", "/run/media/", "/mnt/")) and root in ("/media", "/run/media", "/mnt", "/run", "/"):
        raise PlaceError(f"Destination absente : {folder} n'est pas branché. Branchez la clé ou le disque, puis cliquez sur Réessayer.")
    try:
        os.makedirs(folder, exist_ok=True)
        probe = os.path.join(folder, f".mediaextract-{os.getpid()}-{os.urandom(3).hex()}")
        with open(probe, "w"):
            pass
        os.remove(probe)
    except OSError as e:
        raise PlaceError(f"Impossible d'écrire dans « {folder} » ({e.strerror or e}). Choisissez un autre dossier.") from e
    if need:
        free = space(folder)
        if free is not None and need * 1.02 > free:
            go = lambda b: f"{b / 1073741824:.2f}".replace(".", ",")
            raise PlaceError(f"Pas assez de place dans « {folder} » : il faut {go(need)} Go et il reste {go(free)} Go.")
        if need > 4294967295 and fs_type(folder) == "FAT32":
            raise PlaceError("Cette clé est en FAT32 : elle refuse les fichiers de plus de 4 Go. Choisissez une qualité plus légère, ou une clé en exFAT.")


def drives():
    """Disques et clés USB présents."""
    out = []
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        mask = k.GetLogicalDrives()
        for i in range(26):
            if not mask >> i & 1:
                continue
            root = f"{chr(65 + i)}:\\"
            typ = k.GetDriveTypeW(root)
            if typ not in (2, 3, 4):
                continue
            lab = ctypes.create_unicode_buffer(261)
            if not k.GetVolumeInformationW(root, lab, 261, None, None, None, None, 0):
                continue                              # lecteur vide
            out.append({"path": root, "name": lab.value or {2: "Clé USB", 3: "Disque local", 4: "Réseau"}[typ], "usb": typ == 2, "free": space(root)})
    else:
        out.append({"path": os.path.expanduser("~"), "name": "Dossier personnel", "usb": False, "free": space(os.path.expanduser("~"))})
        user = os.path.basename(os.path.expanduser("~"))
        for base in (f"/media/{user}", f"/run/media/{user}", "/media"):
            if os.path.isdir(base):
                for n in sorted(os.listdir(base)):
                    p = os.path.join(base, n)
                    if os.path.ismount(p):
                        out.append({"path": p, "name": n, "usb": True, "free": space(p)})
    return out


def listing(path, exts=None):
    """Contenu d'un dossier pour le sélecteur intégré (identique sous Windows et Linux)."""
    path = os.path.abspath(path)
    dirs, files = [], []
    with os.scandir(path) as it:
        for e in it:
            if e.name.startswith((".", "$")):
                continue
            try:
                if e.is_dir():
                    if sys.platform == "win32" and e.stat(follow_symlinks=False).st_file_attributes & 0x6 == 0x6:
                        continue                      # caché + système
                    dirs.append({"name": e.name, "path": e.path})
                elif exts is not None and (not exts or e.name.rsplit(".", 1)[-1].lower() in exts):
                    files.append({"name": e.name, "path": e.path, "size": e.stat().st_size})
            except OSError:
                continue
    parent = os.path.dirname(path)
    key = lambda x: x["name"].lower()
    return {"path": path, "parent": parent if parent != path else None, "dirs": sorted(dirs, key=key), "files": sorted(files, key=key)[:3000], "free": space(path)}


def open_path(path):
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def reveal(path):
    """Ouvre le dossier avec le fichier sélectionné."""
    path = os.path.normpath(path)
    if sys.platform == "win32":
        import ctypes
        try:
            sh = ctypes.windll.shell32
            ctypes.windll.ole32.CoInitialize(None)
            sh.ILCreateFromPathW.restype = ctypes.c_void_p
            sh.ILCreateFromPathW.argtypes = [ctypes.c_wchar_p]
            sh.SHOpenFolderAndSelectItems.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_ulong]
            sh.ILFree.argtypes = [ctypes.c_void_p]
            pidl = sh.ILCreateFromPathW(path)
            if pidl:
                r = sh.SHOpenFolderAndSelectItems(pidl, 0, None, 0)
                sh.ILFree(pidl)
                if r == 0:
                    return
        except Exception:
            log.exception("sélection dans l'Explorateur")
        subprocess.Popen(f'explorer /select,"{path}"')
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
    else:
        import pathlib
        try:
            r = subprocess.run(["dbus-send", "--session", "--print-reply", "--dest=org.freedesktop.FileManager1", "/org/freedesktop/FileManager1",
                                "org.freedesktop.FileManager1.ShowItems", f"array:string:{pathlib.Path(path).as_uri().replace(',', '%2C')}", "string:"],
                               capture_output=True, timeout=8)
            if r.returncode == 0:
                return
        except Exception:
            pass
        open_path(os.path.dirname(path))
