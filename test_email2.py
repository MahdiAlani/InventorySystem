import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

# Load .env if present
load_dotenv(override=True)

def get_credentials():
    email = os.getenv("GMAIL_ADDRESS")
    app_password = os.getenv("GMAIL_APP_PASSWORD")
    if not email or not app_password:
        raise ValueError(
            "Missing credentials: set GMAIL_ADDRESS and GMAIL_APP_PASSWORD env vars"
        )
    return email, app_password


def send_email(to_addr: str, subject: str, body: str):
    email_address, app_password = get_credentials()

    print(f"Sending email to {to_addr} from {email_address}")
    print(f"Password length: {app_password}")

    msg = EmailMessage()
    msg["From"] = email_address
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.set_content(body)

    # Gmail SMTP over SSL with App Password
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(email_address, app_password)
        smtp.send_message(msg)
        print("Email sent")


if __name__ == "__main__":
    default_to = os.getenv("TEST_TO", "themahdi67@gmail.com")
    try:
        send_email(default_to, "Test Email", "Hello from Python via Gmail App Password!")
    except Exception as e:
        print("Failed to send email:", e)
