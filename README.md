# SMTP Tester

A lightweight desktop GUI for testing SMTP server connections, TLS negotiation, authentication, and email delivery — built with Python's standard library (`tkinter` + `smtplib`) with zero third-party runtime dependencies.

## Features

- **SMTP Server configuration** — Host, port, timeout, and encryption mode (`STARTTLS`, `SSL/TLS`, or `None`).
- **Smart port defaults** — Automatically switches between `587` (`STARTTLS`), `465` (`SSL/TLS`), and `25` (`None`) without overwriting custom ports.
- **TLS verification toggle** — Keep certificate verification enabled for production servers, or disable it temporarily for local/self-signed relays.
- **Optional authentication** — Leave username blank for unauthenticated relays; password field includes a **Show** toggle.
- **Test Email composer** — Supports custom `From` (defaults to username), multiple `To` recipients (comma- or semicolon-separated), `Subject`, and plain-text or HTML body.
- **Connection test only** — Verify handshake, TLS upgrade, authentication, and `NOOP` without sending an email.
- **Live SMTP Logs panel** — Color-coded, timestamped protocol trace running on a background thread so the UI never freezes, with **Copy Log**, **Save Log**, and **Clear Log** buttons.
- **Credential redaction** — `AUTH PLAIN`, `AUTH LOGIN`, `AUTH XOAUTH2`, and `AUTH OAUTHBEARER` secrets are automatically masked in the logs.

## Requirements

- **Python 3.10+** (includes `tkinter`, `smtplib`, `ssl`, and `email` in the standard library).
- No `pip install` step is required to run `smtp_tester.py`.

## Quick Start

```bash
git clone https://github.com/friedavocadoes/smtp-test.git
cd smtp-test
python smtp_tester.py
```

## Usage

1. Enter your **Server / Host** and **Port**.
2. Choose **Security** (`STARTTLS`, `SSL/TLS`, or `None`) and adjust **Timeout (s)** if needed.
3. Enter your **Username** and **Password** (leave blank for unauthenticated relays).
4. Click **Test Connection** to validate connectivity and authentication without sending mail.
5. Fill in **From** (optional, defaults to Username), **To**, **Subject**, and **Body** (check **Send as HTML** if sending HTML markup).
6. Click **Send Test Email** and inspect the live **SMTP Logs** panel at the bottom of the window.
7. Use **Copy Log** or **Save Log** to share or archive the redacted protocol trace.

## Common SMTP Settings

| Provider | Host | Port | Security | Notes |
| --- | --- | --- | --- | --- |
| Gmail | `smtp.gmail.com` | `587` / `465` | `STARTTLS` / `SSL/TLS` | Requires an App Password if 2FA is enabled |
| Outlook / Microsoft 365 | `smtp.office365.com` | `587` | `STARTTLS` | SMTP AUTH may need to be enabled on the mailbox |
| Yahoo Mail | `smtp.mail.yahoo.com` | `465` / `587` | `SSL/TLS` / `STARTTLS` | Requires an App Password |
| Local dev (Mailpit / MailHog) | `127.0.0.1` | `1025` | `None` | Leave username and password blank |

## Security Notes

- Credentials are held in memory only and are never saved to disk.
- Base64-encoded authentication tokens and `334` challenge responses are redacted in the **SMTP Logs** pane.
- Leave **Verify TLS cert** checked when connecting to public or production SMTP servers.

## Troubleshooting

- **Authentication failed (`535`)**: Double-check username/password; Gmail, Outlook, and Yahoo typically require an App Password instead of your account password.
- **Connection timed out**: Confirm the host, port, firewall rules, and whether your ISP or network blocks outbound port `25` or `587`.
- **SSL/TLS mismatch**: Use `STARTTLS` on port `587` (plain connect upgraded to TLS) and `SSL/TLS` on port `465` (implicit TLS). Mixing them usually causes handshake errors or timeouts.
- **Certificate verification error**: Confirm the server hostname matches its TLS certificate, or uncheck **Verify TLS cert** only when testing trusted local/internal servers.

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening an issue or pull request.

## License

This project is licensed under the [MIT License](LICENSE).
