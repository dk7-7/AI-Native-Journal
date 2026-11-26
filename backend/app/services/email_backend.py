import asyncio
import logging
import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage
from typing import Optional

from app.core.config import get_settings

logger = logging.getLogger("aicms.email")


class EmailBackend(ABC):
    """Pluggable email delivery backend for immediate alerts and digests."""

    @abstractmethod
    async def send(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        unsubscribe_url: Optional[str] = None,
    ) -> bool:
        """Send an email and return True if delivered or logged."""


class NoopEmailBackend(EmailBackend):
    async def send(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        unsubscribe_url: Optional[str] = None,
    ) -> bool:
        return False


class ConsoleEmailBackend(EmailBackend):
    async def send(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        unsubscribe_url: Optional[str] = None,
    ) -> bool:
        footer = f"\n\nUnsubscribe: {unsubscribe_url}" if unsubscribe_url else ""
        logger.info(
            "[DEV EMAIL] To=%s | Subject=%s | Body=%s%s",
            to_email,
            subject,
            body_text,
            footer,
        )
        return True


class SmtpEmailBackend(EmailBackend):
    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        from_email: str,
    ) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.from_email = from_email

    def _send_sync(self, msg: EmailMessage) -> None:
        with smtplib.SMTP(self.host, self.port, timeout=10) as server:
            server.starttls()
            if self.username and self.password:
                server.login(self.username, self.password)
            server.send_message(msg)

    async def send(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        unsubscribe_url: Optional[str] = None,
    ) -> bool:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.from_email
        msg["To"] = to_email
        if unsubscribe_url:
            msg["List-Unsubscribe"] = f"<{unsubscribe_url}>"
            body_text = f"{body_text}\n\nManage preferences or unsubscribe: {unsubscribe_url}"
        msg.set_content(body_text)
        try:
            await asyncio.to_thread(self._send_sync, msg)
            return True
        except Exception as exc:
            logger.warning("SMTP delivery failed for %s: %s", to_email, exc)
            return False


def get_email_backend() -> EmailBackend:
    settings = get_settings()
    mode = (settings.EMAIL_BACKEND or "none").strip().lower()
    if mode == "console":
        return ConsoleEmailBackend()
    if mode == "smtp" and settings.SMTP_HOST:
        return SmtpEmailBackend(
            host=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            from_email=settings.EMAIL_FROM,
        )
    return NoopEmailBackend()
