"""Timeweb IMAP integration."""

from pathlib import Path
from typing import Any

from .imap_client import process_mailbox as _process_mailbox


DEFAULT_HOST = "imap.timeweb.ru"


def process_mailbox(
    account: dict[str, Any],
    output_dir: Path,
    *,
    download: bool,
    create_report: bool,
    find_links: bool,
) -> dict[str, object]:
    return _process_mailbox(
        account,
        output_dir,
        default_host=DEFAULT_HOST,
        download=download,
        create_report=create_report,
        find_links=find_links,
    )
