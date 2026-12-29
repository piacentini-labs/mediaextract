"""Lecture / écriture JSON atomiques et thread-safe."""
import json
import os
import threading

_lock = threading.RLock()


def load_json(path, default):
    with _lock:
        try:
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            # Fichier corrompu : on le met de côté au lieu de planter.
            try:
                os.replace(path, path + ".corrompu")
            except Exception:
                pass
        return default() if callable(default) else default


def save_json(path, data):
    with _lock:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
