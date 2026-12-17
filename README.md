# Email parser for Beget and Timeweb

The project uses only Python's standard library. Provider-specific entry points
are in `functional/beget.py` and `functional/timeweb.py`; shared IMAP and report
logic lives in `functional/`.

## Configure mailboxes

Put one JSON file per mailbox into the `email` folder, for example
`email\my-mailbox.json`:

```json
{
  "provider": "beget",
  "email": "you@example.com",
  "password": "your-mailbox-password",
  "mailbox": "INBOX",
  "special_symbols": ["#", "!!!"]
}
```

For Timeweb, set `"provider": "timeweb"`. `backet` is also accepted as an alias
for Beget. Optional `host` and `port` values override the provider defaults.
The default IMAP servers are `imap.beget.com:993` and `imap.timeweb.ru:993`.
`special_symbols` can be empty, in which case only messages with attachments
are selected for download. You may also use a JSON object with an `accounts`
array if one file should describe multiple mailboxes.

Mailbox credentials are sensitive. Keep them private; the default `email\*.json`
configuration files and `downloads\` output folder are ignored by Git.

## Run

```powershell
python main.py
```

If no action flags are supplied, the script downloads matching mail, creates a
message report, and scans for service-link evidence. Use the flags to select
providers and actions:

```powershell
python main.py --beget --download
python main.py --timeweb --report --links
python main.py --email-dir another-config-folder --output-dir another-output
```

- `--beget` and `--timeweb` restrict processing to the selected provider.
  Without either flag, the provider is read from each JSON file.
- `--download` saves messages whose subject/body contains a configured symbol
  or which have attachments.
- `--report` creates `report.html` with each message's sender, subject, date,
  and a link to the saved `.eml` file.
- `--links` creates `bindings.html` with evidence found in emails for popular
  Russian services such as RuTube, VK, Yandex, Gosuslugi, Ozon, Wildberries,
  Avito, and others.

Output is grouped under `downloads\<email>\<mailbox>\`. Each downloaded message
has its own folder containing `message.eml`, `metadata.json`, and an
`attachments\` subfolder when it has files. Messages are fetched with
`BODY.PEEK[]` and are not marked as read.

The service report searches the contents and sender/subject headers of the
mailbox for known service domains and registration-related phrases. It provides
possible evidence only; it cannot confirm account ownership or discover every
account linked to the email address. No external service is contacted to test
whether an account exists.
