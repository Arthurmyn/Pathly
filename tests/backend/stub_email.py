"""A stub for the e-mail service interface: records messages, sends nothing."""

from app.services.email import Email, EmailError


class StubEmailSender:
    def __init__(self, fail: bool = False) -> None:
        self.sent = []
        self.fail = fail

    def send(self, message: Email) -> None:
        if self.fail:
            raise EmailError("stub failure")
        self.sent.append(message)
