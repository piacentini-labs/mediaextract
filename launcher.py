#!/usr/bin/env python3
"""
MediaExtract — lanceur.

  1. Instance unique : si MediaExtract tourne déjà, on ramène simplement sa fenêtre.
  2. Démarre le serveur local (Flask) dans un thread.
  3. Ouvre l'interface dans Microsoft Edge en mode application (fenêtre sans
     barre d'adresse), piloté par le protocole DevTools — aucun composant non
     signé, donc compatible avec Smart App Control.
  4. Fenêtre fermée : si des téléchargements sont en cours, ils se terminent en
     arrière-plan (réglable), puis tout s'arrête proprement.

Aucune console n'est jamais affichée (lancement via pythonw.exe + core.noconsole).
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
os.chdir(BASE_DIR)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core import noconsole  # noqa: E402
noconsole.install()

import json  # noqa: E402
import logging  # noqa: E402
import logging.handlers  # noqa: E402
import socket  # noqa: E402
import subprocess  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
import urllib.request  # noqa: E402
import webbrowser  # noqa: E402

from core import APP_VERSION, paths  # noqa: E402

# ── Journal ──────────────────────────────────────────────────────────────
_handler = logging.handlers.RotatingFileHandler(paths.LOG_FILE, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8")
_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
logging.getLogger().setLevel(logging.INFO)
logging.getLogger().addHandler(_handler)
logging.getLogger("werkzeug").setLevel(logging.WARNING)
log = logging.getLogger("launcher")


def message_box(text, title="MediaExtract", icon=0x40):
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, title, icon | 0x00010000)
            return
        except Exception:
            pass
    print(f"[{title}] {text}")


# ── Instance unique ──────────────────────────────────────────────────────
def _read_instance():
    try:
        with open(paths.INSTANCE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _api(port, token, path, method="GET", timeout=3):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method,
                                 headers={"X-ME-Token": token, "Content-Type": "application/json"},
                                 data=b"{}" if method == "POST" else None)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def existing_instance():
    inst = _read_instance()
    if not inst:
        return None
    try:
        info = _api(inst["port"], inst["token"], "/api/ping", timeout=2)
        if info.get("app") == "MediaExtract":
            return inst
    except Exception:
        return None
    return None


def free_port(start=5555, end=5655):
    for p in range(start, end):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    raise RuntimeError("Aucun port local libre")


# ── Raccourcis Windows ───────────────────────────────────────────────────
def pythonw_exe():
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        cand = exe[:-10] + "pythonw.exe"
        if os.path.isfile(cand):
            return cand
    return exe


def create_shortcuts():
    """Crée/actualise les raccourcis Bureau et menu Démarrer (pythonw signé → jamais bloqué, jamais de console)."""
    if sys.platform != "win32":
        return False
    icon = os.path.join(BASE_DIR, "static", "img", "icon.ico")
    entry = os.path.join(BASE_DIR, "MediaExtract.pyw")
    target = pythonw_exe()
    if getattr(sys, "frozen", False):
        icon, entry, target = sys.executable, "", sys.executable

    def q(s):
        return s.replace("'", "''")
    script = (
        "$ws=New-Object -ComObject WScript.Shell;"
        "$dirs=@([Environment]::GetFolderPath('Desktop'), (Join-Path ([Environment]::GetFolderPath('Programs')) ''));"
        "foreach($d in $dirs){"
        "$l=$ws.CreateShortcut((Join-Path $d 'MediaExtract.lnk'));"
        f"$l.TargetPath='{q(target)}';$l.Arguments='{chr(34) + q(entry) + chr(34) if entry else ''}';$l.WorkingDirectory='{q(BASE_DIR)}';"
        f"$l.IconLocation='{q(icon)},0';$l.Description='MediaExtract — téléchargeur & convertisseur multimédia';$l.Save()}}"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        log.warning("raccourcis : %s", r.stderr[-400:])
    return r.returncode == 0


class Launcher:
    def __init__(self):
        self.stop = threading.Event()
        self.server = None
        self.browser = None
        self.port = None
        self.app = None
        self._closing = False

    # API utilisée par app.py
    def quit(self):
        log.info("Arrêt demandé")
        self._shutdown()

    def restart(self):
        log.info("Redémarrage demandé")
        cmd = [sys.executable] if getattr(sys, "frozen", False) else [pythonw_exe(), os.path.join(BASE_DIR, "MediaExtract.pyw")]
        subprocess.Popen(cmd + ["--wait-pid", str(os.getpid())], cwd=BASE_DIR,
                         creationflags=0x00000008 if os.name == "nt" else 0)
        self._shutdown()

    def open_window(self):
        if not (self.browser and self.browser.available):
            webbrowser.open(self.url)
            return
        if self.browser.is_alive():
            self.browser.open_app_window()
            return
        # Edge a été fermé (téléchargements terminés en arrière-plan) : relance complète, CDP compris
        try:
            self.browser.main_targets.clear()
            self.browser.sessions.clear()
            self.browser.launch()
            threading.Thread(target=self._watch_browser, daemon=True).start()
            self._write_instance()
        except Exception:
            log.exception("relance du navigateur")
            webbrowser.open(self.url)

    def _write_instance(self):
        with open(paths.INSTANCE_FILE, "w", encoding="utf-8") as f:
            json.dump({"port": self.port, "token": self.app.TOKEN, "pid": os.getpid(), "version": APP_VERSION,
                       "cdp": self.browser.port if self.browser and self.browser.is_alive() else None}, f)

    def create_shortcuts(self):
        return create_shortcuts()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/"

    def _shutdown(self):
        if self._closing:
            return
        self._closing = True
        try:
            if self.browser:
                self.browser.close_all()
        except Exception:
            pass
        if os.name != "nt":
            for prog in ("ffmpeg", "deno"):
                subprocess.run(["pkill", "-P", str(os.getpid()), "-x", prog], capture_output=True)
        self.stop.set()

    # Fenêtre principale fermée
    def on_main_closed(self):
        from core import settings
        from core.downloads import get_manager
        dm = get_manager()
        if dm.has_active() and settings.get().get("finish_after_close", True):
            log.info("Fenêtre fermée : fin des téléchargements en arrière-plan")
            from core import notify
            notify.windows_toast("MediaExtract continue en arrière-plan",
                                 "Les téléchargements en cours vont se terminer. Relancez MediaExtract pour rouvrir la fenêtre.")
            while dm.has_active() and not self.stop.is_set():
                time.sleep(2)
                if self.browser and self.browser.main_targets:
                    log.info("Fenêtre rouverte : arrêt annulé")
                    return
            notify.windows_toast("MediaExtract", "Tous les téléchargements sont terminés.")
        if self.browser and self.browser.main_targets:
            return
        self._shutdown()

    def run(self):
        import app as app_module
        self.app = app_module
        self.port = free_port()
        app_module.FLASK_PORT = self.port
        app_module.LAUNCHER = self
        app_module.start_services()

        from werkzeug.serving import make_server
        self.server = make_server("127.0.0.1", self.port, app_module.app, threaded=True)
        threading.Thread(target=self.server.serve_forever, name="flask", daemon=True).start()
        self._write_instance()
        log.info("Serveur prêt : %s", self.url)

        from core.browser import BrowserController
        from core.downloads import get_manager
        self.browser = BrowserController(self.url, on_main_closed=self.on_main_closed, on_bridge=app_module.handle_bridge)
        launched = False
        if self.browser.available:
            try:
                launched = self.browser.launch()
                app_module.BROWSER = self.browser
                get_manager().cookie_provider = self.browser.export_cookies
                threading.Thread(target=self._watch_browser, daemon=True).start()
            except Exception as e:
                log.exception("Lancement Edge impossible : %s", e)
        if not launched:
            log.warning("Navigateur intégré indisponible — ouverture dans le navigateur par défaut")
            webbrowser.open(self.url)
            threading.Thread(target=self._watch_tab, daemon=True).start()
        else:
            self._write_instance()

        # Raccourcis créés au premier lancement
        marker = os.path.join(paths.HOME, ".shortcuts_v2")
        if sys.platform == "win32" and not os.path.exists(marker) and not os.environ.get("MEDIAEXTRACT_HOME") \
                and not os.path.isfile(os.path.join(BASE_DIR, "portable.flag")) and not os.path.isfile(os.path.join(BASE_DIR, "installed.flag")):
            if create_shortcuts():
                open(marker, "w").close()

        self.stop.wait()
        log.info("Arrêt du serveur")
        try:
            get_manager()._save_history()   # dernier état de la file, même si l'arrêt est brutal
        except Exception:
            log.exception("sauvegarde finale")
        try:
            self.server.shutdown()
        except Exception:
            pass
        try:
            inst = _read_instance()
            if inst and inst.get("pid") == os.getpid():
                os.remove(paths.INSTANCE_FILE)
        except Exception:
            pass

    def _watch_tab(self):
        """Sans navigateur piloté (Firefox…) : arrêt une minute après la fermeture de l'onglet, file terminée."""
        from core import events
        from core.downloads import get_manager
        idle = 0
        while not self.stop.is_set():
            time.sleep(5)
            idle = 0 if events.subscriber_count() or get_manager().has_active() else idle + 5
            if idle >= 60:
                log.info("Onglet fermé")
                self._shutdown()

    def _watch_browser(self):
        self.browser.wait_closed()
        if not self._closing:
            log.info("Navigateur fermé")
            self.on_main_closed()


def main(argv):
    log.info("=" * 60)
    log.info("MediaExtract %s — Python %s — %s", APP_VERSION, sys.version.split()[0], sys.executable)
    if "--wait-pid" in argv:
        try:
            pid = int(argv[argv.index("--wait-pid") + 1])
            for _ in range(60):
                if not _pid_alive(pid):
                    break
                time.sleep(0.25)
        except Exception:
            pass
    if "--desinstaller" in argv:
        import ctypes
        from core import installer
        if existing_instance():
            message_box("Fermez MediaExtract, puis recommencez.", icon=0x30)
        elif ctypes.windll.user32.MessageBoxW(0, "Désinstaller MediaExtract ?\n\nVos fichiers téléchargés et vos réglages sont conservés.",
                                              "MediaExtract", 0x24 | 0x10000) == 6:
            try:
                installer.uninstall()
            except Exception as e:
                log.exception("désinstallation")
                message_box(f"Désinstallation impossible : {e}", icon=0x10)
        return
    if "--create-shortcuts" in argv:
        ok = create_shortcuts()
        message_box("Raccourcis MediaExtract créés sur le Bureau et dans le menu Démarrer." if ok
                    else "Impossible de créer les raccourcis (voir le journal).")
        return
    inst = existing_instance()
    if inst:
        log.info("Instance déjà active (port %s) : mise au premier plan", inst["port"])
        try:
            _api(inst["port"], inst["token"], "/api/app/focus", "POST")
        except Exception:
            pass
        return
    missing = []
    for mod in ("flask", "yt_dlp", "requests", "bs4", "websockets"):
        try:
            __import__(mod)
        except Exception:
            missing.append(mod)
    if missing:
        message_box("Composants manquants : " + ", ".join(missing) + "\n\nRéinstallez MediaExtract (ou lancez INSTALLER.bat si vous utilisez le code source).",
                    icon=0x10)
        return
    try:
        Launcher().run()
    except Exception as e:
        log.exception("Erreur fatale")
        message_box(f"MediaExtract n'a pas pu démarrer.\n\n{e}\n\nJournal : {paths.LOG_FILE}", icon=0x10)


def _pid_alive(pid):
    if sys.platform == "win32":
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


if __name__ == "__main__":
    main(sys.argv[1:])
