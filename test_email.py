"""
Simple SMTP email test via Gmail.

Note: Google may block basic username/password SMTP sign-in. If you get
SMTPAuthenticationError, either:
- Use an App Password (recommended; requires 2-Step Verification), or
- Temporarily allow access via https://accounts.google.com/DisplayUnlockCaptcha,
  or ensure the account policy allows SMTP password auth.

This script is for quick local testing only.
"""

import ssl
import smtplib
from email.message import EmailMessage

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587  # STARTTLS

# Provided test credentials
SENDER = "aquamedlabs2024@gmail.com"
PASSWORD = "Admin@3541"

# Change if needed
TO_ADDR = "themahdi67@gmail.com"


def send_test_email():
    msg = EmailMessage()
    msg["Subject"] = "SMTP Test Email"
    msg["From"] = SENDER
    msg["To"] = TO_ADDR
    msg.set_content(
        "Hello! This is a test email sent via Gmail SMTP from LabInventorySys."
    )

    context = ssl.create_default_context()
    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
        server.login(SENDER, PASSWORD)
        server.send_message(msg)


if __name__ == "__main__":
    try:
        send_test_email()
        print("Email sent successfully.")
    except Exception as e:
        print("Failed to send email:", e)
