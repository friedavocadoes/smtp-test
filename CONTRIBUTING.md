# Contributing to SMTP Tester

Thanks for taking the time to contribute! Bug reports, documentation improvements, and focused pull requests are all welcome.

## Project Goals

- Keep the app simple, lightweight, and easy to run out of the box.
- Prefer the Python standard library over third-party runtime dependencies whenever possible.
- Never leak credentials into logs, console output, or files on disk.

## Local Setup

1. Fork the repository and clone your fork:
   ```bash
   git clone https://github.com/<your-username>/smtp-test.git
   cd smtp-test
   ```
2. Verify Python 3.10+ and `tkinter` are available:
   ```bash
   python --version
   python -c "import tkinter; print('tkinter ok')"
   ```
3. Run the application:
   ```bash
   python smtp_tester.py
   ```

## Making Changes

1. Create a new branch from `main`:
   ```bash
   git checkout -b fix/short-description
   ```
2. Keep changes focused and minimal:
   - Keep blocking network I/O on background threads and push UI updates through the event queue (`self._events`).
   - Preserve credential redaction in `_sanitize_debug_line` for any new authentication mechanisms.
   - Follow PEP 8 formatting with clear type hints and docstrings where helpful.
3. Verify your changes before opening a PR:
   - Syntax check:
     ```bash
     python -m py_compile smtp_tester.py
     ```
   - Test both **Test Connection** and **Send Test Email** against a local test server (for example, Mailpit, MailHog, or a mock Python SMTP socket server) and verify no secrets appear in the **SMTP Logs** pane.
   - Confirm the GUI opens cleanly and the **SMTP Logs** section stays visible at smaller window sizes.

## Reporting Bugs

When opening an issue, please include:

- Your OS and Python version (`python --version`).
- Steps to reproduce the issue.
- Relevant output from **SMTP Logs** (double-check that no sensitive hostnames, emails, or credentials are included).
- Any expected vs. actual behavior.

## Pull Request Checklist

- [ ] Code compiles cleanly with `python -m py_compile smtp_tester.py`.
- [ ] No unnecessary third-party dependencies were added.
- [ ] Credentials remain redacted in the SMTP debug log.
- [ ] UI remains responsive during connection/send operations.
- [ ] `README.md` is updated if user-facing behavior changed.

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
