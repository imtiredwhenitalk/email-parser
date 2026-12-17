"""Shared IMAP handling for supported email providers."""

import email
import imaplib
import json
import re
import ssl
from email import policy
from email.message import Message
from pathlib import Path
from urllib.parse import urlsplit

from .reports import write_bindings_report, write_mail_report


SERVICE_DOMAINS = {
    "RuTube": ("rutube.ru",),
    "VK": ("vk.com", "vk.ru"),
    "Одноклассники": ("ok.ru",),
    "Яндекс": ("yandex.ru", "ya.ru"),
    "Почта Mail.ru": ("mail.ru",),
    "Госуслуги": ("gosuslugi.ru",),
    "Ozon": ("ozon.ru",),
    "Wildberries": ("wildberries.ru", "wb.ru"),
    "Авито": ("avito.ru",),
    "Дзен": ("dzen.ru",),
    "Сбер": ("sber.ru", "sberbank.ru"),
    "Т-Банк": ("tbank.ru", "tinkoff.ru"),
    "Почта России": ("pochta.ru",),
    "Кинопоиск": ("kinopoisk.ru",),
}
REGISTRATION_TERMS = (
    "регистрац",
    "подтвержден",
    "подтвердите",
    "код подтверждения",
    "код входа",
    "аккаунт создан",
    "создан аккаунт",
    "добро пожаловать",
    "восстановить пароль",
    "verify your email",
    "confirm your email",
    "account created",
    "welcome",
)
URL_PATTERN = re.compile(
    r"""(?i)(?:https?://|www\.)[^\s<>"']+|"""
    r"""(?<![@\w.-])(?:[a-z0-9-]+\.)+(?:ru|рф)(?:/[^\s<>"']*)?"""
)
TRAILING_URL_CHARACTERS = ".,;:!?)]}>»"


def safe_name(value: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")
    return name or "unnamed"


def _is_attachment(part: Message) -> bool:
    return part.get_content_disposition() == "attachment" or bool(
        part.get_filename()
    )


def _message_text(message: Message) -> str:
    chunks = []
    for part in message.walk():
        if part.is_multipart() or _is_attachment(part):
            continue
        if part.get_content_maintype() != "text":
            continue

        payload = part.get_payload(decode=True)
        if payload is None:
            raw_payload = part.get_payload()
            if isinstance(raw_payload, str):
                chunks.append(raw_payload)
            continue

        charset = part.get_content_charset() or "utf-8"
        try:
            chunks.append(payload.decode(charset, errors="replace"))
        except LookupError:
            chunks.append(payload.decode("utf-8", errors="replace"))
    return "\n".join(chunks)


def _matches_download_filter(message: Message, special_symbols: list[str]) -> bool:
    if any(_is_attachment(part) for part in message.walk()):
        return True

    searchable_text = f"{message.get('Subject', '')}\n{_message_text(message)}"
    return any(symbol in searchable_text for symbol in special_symbols)


def _service_evidence(
    message: Message,
    uid: str,
    text: str,
    folder_name: str,
) -> list[dict[str, object]]:
    sender = str(message.get("From", ""))
    subject = str(message.get("Subject", ""))
    date = str(message.get("Date", ""))
    searchable_text = f"{sender}\n{subject}\n{text}"
    lowered_text = searchable_text.lower()
    urls = [
        match.group(0).rstrip(TRAILING_URL_CHARACTERS)
        for match in URL_PATTERN.finditer(searchable_text)
    ]
    evidence = []

    for service, domains in SERVICE_DOMAINS.items():
        found_domains = [
            domain
            for domain in domains
            if re.search(
                rf"(?<![\w.-])(?:[\w-]+\.)*{re.escape(domain)}(?![\w.-])",
                searchable_text,
                flags=re.IGNORECASE,
            )
        ]
        if not found_domains:
            continue

        matching_urls = []
        for url in urls:
            candidate = url if "://" in url else f"https://{url}"
            hostname = (urlsplit(candidate).hostname or "").lower()
            if any(
                hostname == domain or hostname.endswith(f".{domain}")
                for domain in found_domains
            ):
                matching_urls.append(candidate)

        registration_terms = [
            term for term in REGISTRATION_TERMS if term in lowered_text
        ]
        evidence.append(
            {
                "uid": uid,
                "folder": folder_name,
                "service": service,
                "domains": found_domains,
                "links": sorted(set(matching_urls)),
                "registration_terms": registration_terms,
                "sender": sender,
                "subject": subject,
                "date": date,
            }
        )
    return evidence


def _save_message(
    message: Message,
    raw_message: bytes,
    message_dir: Path,
    uid: str,
) -> None:
    attachment_dir = message_dir / "attachments"
    attachment_index = 0
    for part in message.walk():
        if not _is_attachment(part):
            continue

        attachment_index += 1
        filename = safe_name(
            part.get_filename() or f"attachment-{attachment_index}"
        )
        payload = part.get_payload(decode=True) or b""
        attachment_dir.mkdir(parents=True, exist_ok=True)
        (attachment_dir / f"{attachment_index:02d}_{filename}").write_bytes(payload)

    message_dir.mkdir(parents=True, exist_ok=True)
    metadata = {
        "uid": uid,
        "sender": str(message.get("From", "")),
        "subject": str(message.get("Subject", "")),
        "date": str(message.get("Date", "")),
    }
    (message_dir / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (message_dir / "message.eml").write_bytes(raw_message)


def process_mailbox(
    account: dict[str, object],
    output_dir: Path,
    *,
    default_host: str,
    download: bool,
    create_report: bool,
    find_links: bool,
) -> dict[str, object]:
    email_address = str(account["email"])
    mailbox = str(account["mailbox"])
    host = str(account.get("host") or default_host)
    port = int(account["port"])
    account_dir = output_dir / safe_name(email_address) / safe_name(mailbox)
    messages = []
    bindings = []
    downloaded = 0
    checked = 0

    with imaplib.IMAP4_SSL(
        host, port, ssl_context=ssl.create_default_context()
    ) as connection:
        connection.login(email_address, str(account["password"]))
        status, _ = connection.select(mailbox, readonly=True)
        if status != "OK":
            raise imaplib.IMAP4.error(f"Could not select mailbox {mailbox!r}")

        status, search_data = connection.uid("search", None, "ALL")
        if status != "OK":
            raise imaplib.IMAP4.error("Could not search the selected mailbox")

        message_uids = search_data[0].split() if search_data and search_data[0] else []
        for raw_uid in message_uids:
            uid = raw_uid.decode("ascii")
            status, fetch_data = connection.uid(
                "fetch", raw_uid, "(BODY.PEEK[])"
            )
            if status != "OK":
                raise imaplib.IMAP4.error(f"Could not fetch message UID {uid}")

            raw_message = next(
                (
                    item[1]
                    for item in fetch_data
                    if isinstance(item, tuple) and isinstance(item[1], bytes)
                ),
                None,
            )
            if raw_message is None:
                raise imaplib.IMAP4.error(
                    f"Server returned no message data for UID {uid}"
                )

            message = email.message_from_bytes(raw_message, policy=policy.default)
            subject = str(message.get("Subject", "")) or "no-subject"
            sender = str(message.get("From", "")) or "unknown-sender"
            folder_name = (
                f"{uid}_{safe_name(subject)[:80]}"
            )
            message_dir = account_dir / folder_name
            text = _message_text(message)
            checked += 1

            if find_links:
                bindings.extend(_service_evidence(message, uid, text, folder_name))
            message_is_saved = (message_dir / "message.eml").exists()
            if download and _matches_download_filter(
                message, account["special_symbols"]
            ):
                if not message_is_saved:
                    _save_message(message, raw_message, message_dir, uid)
                    downloaded += 1
                    message_is_saved = True
            if create_report:
                messages.append(
                    {
                        "uid": uid,
                        "folder": folder_name,
                        "sender": sender,
                        "subject": subject,
                        "date": str(message.get("Date", "")),
                        "saved": str(message_is_saved).lower(),
                    }
                )

    report_path = account_dir / "report.html"
    bindings_path = account_dir / "bindings.html"
    if create_report:
        account_dir.mkdir(parents=True, exist_ok=True)
        write_mail_report(report_path, email_address, messages, find_links)
    if find_links:
        account_dir.mkdir(parents=True, exist_ok=True)
        write_bindings_report(bindings_path, email_address, bindings)

    return {
        "checked": checked,
        "downloaded": downloaded,
        "report_path": report_path,
        "bindings_path": bindings_path,
    }
