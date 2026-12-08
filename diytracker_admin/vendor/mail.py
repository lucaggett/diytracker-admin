"""Vendored from diytracker/services/mail.py + config.email_settings().

send_mail() only. The app's copy already read credentials from os.environ
rather than Flask config precisely because invites are sent from the admin
tool outside a request — so this slice needs no app context and no Config.
build_logger() stays in the app: it is used by the contact form and promoter
notifications, neither of which the admin tool sends.
"""

import os
import smtplib
import ssl
from email.message import EmailMessage

FROM_ADDRESS = "info@diytracker.ch"


class MailNotConfiguredError(RuntimeError):
    """EMAIL_SERVER / EMAIL_USERNAME / EMAIL_PASSWORD are not all set."""


def email_settings():
    """(host, username, password) for outgoing mail, any of them "" if unset."""
    return (
        os.environ.get("EMAIL_SERVER", ""),
        os.environ.get("EMAIL_USERNAME", ""),
        os.environ.get("EMAIL_PASSWORD", ""),
    )


def send_mail(to_address, subject, body, reply_to=None):
    """Send one plain-text mail over implicit TLS. Raises on failure."""
    host, username, password = email_settings()
    if not (host and username and password):
        raise MailNotConfiguredError(
            "EMAIL_SERVER, EMAIL_USERNAME and EMAIL_PASSWORD must all be set "
            "to send mail (see .env.example)."
        )
    message = EmailMessage()
    message.set_content(body)
    message["Subject"] = subject
    message["From"] = FROM_ADDRESS
    message["To"] = to_address
    if reply_to:
        message["Reply-To"] = reply_to

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(host, 465, context=context) as server:
        server.login(username, password)
        server.send_message(message)
