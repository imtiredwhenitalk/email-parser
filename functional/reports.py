"""HTML report generation."""

import html
from pathlib import Path
from urllib.parse import quote


def _escape(value: str) -> str:
    return html.escape(value, quote=True)


def write_mail_report(
    path: Path,
    email_address: str,
    messages: list[dict[str, str]],
    has_bindings_report: bool,
) -> None:
    rows = []
    for message in messages:
        if message["saved"] == "true":
            message_link = quote(message["folder"] + "/message.eml")
            message_location = f'<a href="{message_link}">Open message</a>'
        else:
            message_location = "Not downloaded"
        rows.append(
            "<tr>"
            f"<td>{_escape(message['date'])}</td>"
            f"<td>{_escape(message['sender'])}</td>"
            f"<td>{_escape(message['subject'])}</td>"
            f"<td>{message_location}</td>"
            "</tr>"
        )
    bindings_link = (
        '<p><a href="bindings.html">Open service-link evidence report</a></p>'
        if has_bindings_report
        else ""
    )
    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Email report: {_escape(email_address)}</title>
<style>
body {{ font-family: sans-serif; margin: 2rem; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: .5rem; text-align: left; }}
th {{ background: #f2f2f2; }}
</style>
</head>
<body>
<h1>Email report</h1>
<p>Mailbox: {_escape(email_address)}</p>
<p>Messages checked: {len(messages)}</p>
{bindings_link}
<table>
<thead><tr><th>Date</th><th>Sender</th><th>Subject</th><th>Message</th></tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
</body>
</html>
"""
    path.write_text(document, encoding="utf-8")


def write_bindings_report(
    path: Path,
    email_address: str,
    evidence: list[dict[str, object]],
) -> None:
    rows = []
    for item in evidence:
        links = item["links"]
        link_markup = "<br>".join(
            f'<a href="{_escape(link)}" rel="noopener noreferrer">'
            f"{_escape(link)}</a>"
            for link in links
        ) or "No clickable link found"
        terms = ", ".join(item["registration_terms"]) or "No registration phrase detected"
        rows.append(
            "<tr>"
            f"<td>{_escape(item['service'])}</td>"
            f"<td>{_escape(item['date'])}</td>"
            f"<td>{_escape(item['sender'])}</td>"
            f"<td>{_escape(item['subject'])}</td>"
            f"<td>{_escape(terms)}</td>"
            f"<td>{link_markup}</td>"
            "</tr>"
        )
    empty_message = (
        "<p>No matching service domains were found in the checked messages.</p>"
        if not evidence
        else ""
    )
    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Service-link evidence: {_escape(email_address)}</title>
<style>
body {{ font-family: sans-serif; margin: 2rem; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: .5rem; text-align: left; }}
th {{ background: #f2f2f2; }}
</style>
</head>
<body>
<h1>Possible account-link evidence</h1>
<p>Mailbox: {_escape(email_address)}</p>
<p>This report only identifies service domains and registration phrases found
in email. It cannot confirm that an account exists or find every account linked
to this address.</p>
{empty_message}
<table>
<thead><tr><th>Service</th><th>Date</th><th>Sender</th><th>Subject</th>
<th>Registration-related phrases</th><th>Links found</th></tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
</body>
</html>
"""
    path.write_text(document, encoding="utf-8")
