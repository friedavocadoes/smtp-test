"""Simple GUI SMTP Tester built with Python stdlib (tkinter + smtplib)."""

from __future__ import annotations

import base64
from dataclasses import dataclass
import datetime as dt
from email.message import EmailMessage
from pathlib import Path
import queue
import re
import smtplib
import ssl
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Callable

DEFAULT_PORTS = {
    "SSL/TLS": "465",
    "STARTTLS": "587",
    "None": "25",
}

_AUTH_INLINE_RE = re.compile(
    r"^(send:\s*['\"]?AUTH\s+(?:PLAIN|XOAUTH2|OAUTHBEARER)\s+)(\S+?)((?:\\r\\n|\r\n)?['\"]?)$",
    re.IGNORECASE,
)


@dataclass
class SMTPConfig:
    host: str
    port: int
    security: str  # "STARTTLS", "SSL/TLS", or "None"
    username: str
    password: str
    timeout: float = 15.0
    verify_tls: bool = True


@dataclass
class EmailPayload:
    from_addr: str
    to_addrs: list[str]
    subject: str
    body: str
    is_html: bool = False


def _build_ssl_context(verify_tls: bool) -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if not verify_tls:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _sanitize_debug_line(text: str, mask_next_send: bool, b64_password: str) -> tuple[str, bool]:
    """Redact SMTP AUTH credentials from smtplib debug lines."""
    if mask_next_send and text.startswith("send:"):
        return "send: '<redacted>\\r\\n'", False

    m = _AUTH_INLINE_RE.match(text)
    if m:
        text = f"{m.group(1)}<redacted>{m.group(3)}"

    if b64_password and len(b64_password) >= 6 and b64_password in text:
        text = text.replace(b64_password, "<redacted>")

    next_mask = mask_next_send
    if text.startswith("reply:") and ("334 " in text or "b'334 " in text or 'b"334 ' in text):
        next_mask = True

    return text, next_mask


class _LoggingSMTPMixin:
    """Thread-safe smtplib debug output redirect with credential masking."""

    def _init_logger(self, log_fn: Callable[[str], None], password: str) -> None:
        self._log_fn = log_fn
        self._mask_next_send = False
        self._b64_password = (
            base64.b64encode(password.encode("utf-8")).decode("ascii") if password else ""
        )

    def _print_debug(self, *args: object) -> None:
        raw = " ".join(str(a) for a in args)
        sanitized, self._mask_next_send = _sanitize_debug_line(
            raw, self._mask_next_send, self._b64_password
        )
        self._log_fn(sanitized)


class LoggingSMTP(_LoggingSMTPMixin, smtplib.SMTP):
    def __init__(self, log_fn: Callable[[str], None], password: str, *args, **kwargs):
        self._init_logger(log_fn, password)
        super().__init__(*args, **kwargs)


class LoggingSMTP_SSL(_LoggingSMTPMixin, smtplib.SMTP_SSL):
    def __init__(self, log_fn: Callable[[str], None], password: str, *args, **kwargs):
        self._init_logger(log_fn, password)
        super().__init__(*args, **kwargs)


def _connect_and_auth(cfg: SMTPConfig, log_fn: Callable[[str], None]) -> smtplib.SMTP:
    log_fn(f"Connecting to {cfg.host}:{cfg.port} ({cfg.security}, timeout={cfg.timeout}s)...")
    ssl_ctx = _build_ssl_context(cfg.verify_tls)

    if cfg.security == "SSL/TLS":
        server: smtplib.SMTP = LoggingSMTP_SSL(
            log_fn,
            cfg.password,
            host=cfg.host,
            port=cfg.port,
            timeout=cfg.timeout,
            context=ssl_ctx,
        )
    else:
        server = LoggingSMTP(
            log_fn,
            cfg.password,
            host=cfg.host,
            port=cfg.port,
            timeout=cfg.timeout,
        )

    server.set_debuglevel(1)

    try:
        server.ehlo()
        if cfg.security == "STARTTLS":
            log_fn("Upgrading connection with STARTTLS...")
            server.starttls(context=ssl_ctx)
            server.ehlo()

        if cfg.username:
            log_fn(f"Authenticating as {cfg.username}...")
            server.login(cfg.username, cfg.password)
        else:
            log_fn("Skipping authentication (no username provided).")
        return server
    except Exception:
        try:
            server.quit()
        except Exception:
            try:
                server.close()
            except Exception:
                pass
        raise


def run_test_connection(cfg: SMTPConfig, log_fn: Callable[[str], None]) -> None:
    server = _connect_and_auth(cfg, log_fn)
    try:
        status, msg = server.noop()
        log_fn(f"NOOP response: {status} {msg.decode('utf-8', errors='replace')}")
        log_fn("Connection test succeeded.")
    finally:
        try:
            server.quit()
        except Exception:
            server.close()


def run_send_email(cfg: SMTPConfig, email: EmailPayload, log_fn: Callable[[str], None]) -> None:
    msg = EmailMessage()
    msg["From"] = email.from_addr
    msg["To"] = ", ".join(email.to_addrs)
    msg["Subject"] = email.subject
    if email.is_html:
        msg.set_content("This email contains HTML content. Please view it in an HTML-capable client.")
        msg.add_alternative(email.body, subtype="html")
    else:
        msg.set_content(email.body)

    server = _connect_and_auth(cfg, log_fn)
    try:
        log_fn(f"Sending email from {email.from_addr} to {', '.join(email.to_addrs)}...")
        refused = server.send_message(msg, from_addr=email.from_addr, to_addrs=email.to_addrs)
        if refused:
            log_fn(f"Warning: some recipients were refused: {refused}")
        else:
            log_fn("Email sent successfully.")
    finally:
        try:
            server.quit()
        except Exception:
            server.close()


def parse_recipients(raw: str) -> list[str]:
    return [addr.strip() for addr in raw.replace(";", ",").split(",") if addr.strip()]


def _resource_path(relative_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative_path


class SMTPTesterApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("SMTP Tester")
        icon_path = _resource_path("assets/icon.ico")
        if icon_path.exists():
            try:
                self.root.iconbitmap(default=str(icon_path))
            except Exception:
                pass
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        width = min(780, max(640, screen_w - 80))
        height = min(740, max(580, screen_h - 80))
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(640, 560)

        self._events: queue.Queue[tuple[str, str]] = queue.Queue()
        self._busy = False
        self._last_auto_port = DEFAULT_PORTS["SSL/TLS"]

        self._build_styles()
        self._build_vars()
        self._build_ui()
        self._append_log("Ready. Enter your SMTP server details and click 'Test Connection' or 'Send Test Email'.")
        self._poll_events()

    def _build_styles(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        bg = "#F5F7FA"
        card = "#FFFFFF"
        border = "#D9E0EA"
        accent = "#2563EB"
        accent_hover = "#1D4ED8"
        text = "#1E293B"
        muted = "#64748B"

        self.root.configure(bg=bg)

        style.configure("TFrame", background=bg)
        style.configure("Card.TLabelframe", background=card, bordercolor=border, relief="solid", borderwidth=1)
        style.configure("Card.TLabelframe.Label", background=bg, foreground=text, font=("Segoe UI", 10, "bold"))
        style.configure("CardInner.TFrame", background=card)
        style.configure("TLabel", background=bg, foreground=text, font=("Segoe UI", 9))
        style.configure("Card.TLabel", background=card, foreground=text, font=("Segoe UI", 9))
        style.configure("Muted.TLabel", background=card, foreground=muted, font=("Segoe UI", 8))
        style.configure("Title.TLabel", background=bg, foreground=text, font=("Segoe UI", 14, "bold"))
        style.configure("Sub.TLabel", background=bg, foreground=muted, font=("Segoe UI", 9))
        style.configure("Card.TCheckbutton", background=card, foreground=text, font=("Segoe UI", 9))
        style.configure("TEntry", padding=(6, 4))
        style.configure("TCombobox", padding=(5, 3))
        style.configure("TButton", padding=(12, 6), font=("Segoe UI", 9))
        style.configure(
            "Accent.TButton",
            background=accent,
            foreground="#FFFFFF",
            borderwidth=0,
            padding=(16, 7),
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "Accent.TButton",
            background=[("active", accent_hover), ("disabled", "#93C5FD")],
            foreground=[("disabled", "#F8FAFC")],
        )

    def _build_vars(self) -> None:
        self.host_var = tk.StringVar()
        self.port_var = tk.StringVar(value=DEFAULT_PORTS["SSL/TLS"])
        self.security_var = tk.StringVar(value="SSL/TLS")
        self.timeout_var = tk.StringVar(value="15")
        self.verify_tls_var = tk.BooleanVar(value=True)
        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self.show_password_var = tk.BooleanVar(value=False)

        self.from_var = tk.StringVar()
        self.to_var = tk.StringVar()
        self.subject_var = tk.StringVar(value="SMTP Test Email")
        self.is_html_var = tk.BooleanVar(value=False)

        self.status_var = tk.StringVar(value="Ready")

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=12)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(4, weight=1, minsize=160)

        # Header
        header = ttk.Frame(container)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="SMTP Tester", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="Verify SMTP credentials, TLS negotiation, and test email delivery.",
            style="Sub.TLabel",
        ).grid(row=1, column=0, sticky="w")

        self.status_label = tk.Label(
            header,
            textvariable=self.status_var,
            bg="#E2E8F0",
            fg="#334155",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        )
        self.status_label.grid(row=0, column=1, rowspan=2, sticky="e")

        # SMTP Settings card
        smtp_card = ttk.LabelFrame(container, text=" SMTP Server ", style="Card.TLabelframe", padding=10)
        smtp_card.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        smtp_card.columnconfigure(1, weight=3)
        smtp_card.columnconfigure(3, weight=1)

        ttk.Label(smtp_card, text="Server / Host:", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Entry(smtp_card, textvariable=self.host_var).grid(row=0, column=1, sticky="ew", pady=3, padx=(0, 12))

        ttk.Label(smtp_card, text="Port:", style="Card.TLabel").grid(row=0, column=2, sticky="w", pady=3, padx=(0, 8))
        ttk.Entry(smtp_card, textvariable=self.port_var, width=10).grid(row=0, column=3, sticky="ew", pady=3)

        ttk.Label(smtp_card, text="Security:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=3, padx=(0, 8))
        sec_frame = ttk.Frame(smtp_card, style="CardInner.TFrame")
        sec_frame.grid(row=1, column=1, sticky="w", pady=3, padx=(0, 12))
        sec_combo = ttk.Combobox(
            sec_frame,
            textvariable=self.security_var,
            values=list(DEFAULT_PORTS.keys()),
            state="readonly",
            width=12,
        )
        sec_combo.pack(side="left")
        sec_combo.bind("<<ComboboxSelected>>", self._on_security_change)

        ttk.Checkbutton(
            sec_frame,
            text="Verify TLS cert",
            variable=self.verify_tls_var,
            style="Card.TCheckbutton",
        ).pack(side="left", padx=(12, 0))

        ttk.Label(smtp_card, text="Timeout (s):", style="Card.TLabel").grid(row=1, column=2, sticky="w", pady=3, padx=(0, 8))
        ttk.Entry(smtp_card, textvariable=self.timeout_var, width=10).grid(row=1, column=3, sticky="ew", pady=3)

        ttk.Label(smtp_card, text="Username:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Entry(smtp_card, textvariable=self.username_var).grid(row=2, column=1, columnspan=3, sticky="ew", pady=3)

        ttk.Label(smtp_card, text="Password:", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=3, padx=(0, 8))
        pw_frame = ttk.Frame(smtp_card, style="CardInner.TFrame")
        pw_frame.grid(row=3, column=1, columnspan=3, sticky="ew", pady=3)
        pw_frame.columnconfigure(0, weight=1)
        self.password_entry = ttk.Entry(pw_frame, textvariable=self.password_var, show="•")
        self.password_entry.grid(row=0, column=0, sticky="ew")
        ttk.Checkbutton(
            pw_frame,
            text="Show",
            variable=self.show_password_var,
            command=self._toggle_password,
            style="Card.TCheckbutton",
        ).grid(row=0, column=1, padx=(8, 0))

        ttk.Label(
            smtp_card,
            text="Leave username blank for unauthenticated relays. For Gmail/Outlook, use an app password.",
            style="Muted.TLabel",
        ).grid(row=4, column=1, columnspan=3, sticky="w", pady=(1, 0))

        # Email card
        mail_card = ttk.LabelFrame(container, text=" Test Email ", style="Card.TLabelframe", padding=10)
        mail_card.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        mail_card.columnconfigure(1, weight=1)

        ttk.Label(mail_card, text="From:", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=3, padx=(0, 8))
        from_row = ttk.Frame(mail_card, style="CardInner.TFrame")
        from_row.grid(row=0, column=1, sticky="ew", pady=3)
        from_row.columnconfigure(0, weight=1)
        ttk.Entry(from_row, textvariable=self.from_var).grid(row=0, column=0, sticky="ew")
        ttk.Label(from_row, text="(defaults to Username)", style="Muted.TLabel").grid(row=0, column=1, padx=(8, 0))

        ttk.Label(mail_card, text="To:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=3, padx=(0, 8))
        to_row = ttk.Frame(mail_card, style="CardInner.TFrame")
        to_row.grid(row=1, column=1, sticky="ew", pady=3)
        to_row.columnconfigure(0, weight=1)
        ttk.Entry(to_row, textvariable=self.to_var).grid(row=0, column=0, sticky="ew")
        ttk.Label(to_row, text="(comma-separated)", style="Muted.TLabel").grid(row=0, column=1, padx=(8, 0))

        ttk.Label(mail_card, text="Subject:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=3, padx=(0, 8))
        subj_row = ttk.Frame(mail_card, style="CardInner.TFrame")
        subj_row.grid(row=2, column=1, sticky="ew", pady=3)
        subj_row.columnconfigure(0, weight=1)
        ttk.Entry(subj_row, textvariable=self.subject_var).grid(row=0, column=0, sticky="ew")
        ttk.Checkbutton(
            subj_row,
            text="Send as HTML",
            variable=self.is_html_var,
            style="Card.TCheckbutton",
        ).grid(row=0, column=1, padx=(10, 0))

        ttk.Label(mail_card, text="Body:", style="Card.TLabel").grid(row=3, column=0, sticky="nw", pady=4, padx=(0, 8))
        self.body_text = scrolledtext.ScrolledText(
            mail_card,
            height=4,
            wrap="word",
            font=("Segoe UI", 9),
            relief="solid",
            borderwidth=1,
            highlightthickness=0,
        )
        self.body_text.grid(row=3, column=1, sticky="ew", pady=3)
        self.body_text.insert(
            "1.0",
            "Hello,\n\nThis is a test email sent from the Python SMTP Tester.\n",
        )

        # Action bar
        actions = ttk.Frame(container)
        actions.grid(row=3, column=0, sticky="ew", pady=(0, 8))

        self.send_btn = ttk.Button(
            actions,
            text="Send Test Email",
            style="Accent.TButton",
            command=self._on_send_email,
        )
        self.send_btn.pack(side="left")

        self.test_btn = ttk.Button(
            actions,
            text="Test Connection",
            command=self._on_test_connection,
        )
        self.test_btn.pack(side="left", padx=(8, 0))

        self.clear_btn = ttk.Button(actions, text="Clear Log", command=self._clear_log)
        self.clear_btn.pack(side="right")

        self.copy_btn = ttk.Button(actions, text="Copy Log", command=self._copy_log)
        self.copy_btn.pack(side="right", padx=(0, 8))

        self.save_btn = ttk.Button(actions, text="Save Log", command=self._save_log)
        self.save_btn.pack(side="right", padx=(0, 8))

        # Logs panel
        log_card = ttk.LabelFrame(container, text=" SMTP Logs ", style="Card.TLabelframe", padding=8)
        log_card.grid(row=4, column=0, sticky="nsew")
        log_card.columnconfigure(0, weight=1)
        log_card.rowconfigure(1, weight=1)

        log_header = ttk.Frame(log_card, style="CardInner.TFrame")
        log_header.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        ttk.Label(
            log_header,
            text="Live SMTP protocol trace (AUTH credentials are automatically redacted).",
            style="Muted.TLabel",
        ).pack(side="left")

        self.log_text = scrolledtext.ScrolledText(
            log_card,
            height=9,
            wrap="word",
            state="disabled",
            bg="#0F172A",
            fg="#E2E8F0",
            insertbackground="#E2E8F0",
            font=("Consolas", 9),
            relief="flat",
        )
        self.log_text.grid(row=1, column=0, sticky="nsew")

        # Color tags for readable logs
        self.log_text.tag_configure("stamp", foreground="#64748B")
        self.log_text.tag_configure("header", foreground="#93C5FD", font=("Consolas", 9, "bold"))
        self.log_text.tag_configure("send", foreground="#38BDF8")
        self.log_text.tag_configure("reply", foreground="#CBD5E1")
        self.log_text.tag_configure("ok", foreground="#4ADE80")
        self.log_text.tag_configure("warn", foreground="#FBBF24")
        self.log_text.tag_configure("error", foreground="#F87171", font=("Consolas", 9, "bold"))
        self.log_text.tag_configure("info", foreground="#E2E8F0")

    def _on_security_change(self, _event: object = None) -> None:
        sec = self.security_var.get()
        suggested = DEFAULT_PORTS.get(sec)
        current = self.port_var.get().strip()
        if suggested and (not current or current == self._last_auto_port):
            self.port_var.set(suggested)
        if suggested:
            self._last_auto_port = suggested

    def _toggle_password(self) -> None:
        self.password_entry.configure(show="" if self.show_password_var.get() else "•")

    def _set_status(self, text: str, kind: str = "neutral") -> None:
        palette = {
            "neutral": ("#E2E8F0", "#334155"),
            "working": ("#DBEAFE", "#1E40AF"),
            "ok": ("#DCFCE7", "#166534"),
            "err": ("#FEE2E2", "#991B1B"),
        }
        bg, fg = palette.get(kind, palette["neutral"])
        self.status_var.set(text)
        self.status_label.configure(bg=bg, fg=fg)

    def _classify_log_tag(self, line: str) -> str:
        if line.startswith("--- "):
            return "header"
        if line.startswith("ERROR:"):
            return "error"
        if line.startswith("Warning:"):
            return "warn"
        if "succeeded" in line or "sent successfully" in line:
            return "ok"
        if line.startswith("send:"):
            return "send"
        if line.startswith("reply:"):
            return "reply"
        return "info"

    def _append_log(self, line: str) -> None:
        stamp = dt.datetime.now().strftime("%H:%M:%S")
        tag = self._classify_log_tag(line)
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"[{stamp}] ", "stamp")
        self.log_text.insert("end", f"{line}\n", tag)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clear_log(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        self._set_status("Log cleared", "neutral")

    def _copy_log(self) -> None:
        content = self.log_text.get("1.0", "end").strip()
        if not content:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        self._set_status("Log copied", "neutral")

    def _save_log(self) -> None:
        content = self.log_text.get("1.0", "end").strip()
        if not content:
            messagebox.showinfo("Empty Log", "There are no logs to save yet.")
            return
        default_name = f"smtp-log-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}.txt"
        path = filedialog.asksaveasfilename(
            title="Save SMTP Log",
            defaultextension=".txt",
            initialfile=default_name,
            filetypes=[("Text files", "*.txt"), ("Log files", "*.log"), ("All files", "*.*")],
        )
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content + "\n")
        self._set_status("Log saved", "ok")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.send_btn.configure(state=state)
        self.test_btn.configure(state=state)

    def _read_smtp_config(self) -> SMTPConfig | None:
        host = self.host_var.get().strip()
        if not host:
            messagebox.showerror("Missing Server", "Please enter an SMTP server / host.")
            return None

        port_raw = self.port_var.get().strip()
        try:
            port = int(port_raw)
            if not (1 <= port <= 65535):
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Port", "Port must be an integer between 1 and 65535.")
            return None

        timeout_raw = self.timeout_var.get().strip() or "15"
        try:
            timeout = float(timeout_raw)
            if timeout <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Timeout", "Timeout must be a positive number of seconds.")
            return None

        return SMTPConfig(
            host=host,
            port=port,
            security=self.security_var.get(),
            username=self.username_var.get().strip(),
            password=self.password_var.get(),
            timeout=timeout,
            verify_tls=self.verify_tls_var.get(),
        )

    def _read_email_payload(self, cfg: SMTPConfig) -> EmailPayload | None:
        from_addr = self.from_var.get().strip() or cfg.username
        if not from_addr:
            messagebox.showerror(
                "Missing From Address",
                "Please enter a From address (or provide an SMTP Username).",
            )
            return None

        recipients = parse_recipients(self.to_var.get())
        if not recipients:
            messagebox.showerror("Missing Recipient", "Please enter at least one To email address.")
            return None

        subject = self.subject_var.get().strip()
        body = self.body_text.get("1.0", "end-1c")
        return EmailPayload(
            from_addr=from_addr,
            to_addrs=recipients,
            subject=subject,
            body=body,
            is_html=self.is_html_var.get(),
        )

    def _start_worker(self, label: str, task: Callable[[Callable[[str], None]], None]) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self._set_status(f"{label}...", "working")
        self._append_log(f"--- {label} ---")

        def log_fn(msg: str) -> None:
            self._events.put(("log", msg))

        def runner() -> None:
            try:
                task(log_fn)
                self._events.put(("done", f"{label} succeeded"))
            except Exception as exc:
                self._events.put(("log", f"ERROR: {type(exc).__name__}: {exc}"))
                self._events.put(("error", f"{label} failed"))

        threading.Thread(target=runner, daemon=True).start()

    def _on_test_connection(self) -> None:
        cfg = self._read_smtp_config()
        if not cfg:
            return
        self._start_worker("Test connection", lambda log_fn: run_test_connection(cfg, log_fn))

    def _on_send_email(self) -> None:
        cfg = self._read_smtp_config()
        if not cfg:
            return
        payload = self._read_email_payload(cfg)
        if not payload:
            return
        self._start_worker("Send test email", lambda log_fn: run_send_email(cfg, payload, log_fn))

    def _poll_events(self) -> None:
        try:
            while True:
                kind, data = self._events.get_nowait()
                if kind == "log":
                    self._append_log(data)
                elif kind == "done":
                    self._set_busy(False)
                    self._set_status(data, "ok")
                elif kind == "error":
                    self._set_busy(False)
                    self._set_status(data, "err")
        except queue.Empty:
            pass
        self.root.after(50, self._poll_events)


def _enable_dpi_awareness() -> None:
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def main() -> None:
    _enable_dpi_awareness()
    root = tk.Tk()
    SMTPTesterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
