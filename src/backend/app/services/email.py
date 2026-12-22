"""E-mail service interface (DIP-43).

Code that sends mail depends on `EmailSender`, never on a mail library. Tests pass a stub that
records messages. Two real senders: `ConsoleEmailSender` (default; writes a line to the log, for
development) and `SmtpEmailSender` (SMTP with STARTTLS).
"""

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Mapping, Optional, Protocol

log = logging.getLogger("pathly.email")


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str


class EmailError(RuntimeError):
    """The message could not be sent. The caller may try again later."""


class EmailSender(Protocol):
    def send(self, message: Email) -> None:
        """Send or raise EmailError. Returning means the mail service accepted the message."""


class ConsoleEmailSender:
    """Sends nothing; logs that a message would have gone out (never the address or the text)."""

    def send(self, message: Email) -> None:
        log.info("E-mail not sent (console sender): %r", message.subject)


class SmtpEmailSender:
    def __init__(
        self,
        host: str,
        port: int = 587,
        username: Optional[str] = None,
        password: Optional[str] = None,
        sender: str = "noreply@localhost",
        timeout: float = 20.0,
    ) -> None:
        self._host, self._port, self._timeout = host, port, timeout
        self._username, self._password, self._from = username, password, sender

    def send(self, message: Email) -> None:
        mail = EmailMessage()
        mail["From"], mail["To"], mail["Subject"] = self._from, message.to, message.subject
        mail.set_content(message.body)
        try:
            with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as smtp:
                smtp.starttls()
                if self._username:
                    smtp.login(self._username, self._password or "")
                smtp.send_message(mail)
        except (OSError, smtplib.SMTPException) as error:
            raise EmailError("SMTP error: %s" % type(error).__name__) from None


def sender_from_env(environ: Mapping[str, str]) -> EmailSender:
    """EMAIL_BACKEND=console (default) or smtp; SMTP_HOST, SMTP_PORT, SMTP_USERNAME,
    SMTP_PASSWORD and EMAIL_FROM configure the smtp one."""
    backend = environ.get("EMAIL_BACKEND", "console").strip().lower()
    if backend == "console":
        return ConsoleEmailSender()
    if backend == "smtp":
        host = environ.get("SMTP_HOST")
        if not host:
            raise ValueError("EMAIL_BACKEND=smtp needs SMTP_HOST")
        return SmtpEmailSender(
            host,
            int(environ.get("SMTP_PORT", "587")),
            environ.get("SMTP_USERNAME") or None,
            environ.get("SMTP_PASSWORD") or None,
            environ.get("EMAIL_FROM", "noreply@localhost"),
        )
    raise ValueError("EMAIL_BACKEND must be console or smtp, not %r" % backend)
