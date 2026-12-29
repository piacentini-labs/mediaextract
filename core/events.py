"""Bus d'événements → flux SSE vers l'interface (temps réel)."""
import json
import queue
import threading
import time

_subscribers = []
_lock = threading.Lock()


def publish(kind, data=None):
    msg = json.dumps({"type": kind, "data": data, "ts": time.time()}, ensure_ascii=False, default=str)
    with _lock:
        subs = list(_subscribers)
    for q in subs:
        try:
            q.put_nowait(msg)
        except queue.Full:
            pass


def toast(message, level="info", **extra):
    publish("toast", dict({"message": message, "level": level}, **extra))


def stream():
    """Générateur SSE : un abonné par connexion."""
    q = queue.Queue(maxsize=500)
    with _lock:
        _subscribers.append(q)
    try:
        yield "retry: 1500\n\n"
        while True:
            try:
                msg = q.get(timeout=15)
                yield f"data: {msg}\n\n"
            except queue.Empty:
                yield ": ping\n\n"
    finally:
        with _lock:
            if q in _subscribers:
                _subscribers.remove(q)


def subscriber_count():
    with _lock:
        return len(_subscribers)
