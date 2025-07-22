#!/usr/bin/env python3
import smtplib
from email.message import EmailMessage

# ── CONFIGURE THESE ───────────────────────────────────────────
USERNAME = "internal@aquamedlabs.com"
PASSWORD = "Admin@3541"
TO_ADDR  = "mahdi.alani73@gmail.com"
SUBJECT  = "Hello from Python via Outlook SMTP"
BODY     = """\
This is a test email.
"""

# ── SEND EMAIL ────────────────────────────────────────────────
def main():
    msg = EmailMessage()
    msg["From"]    = USERNAME
    msg["To"]      = TO_ADDR
    msg["Subject"] = SUBJECT
    msg.set_content(BODY)

    # Connect to Outlook SMTP server
    with smtplib.SMTP("smtp-mail.outlook.com", 587) as smtp:
        smtp.starttls()                   # Secure the connection
        smtp.login(USERNAME, PASSWORD)    # Login with your creds
        smtp.send_message(msg)            # Send the email

    print(f"Email successfully sent to {TO_ADDR}")

if __name__ == "__main__":
    main()
