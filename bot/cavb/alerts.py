"""Alertas por Telegram (opcional: si no hay token, no hace nada)."""
import json
import logging
import queue
import threading
import urllib.request

log = logging.getLogger("cavb.alerts")


class Telegram:
    def __init__(self, token, chat_id, prefix="CAVB"):
        self.token = token
        self.chat_id = chat_id
        self.prefix = prefix
        self.q = queue.Queue(maxsize=500)
        if self.enabled:
            threading.Thread(target=self._loop, daemon=True, name="telegram").start()

    @property
    def enabled(self):
        return bool(self.token and self.chat_id)

    def send(self, text):
        if not self.enabled:
            return
        try:
            self.q.put_nowait(f"[{self.prefix}] {text}")
        except queue.Full:
            pass

    def _loop(self):
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        while True:
            text = self.q.get()
            body = json.dumps({"chat_id": self.chat_id, "text": text, "disable_web_page_preview": True}).encode()
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=15).read()
            except Exception as exc:  # noqa: BLE001
                log.warning("Telegram fallo: %s", exc)
