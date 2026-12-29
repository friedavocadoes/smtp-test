# SMTP Tester

Simple desktop app to test SMTP credentials, check connections, and send test emails.

<p align="left">
  <a href="https://github.com/friedavocadoes/smtp-test/releases/latest/download/SMTP-Tester.exe">
    <img src="https://img.shields.io/badge/Download-SMTP--Tester.exe%20(Windows)-2563EB?style=for-the-badge&logo=windows&logoColor=white" alt="Download SMTP-Tester.exe for Windows" />
  </a>
  <a href="https://github.com/friedavocadoes/smtp-test/releases/latest">
    <img src="https://img.shields.io/github/v/release/friedavocadoes/smtp-test?style=for-the-badge&color=0F172A" alt="Latest Release" />
  </a>
</p>

> **Windows SmartScreen:** The `.exe` isn't signed with a paid code-signing certificate, so Windows may show an *"Unknown publisher"* warning. Click **More info → Run anyway** to open it, or run the Python script directly below.

## Run from Source

No extra packages needed — Python stdlib only (3.10+ with `tkinter`).

```bash
git clone https://github.com/friedavocadoes/smtp-test.git
cd smtp-test
python smtp_tester.py
```

## How to Use

1. Enter **Server / Host**, **Port**, **Username**, and **Password** (defaults to **SSL/TLS** on port `465`).
2. Click **Test Connection** to check login without sending mail.
3. Fill in **To**, **Subject**, and **Body** (`From` defaults to your Username).
4. Click **Send Test Email**.
5. Check **SMTP Logs** at the bottom — passwords/auth tokens are automatically hidden.

## Common Settings

| Provider | Host | Port | Security | Note |
| --- | --- | --- | --- | --- |
| Gmail | `smtp.gmail.com` | `465` | `SSL/TLS` | Use an App Password |
| Outlook / 365 | `smtp.office365.com` | `587` | `STARTTLS` | Enable SMTP AUTH |
| Yahoo | `smtp.mail.yahoo.com` | `465` | `SSL/TLS` | Use an App Password |
| Local (Mailpit/MailHog) | `127.0.0.1` | `1025` | `None` | Leave login blank |

## Quick Fixes

- **`535` Auth failed:** Use an App Password instead of your regular password.
- **SSL/TLS error or timeout:** Use `SSL/TLS` for `465`, `STARTTLS` for `587`.
- **Self-signed cert error:** Uncheck **Verify TLS cert** only for trusted local servers.

## Contributing & License

- See [CONTRIBUTING.md](CONTRIBUTING.md) to contribute.
- Licensed under the [MIT License](LICENSE).
