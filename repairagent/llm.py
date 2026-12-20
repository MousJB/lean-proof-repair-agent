"""Minimal client for OpenAI-compatible chat APIs (Mistral, OpenRouter, ...)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import requests

def load_models(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_env_file(path: str | Path = ".env") -> None:
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def chat(cfg: dict, messages: list[dict], temperature: float = 0.7, max_tokens: int = 4096, retries: int = 4) -> str:
    key = os.environ.get(cfg["key_env"])
    if not key:
        raise RuntimeError(f"Set {cfg['key_env']} (environment or .env file).")
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    body = {"model": cfg["model"], "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    last = None
    for attempt in range(retries):
        try:
            r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=180)
            if r.status_code in (429, 500, 502, 503, 504):
                last = f"HTTP {r.status_code}"
                time.sleep(2 ** attempt * 2)
                continue
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"]
            if isinstance(content, list):  # some APIs return content chunks
                content = "".join(c.get("text", "") for c in content if isinstance(c, dict))
            return content or ""
        except requests.RequestException as e:
            last = str(e)
            time.sleep(2 ** attempt)
    raise RuntimeError(f"API call failed after {retries} tries: {last}")
