"""Loading and validation for per-mailbox JSON configuration files."""

import json
from pathlib import Path
from typing import Any


DEFAULT_PROVIDERS = {"beget", "timeweb"}


def _validate_account(account: Any, source: Path, index: int) -> dict[str, Any]:
    location = f"{source.name}: account {index}"
    if not isinstance(account, dict):
        raise ValueError(f"{location} must be a JSON object")

    provider = account.get("provider")
    if not isinstance(provider, str):
        raise ValueError(f"{location}.provider must be 'beget' or 'timeweb'")
    provider = provider.strip().lower()
    if provider == "backet":
        provider = "beget"
    if provider not in DEFAULT_PROVIDERS:
        raise ValueError(f"{location}.provider must be 'beget' or 'timeweb'")

    for field in ("email", "password"):
        if not isinstance(account.get(field), str) or not account[field]:
            raise ValueError(f"{location}.{field} must be a non-empty string")

    host = account.get("host")
    if host is not None and (not isinstance(host, str) or not host):
        raise ValueError(f"{location}.host must be a non-empty string")
    mailbox = account.get("mailbox", "INBOX")
    if not isinstance(mailbox, str) or not mailbox:
        raise ValueError(f"{location}.mailbox must be a non-empty string")
    port = account.get("port", 993)
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError(f"{location}.port must be between 1 and 65535")
    symbols = account.get("special_symbols", [])
    if not isinstance(symbols, list) or not all(
        isinstance(symbol, str) and symbol for symbol in symbols
    ):
        raise ValueError(
            f"{location}.special_symbols must be a list of non-empty strings"
        )

    return {
        "provider": provider,
        "email": account["email"],
        "password": account["password"],
        "host": host,
        "port": port,
        "mailbox": mailbox,
        "special_symbols": symbols,
    }


def load_accounts(email_dir: Path) -> list[dict[str, Any]]:
    """Read account objects from JSON files directly inside the email folder."""
    if not email_dir.is_dir():
        raise FileNotFoundError(f"Email configuration folder not found: {email_dir}")

    config_files = sorted(email_dir.glob("*.json"))
    if not config_files:
        raise FileNotFoundError(f"No JSON account files found in {email_dir}")

    accounts = []
    for config_file in config_files:
        with config_file.open("r", encoding="utf-8") as file:
            config = json.load(file)
        if isinstance(config, dict) and "accounts" in config:
            raw_accounts = config["accounts"]
            if not isinstance(raw_accounts, list):
                raise ValueError(f"{config_file.name}: 'accounts' must be a list")
        else:
            raw_accounts = [config]

        accounts.extend(
            _validate_account(account, config_file, index)
            for index, account in enumerate(raw_accounts, start=1)
        )

    return accounts
