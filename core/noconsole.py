"""
Empêche TOUTE fenêtre d'invite de commande de s'ouvrir.

Sous Windows, une application lancée sans console (pythonw.exe) qui démarre un
programme console (ffmpeg, ffprobe, node, powershell…) fait apparaître une
fenêtre noire, à moins de passer CREATE_NO_WINDOW. yt-dlp et nos propres modules
lancent ces programmes : on corrige donc subprocess.Popen une fois pour toutes,
au démarrage, avant tout autre import.
"""
import os
import subprocess
import sys

_CREATE_NO_WINDOW = 0x08000000
_DETACHED_PROCESS = 0x00000008
_CREATE_NEW_CONSOLE = 0x00000010

_installed = False
_WORKERS = {"ffmpeg.exe", "ffmpeg", "ffprobe.exe", "ffprobe", "deno.exe", "deno", "node.exe", "node"}


def _worker_job():
    """Groupe Windows dont les membres sont arrêtés avec MediaExtract (sinon ffmpeg continuait seul après la fermeture)."""
    import ctypes
    k = ctypes.windll.kernel32
    k.CreateJobObjectW.restype = ctypes.c_void_p
    k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
    k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    job = k.CreateJobObjectW(None, None)
    info = (ctypes.c_byte * 144)()                    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION (64 bits)
    ctypes.c_ulong.from_buffer(info, 16).value = 0x2000   # KILL_ON_JOB_CLOSE
    return (k, job) if job and k.SetInformationJobObject(job, 9, ctypes.byref(info), 144) else None


def install():
    global _installed
    if _installed or os.name != "nt":
        return
    _installed = True

    original_init = subprocess.Popen.__init__
    job = _worker_job()

    # Navigateurs (vraies fenêtres) : jamais cachés. Constaté le 20/10/2026 avec Edge 155 : lancé avec SW_HIDE, il crée sa fenêtre
    # masquée (écran vide, seule « fin de tâche » la fermait). Seuls les programmes CONSOLE (ffmpeg, node, powershell…) sont masqués.
    # Même piège avec l'Explorateur (29/12/2026) : « Afficher dans le dossier » ouvrait une fenêtre invisible.
    _GUI_EXE = {"msedge.exe", "chrome.exe", "msedge", "chrome", "explorer.exe", "explorer"}

    def _name(args, kwargs):
        cmd = args[0] if args else kwargs.get("args")
        first = cmd[0] if isinstance(cmd, (list, tuple)) and cmd else str(cmd or "").split(" ")[0]
        try:
            return os.path.basename(os.fsdecode(first)).strip(chr(34)).lower()
        except Exception:
            return ""

    def patched_init(self, *args, **kwargs):
        name = _name(args, kwargs)
        if name in _GUI_EXE:
            return original_init(self, *args, **kwargs)
        flags = kwargs.get("creationflags", 0) or 0
        # On respecte un appelant qui veut explicitement une console ou un processus détaché.
        if not flags & (_CREATE_NEW_CONSOLE | _DETACHED_PROCESS):
            kwargs["creationflags"] = flags | _CREATE_NO_WINDOW
        si = kwargs.get("startupinfo")
        if si is None:
            si = subprocess.STARTUPINFO()
            kwargs["startupinfo"] = si
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0  # SW_HIDE
        original_init(self, *args, **kwargs)
        if job and name in _WORKERS:
            job[0].AssignProcessToJobObject(job[1], int(self._handle))

    subprocess.Popen.__init__ = patched_init

    # os.system ouvrirait cmd.exe : on le redirige vers subprocess (fenêtre cachée).
    def quiet_system(cmd):
        return subprocess.call(cmd, shell=True)

    os.system = quiet_system

    # pythonw n'a ni stdout ni stderr : certaines bibliothèques écrivent dessus.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
