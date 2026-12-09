"""Gemeinsame HTTP-Sitzung mit Retries, freundlichem User-Agent und robots.txt-Prüfung."""
import threading
import urllib.robotparser
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 JobRadar/1.0")

_local = threading.local()


def session() -> requests.Session:
    s = getattr(_local, "s", None)
    if s is None:
        s = requests.Session()
        retry = Retry(total=1, connect=1, read=0, backoff_factor=0.5, status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=("GET", "POST"))
        ad = HTTPAdapter(max_retries=retry, pool_connections=4, pool_maxsize=8)
        s.mount("http://", ad)
        s.mount("https://", ad)
        s.headers.update({"User-Agent": UA, "Accept-Language": "de-DE,de;q=0.9,en;q=0.6"})
        _local.s = s
    return s


_robots = {}
_robots_lock = threading.Lock()


def erlaubt(url: str) -> bool:
    """robots.txt respektieren (bei Fehlern: erlaubt)."""
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    with _robots_lock:
        rp = _robots.get(base)
    if rp is None:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = session().get(base + "/robots.txt", timeout=(5, 6))
            if r.status_code == 200 and "text" in r.headers.get("content-type", "text"):
                rp.parse(r.text.splitlines())
            else:
                rp.parse([])
        except Exception:
            rp.parse([])
        with _robots_lock:
            _robots[base] = rp
    try:
        return rp.can_fetch(UA, url)
    except Exception:
        return True


MAX_BYTES = 3_000_000


class _Antwort:
    """Schlanke Antwort mit begrenzter Größe und harter Gesamtzeit."""
    def __init__(self, r, content):
        self.status_code, self.headers, self.url, self.content = r.status_code, r.headers, r.url, content
        self.encoding = r.encoding

    @property
    def text(self):
        return self.content.decode(self.encoding or "utf-8", errors="replace")

    def json(self):
        import json
        return json.loads(self.content)

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)


def get(url, timeout=(6, 12), max_sekunden=25, **kw):
    """GET mit Größenlimit und harter Gesamtzeit (gegen hängende/riesige Antworten)."""
    import time
    t0 = time.time()
    with session().get(url, timeout=timeout, stream=True, **kw) as r:
        teile, n = [], 0
        for chunk in r.iter_content(64 * 1024):
            teile.append(chunk)
            n += len(chunk)
            if n > MAX_BYTES or time.time() - t0 > max_sekunden:
                break
        return _Antwort(r, b"".join(teile))
