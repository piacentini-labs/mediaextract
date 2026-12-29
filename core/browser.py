"""
Contrôleur Microsoft Edge via le protocole DevTools (CDP).

Pourquoi Edge ? Smart App Control (Windows 11) bloque les exécutables et DLL non
signés : pywebview/pythonnet et tout .exe PyInstaller sont refusés. msedge.exe
est signé par Microsoft : l'interface s'ouvre en « mode application » (fenêtre
sans barre d'adresse) et le navigateur intégré est un vrai navigateur.

Le CDP permet :
  • d'injecter la barre MediaExtract dans chaque page visitée (boutons
    « Télécharger cette vidéo / MP3 / toute la playlist », bouton sur chaque miniature YouTube) ;
  • de recevoir les clics de cette barre sans passer par HTTP (aucun blocage CSP/CORS) ;
  • d'exporter les cookies de session → téléchargement des contenus nécessitant une connexion.
"""
import hashlib
import itertools
import json
import logging
import os
import socket
import subprocess
import threading
import time
import urllib.request
from urllib.parse import urlparse

from . import events, paths, settings, tools

log = logging.getLogger("browser")
TOOLBAR_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inject_toolbar.js")


def free_port(start=9400, end=9800):
    import random
    ports = list(range(start, end))
    random.shuffle(ports)
    for p in ports:
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    raise RuntimeError("aucun port libre")


class CDP:
    """Client CDP minimaliste (WebSocket synchrone + thread de lecture)."""

    def __init__(self, ws_url):
        from websockets.sync.client import connect
        self.ws = connect(ws_url, max_size=None, open_timeout=15, ping_interval=None, compression=None)
        self._ids = itertools.count(1)
        self._pending = {}
        self._lock = threading.Lock()
        self._send_lock = threading.Lock()
        self.handlers = {}
        self.closed = threading.Event()
        threading.Thread(target=self._reader, name="cdp-reader", daemon=True).start()

    def on(self, method, fn):
        self.handlers.setdefault(method, []).append(fn)

    def _reader(self):
        try:
            for raw in self.ws:
                msg = json.loads(raw)
                if "id" in msg:
                    with self._lock:
                        slot = self._pending.pop(msg["id"], None)
                    if slot:
                        slot[1].update(msg)
                        slot[0].set()
                else:
                    for fn in self.handlers.get(msg.get("method"), []):
                        try:
                            threading.Thread(target=fn, args=(msg.get("params", {}), msg.get("sessionId")), daemon=True).start()
                        except Exception:
                            log.exception("gestionnaire CDP")
        except Exception as e:
            log.info("CDP fermé : %s", e)
        finally:
            self.closed.set()
            with self._lock:
                for ev, box in self._pending.values():
                    box["error"] = {"message": "connexion fermée"}
                    ev.set()

    def send(self, method, params=None, session=None, timeout=15):
        mid = next(self._ids)
        msg = {"id": mid, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        ev, box = threading.Event(), {}
        with self._lock:
            self._pending[mid] = (ev, box)
        with self._send_lock:
            self.ws.send(json.dumps(msg))
        if not ev.wait(timeout):
            with self._lock:
                self._pending.pop(mid, None)
            raise TimeoutError(method)
        if "error" in box:
            raise RuntimeError(f"{method}: {box['error'].get('message')}")
        return box.get("result", {})

    def fire(self, method, params=None, session=None):
        """Envoi sans attendre la réponse."""
        msg = {"id": next(self._ids), "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        with self._send_lock:
            self.ws.send(json.dumps(msg))

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


class BrowserController:
    def __init__(self, app_url, on_main_closed=None, on_bridge=None):
        self.app_url = app_url.rstrip("/")
        self.app_origin = "{0.scheme}://{0.netloc}".format(urlparse(app_url))
        self.on_main_closed = on_main_closed
        self.on_bridge = on_bridge      # fonction(payload, page_url) -> réponse
        self.exe = tools.edge_path() or tools.chrome_path()
        self.port = None
        self.proc = None
        self.cdp = None
        self.main_targets = set()
        self.sessions = {}              # targetId -> sessionId
        self.target_urls = {}           # targetId -> url
        self.last_page = None           # dernier onglet navigué (hors interface)
        self._attach_lock = threading.Lock()
        self._toolbar_src = None

    @property
    def available(self):
        return bool(self.exe)

    def _toolbar(self):
        if self._toolbar_src is None:
            with open(TOOLBAR_FILE, "r", encoding="utf-8") as f:
                self._toolbar_src = f.read().replace("__ME_APP_URL__", self.app_url)
        return self._toolbar_src

    # ── Lancement ───────────────────────────────────────────────────────
    def launch(self, width=1320, height=860):
        self.port = free_port()
        os.makedirs(paths.EDGE_PROFILE, exist_ok=True)
        args = [
            self.exe,
            f"--app={self.app_url}/",
            f"--user-data-dir={paths.EDGE_PROFILE}",
            f"--remote-debugging-port={self.port}",
            "--remote-allow-origins=http://127.0.0.1",
            f"--window-size={width},{height}",
            "--no-first-run", "--no-default-browser-check", "--disable-background-mode",
            "--hide-crash-restore-bubble", "--disable-session-crashed-bubble",
            "--autoplay-policy=no-user-gesture-required",
            "--disable-features=msEdgeSidebarV2,msHubApps,msEdgeShoppingUI,msImplicitSignin,msSignInPromo,"
            "msEdgeCollectionsFeature,EdgeCopilot,msUndersideButton,msWebAssist",
        ]
        log.info("Lancement navigateur : %s (CDP %d)", os.path.basename(self.exe), self.port)
        self.proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ws_url = None
        for _ in range(120):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/version", timeout=1) as r:
                    ws_url = json.load(r)["webSocketDebuggerUrl"]
                break
            except Exception:
                if self.proc.poll() is not None and self.proc.returncode not in (0, None):
                    break
                time.sleep(0.25)
        if not ws_url:
            raise RuntimeError("Le navigateur n'a pas répondu (CDP).")
        self.cdp = CDP(ws_url)
        self.cdp.on("Target.targetCreated", self._on_target_created)
        self.cdp.on("Target.targetInfoChanged", self._on_target_changed)
        self.cdp.on("Target.targetDestroyed", self._on_target_destroyed)
        self.cdp.on("Target.detachedFromTarget", self._on_detached)
        self.cdp.on("Runtime.bindingCalled", self._on_binding)
        self.cdp.send("Target.setDiscoverTargets", {"discover": True})
        for t in self.cdp.send("Target.getTargets")["targetInfos"]:
            self._on_target_created({"targetInfo": t}, None)
        try:
            self.cdp.send("Browser.grantPermissions", {"origin": self.app_origin,
                                                       "permissions": ["notifications", "clipboardReadWrite", "clipboardSanitizedWrite"]})
        except Exception as e:
            log.debug("permissions : %s", e)
        return True

    def is_alive(self):
        return self.cdp is not None and not self.cdp.closed.is_set()

    def wait_closed(self):
        if self.cdp:
            self.cdp.closed.wait()

    # ── Suivi des onglets ───────────────────────────────────────────────
    def _is_app(self, url):
        return (url or "").startswith(self.app_origin)

    def _on_target_created(self, p, _sid):
        t = p["targetInfo"]
        if t.get("type") != "page":
            return
        tid = t["targetId"]
        self.target_urls[tid] = t.get("url", "")
        if self._is_app(t.get("url")):
            self.main_targets.add(tid)
        else:
            threading.Thread(target=self._attach, args=(tid,), daemon=True).start()

    def _on_target_changed(self, p, _sid):
        t = p["targetInfo"]
        if t.get("type") != "page":
            return
        tid = t["targetId"]
        url = t.get("url", "")
        self.target_urls[tid] = url
        if self._is_app(url):
            self.main_targets.add(tid)
        else:
            self.main_targets.discard(tid)
            if url.startswith("http"):
                self.last_page = {"targetId": tid, "url": url, "title": t.get("title", ""), "ts": time.time()}
            if tid not in self.sessions:
                threading.Thread(target=self._attach, args=(tid,), daemon=True).start()

    def _on_target_destroyed(self, p, _sid):
        tid = p.get("targetId")
        self.sessions.pop(tid, None)
        self.target_urls.pop(tid, None)
        if tid in self.main_targets:
            self.main_targets.discard(tid)
            if not self.main_targets and self.on_main_closed:
                threading.Thread(target=self.on_main_closed, daemon=True).start()

    def _on_detached(self, p, _sid):
        for tid, sid in list(self.sessions.items()):
            if sid == p.get("sessionId"):
                self.sessions.pop(tid, None)

    def _attach(self, tid):
        with self._attach_lock:
            if tid in self.sessions or tid in self.main_targets:
                return
            try:
                sid = self.cdp.send("Target.attachToTarget", {"targetId": tid, "flatten": True})["sessionId"]
                self.sessions[tid] = sid
            except Exception as e:
                log.debug("attach %s : %s", tid, e)
                return
        try:
            src = self._toolbar()
            # Runtime.enable est indispensable : sans lui, la liaison est perdue quand
            # la page change de processus (ex. about:blank → youtube.com).
            self.cdp.send("Runtime.enable", {}, session=sid)
            self.cdp.send("Runtime.addBinding", {"name": "__meBridge"}, session=sid)
            self.cdp.send("Page.enable", {}, session=sid)
            self.cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": src, "runImmediately": True}, session=sid)
            self.cdp.send("Runtime.evaluate", {"expression": src, "allowUnsafeEvalBlockedByCSP": True}, session=sid)
        except Exception as e:
            log.debug("injection %s : %s", tid, e)

    # ── Pont barre d'outils ↔ MediaExtract ──────────────────────────────
    def _on_binding(self, p, sid):
        if p.get("name") != "__meBridge":
            return
        try:
            payload = json.loads(p.get("payload") or "{}")
        except ValueError:
            return
        rid = payload.get("id")
        page_url = payload.get("page") or ""
        try:
            res = self.on_bridge(payload, page_url) if self.on_bridge else {"ok": False}
        except Exception as e:
            log.exception("pont")
            res = {"ok": False, "error": str(e)[:300]}
        if rid is not None and sid:
            expr = f"window.__meReply && window.__meReply({json.dumps(rid)}, {json.dumps(res, ensure_ascii=False, default=str)})"
            try:
                self.cdp.fire("Runtime.evaluate", {"expression": expr}, session=sid)
            except Exception:
                pass

    # ── Actions ─────────────────────────────────────────────────────────
    def open_url(self, url):
        """Ouvre une page dans une vraie fenêtre de navigation (avec barre d'adresse et onglets)."""
        if not self.is_alive():
            raise RuntimeError("Navigateur non démarré")
        res = self.cdp.send("Target.createTarget", {"url": url, "newWindow": True})
        try:
            self.cdp.send("Target.activateTarget", {"targetId": res["targetId"]})
        except Exception:
            pass
        return res.get("targetId")

    def open_app_window(self):
        """Ouvre (ou rouvre) une fenêtre d'application MediaExtract."""
        if self.exe:
            subprocess.Popen([self.exe, f"--app={self.app_url}/", f"--user-data-dir={paths.EDGE_PROFILE}"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def focus_main(self):
        for tid in list(self.main_targets):
            try:
                self.cdp.send("Target.activateTarget", {"targetId": tid})
                win = self.cdp.send("Browser.getWindowForTarget", {"targetId": tid})
                if win.get("bounds", {}).get("windowState") == "minimized":
                    self.cdp.send("Browser.setWindowBounds", {"windowId": win["windowId"], "bounds": {"windowState": "normal"}})
                return True
            except Exception:
                continue
        self.open_app_window()
        return False

    def browse_tabs(self):
        return [{"targetId": t, "url": u} for t, u in self.target_urls.items() if not self._is_app(u) and u.startswith("http")]

    def evaluate_in(self, tid, expression):
        sid = self.sessions.get(tid)
        if not sid:
            return None
        return self.cdp.send("Runtime.evaluate", {"expression": expression, "returnByValue": True}, session=sid).get("result", {}).get("value")

    def close_all(self):
        try:
            if self.is_alive():
                self.cdp.send("Browser.close", timeout=5)
        except Exception:
            pass
        try:
            if self.proc and self.proc.poll() is None:
                self.proc.wait(timeout=5)
        except Exception:
            pass

    # ── Cookies de session (pour yt-dlp) ────────────────────────────────
    def export_cookies(self, url):
        if not self.is_alive():
            return None
        host = (urlparse(url).hostname or "").lower()
        if not host:
            return None
        parts = host.split(".")
        base = ".".join(parts[-2:]) if len(parts) >= 2 else host
        if base in ("co.uk", "com.br", "co.jp") and len(parts) >= 3:
            base = ".".join(parts[-3:])
        related = {base}
        if base in ("youtube.com", "youtu.be"):
            related |= {"youtube.com", "google.com"}
        cookies = self.cdp.send("Storage.getCookies", {}).get("cookies", [])
        sel = [c for c in cookies if any(c.get("domain", "").lstrip(".").endswith(d) for d in related)]
        if not sel:
            return None
        lines = ["# Netscape HTTP Cookie File", "# Exporté par MediaExtract (session du navigateur intégré)", ""]
        for c in sel:
            dom = c.get("domain", "")
            include_sub = "TRUE" if dom.startswith(".") else "FALSE"
            exp = int(c.get("expires") or 0)
            if exp < 0:
                exp = 0
            name = ("#HttpOnly_" + dom) if c.get("httpOnly") else dom
            lines.append("\t".join([name, include_sub, c.get("path", "/"), "TRUE" if c.get("secure") else "FALSE",
                                    str(exp), c.get("name", ""), c.get("value", "")]))
        fn = os.path.join(paths.COOKIE_DIR, hashlib.sha1(base.encode()).hexdigest()[:12] + ".txt")
        with open(fn, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return fn

    def logged_sites(self):
        """Domaines pour lesquels une session est ouverte (indicatif)."""
        if not self.is_alive():
            return []
        doms = {}
        for c in self.cdp.send("Storage.getCookies", {}).get("cookies", []):
            d = c.get("domain", "").lstrip(".")
            doms[d] = doms.get(d, 0) + 1
        return sorted(doms, key=lambda d: -doms[d])[:40]

    def clear_cookies(self):
        if self.is_alive():
            self.cdp.send("Storage.clearCookies", {})
        for f in os.listdir(paths.COOKIE_DIR):
            try:
                os.remove(os.path.join(paths.COOKIE_DIR, f))
            except OSError:
                pass


controller = None
