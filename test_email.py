# test_mail.py
import os
import msal
import requests
from dotenv import load_dotenv

# load .env if you’re not already doing it in your app startup
load_dotenv()

TENANT_ID = os.getenv("AZURE_TENANT_ID")
CLIENT_ID = os.getenv("AZURE_CLIENT_ID")
CLIENT_SECRET = os.getenv("AZURE_CLIENT_SECRET")
SENDER = os.getenv("SMTP_EMAIL")

print(TENANT_ID, CLIENT_ID, CLIENT_SECRET, SENDER)

TO_ADDR = "themahdi67@gmail.com"

def send_test_email():
    app = msal.ConfidentialClientApplication(
        CLIENT_ID,
        authority=f"https://login.microsoftonline.com/{TENANT_ID}",
        client_credential=CLIENT_SECRET,
    )
    token = app.acquire_token_for_client(["https://graph.microsoft.com/.default"])
    if "access_token" not in token:
        raise RuntimeError(f"Auth failed: {token}")

    email_msg = {
        "message": {
            "subject": "Graph API Test Email",
            "body": {
                "contentType": "Text",
                "content": "Hello! This is a test email sent through Microsoft Graph API.",
            },
            "toRecipients": [{"emailAddress": {"address": TO_ADDR}}],
        },
        "saveToSentItems": True,
    }

    r = requests.post(
        f"https://graph.microsoft.com/v1.0/users/{SENDER}/sendMail",
        headers={"Authorization": "Bearer " + token["access_token"]},
        json=email_msg,
    )

    print("Status:", r.status_code)
    print("Response:", r.text)


if __name__ == "__main__":
    send_test_email()
