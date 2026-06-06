from __future__ import annotations

import configparser
from pathlib import Path


def write_dlubal_api_key(
    *,
    config_path: str | Path,
    key_name: str,
    api_key: str,
) -> dict[str, object]:
    path = Path(config_path)
    normalized_name = str(key_name or "default").strip() or "default"
    normalized_key = str(api_key or "").strip()
    if not normalized_key:
        raise ValueError("api_key must not be empty.")

    config = configparser.ConfigParser()
    if path.exists():
        config.read(path, encoding="utf-8")
    if "api_keys" not in config:
        config["api_keys"] = {}
    config["api_keys"][normalized_name] = normalized_key

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        config.write(handle)

    return dlubal_secret_status(path, normalized_name)


def dlubal_secret_status(
    config_path: str | Path,
    key_name: str,
) -> dict[str, object]:
    path = Path(config_path)
    normalized_name = str(key_name or "default").strip() or "default"
    configured = False
    if path.exists():
        config = configparser.ConfigParser()
        config.read(path, encoding="utf-8")
        configured = bool(
            config.has_section("api_keys")
            and config.has_option("api_keys", normalized_name)
            and str(config["api_keys"][normalized_name]).strip()
        )
    return {
        "configured": configured,
        "key_name": normalized_name,
        "config_path": str(path),
    }

