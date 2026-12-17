"""Command-line entry point for the email parser."""

import argparse
import imaplib
import sys
from pathlib import Path

from functional import beget, timeweb
from functional.config import load_accounts


PROVIDERS = {
    "beget": beget.process_mailbox,
    "timeweb": timeweb.process_mailbox,
}


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download email and create HTML reports."
    )
    parser.add_argument(
        "--email-dir",
        type=Path,
        default=Path("email"),
        help="Folder containing one JSON file per email account (default: email)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("downloads"),
        help="Output folder (default: downloads)",
    )
    parser.add_argument("--beget", action="store_true", help="Process Beget accounts")
    parser.add_argument(
        "--timeweb", action="store_true", help="Process Timeweb accounts"
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Save messages containing configured symbols or attachments",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Create an HTML summary of messages",
    )
    parser.add_argument(
        "--links",
        action="store_true",
        help="Scan messages for evidence of links to popular Russian services",
    )
    return parser.parse_args()


def main() -> int:
    args = _arguments()
    selected_providers = {
        provider
        for provider, selected in (
            ("beget", args.beget),
            ("timeweb", args.timeweb),
        )
        if selected
    }
    selected_actions = args.download or args.report or args.links
    download = args.download or not selected_actions
    create_report = args.report or not selected_actions
    find_links = args.links or not selected_actions

    try:
        accounts = load_accounts(args.email_dir)
        if selected_providers:
            accounts = [
                account
                for account in accounts
                if account["provider"] in selected_providers
            ]
        if not accounts:
            selected = ", ".join(sorted(selected_providers)) or "any provider"
            raise ValueError(f"No email accounts found for {selected}")

        for account in accounts:
            result = PROVIDERS[account["provider"]](
                account,
                args.output_dir,
                download=download,
                create_report=create_report,
                find_links=find_links,
            )
            print(
                f"{account['email']}: downloaded {result['downloaded']}, "
                f"checked {result['checked']} messages"
            )
            if create_report:
                print(f"  HTML report: {result['report_path']}")
            if find_links:
                print(f"  Service evidence: {result['bindings_path']}")
        return 0
    except (OSError, UnicodeError, ValueError, imaplib.IMAP4.error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
