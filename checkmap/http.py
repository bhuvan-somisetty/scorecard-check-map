"""Small HTTP helper: JSON/text GET with a descriptive User-Agent and an on-disk cache.

The cache keeps reruns cheap and makes a run reproducible from the saved responses.
"""

import hashlib
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

USER_AGENT = "scorecard-check-map/0.1 (+https://github.com/bhuvan-somisetty)"
CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache"


def _cache_path(url: str) -> Path:
    return CACHE_DIR / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")


def get_text(url: str, use_cache: bool = True, retries: int = 3) -> str | None:
    """Return the body of url, or None on a 404. Other errors are retried, then raised."""
    path = _cache_path(url)
    if use_cache and path.exists():
        cached = json.loads(path.read_text(encoding="utf-8"))
        return cached["body"]

    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read().decode("utf-8")
            break
        except urllib.error.HTTPError as err:
            if err.code == 404:
                body = None
                break
            if attempt == retries - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == retries - 1:
                raise
        time.sleep(2 * (attempt + 1))

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"url": url, "body": body}), encoding="utf-8")
    return body


def get_json(url: str, use_cache: bool = True):
    body = get_text(url, use_cache=use_cache)
    return None if body is None else json.loads(body)
