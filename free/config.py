import json
import os
import stat
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("FREE_HARNESS_HOME", str(Path.home() / ".free_harness")))
CONFIG_FILE = CONFIG_DIR / "config.json"


def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_config(config):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
    tmp.replace(CONFIG_FILE)
    os.chmod(CONFIG_FILE, stat.S_IRUSR | stat.S_IWUSR)


def get_key(config, provider_id):
    value = config.get("api_keys", {}).get(provider_id, "")
    return value.strip() if isinstance(value, str) else ""


def set_key(config, provider_id, key):
    keys = config.setdefault("api_keys", {})
    if key:
        keys[provider_id] = key.strip()
    else:
        keys.pop(provider_id, None)
    save_config(config)


def mask_key(key):
    if not key:
        return "(yok)"
    if len(key) <= 10:
        return key[:3] + "..." + key[-2:]
    return key[:6] + "..." + key[-4:]
