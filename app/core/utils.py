# pip install msal requests
import os, msal, requests
from app.models.package import Package
from app.models.lot import Lot
from app.models.transaction_line import TransactionLine
from app.models.product import Product


TENANT = os.getenv("AZURE_TENANT_ID")
CLIENT = os.getenv("AZURE_CLIENT_ID")
SECRET = os.getenv("AZURE_CLIENT_SECRET")
SENDER = os.getenv("SMTP_EMAIL")  # the mailbox to send as

def send_email(to_addrs: list[str], subject: str, body: str):
    print(f"send_email to {to_addrs} subj {subject}\n{body}")
    # if not all([TENANT, CLIENT, SECRET, SENDER]):
    #     raise RuntimeError("Missing AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET, or SMTP_EMAIL")

    # app = msal.ConfidentialClientApplication(
    #     CLIENT, authority=f"https://login.microsoftonline.com/{TENANT}",
    #     client_credential=SECRET
    # )
    # token = app.acquire_token_for_client(["https://graph.microsoft.com/.default"])
    # if "access_token" not in token:
    #     raise RuntimeError(f"Auth failed: {token}")

    # msg = {
    #     "message": {
    #         "subject": subject,
    #         "body": {"contentType": "Text", "content": body},
    #         "from": {"emailAddress": {"address": SENDER}},
    #         "toRecipients": [{"emailAddress": {"address": a}} for a in to_addrs],
    #     },
    #     "saveToSentItems": True,
    # }
    # r = requests.post(
    #     f"https://graph.microsoft.com/v1.0/users/{SENDER}/sendMail",
    #     headers={"Authorization": "Bearer " + token["access_token"]},
    #     json=msg, timeout=30
    # )
    # if r.status_code != 202:
    #     raise RuntimeError(f"Graph send failed: {r.status_code} {r.text}")


PRINTER_NAME = r"ZDesigner ZD220-203dpi ZPL"
LABEL_WIDTH_DOTS  = 406   # 51 mm × 8 dots/mm
LABEL_HEIGHT_DOTS = 203   # 25 mm × 8 dots/mm

def _zpl_for(package: Package) -> bytes:
    """
    Build ZPL for a 51 × 25 mm label.
    Barcode payload  : "{lot}-{seq:02}"
    Text lines shown : product name, lot, pkg #.

    ▌Top  : Code-128 barcode
    ▌Mid  : product text  (28-pt)
    ▌Bottom: Lot & package number  (24-pt)
    """
    payload = package.barcode
    lot_text = f"Lot: {package.lot.serial}  Pkg: {package.seq:02}"

    zpl = (
        "^XA\n"
        f"^PW{LABEL_WIDTH_DOTS}\n"
        f"^LL{LABEL_HEIGHT_DOTS}\n"
        "^LH0,0\n"

        f"^FO{70},20\n"
        "^BY2,2,90\n"
        "^BCN,90,Y,N,N\n"
        f"^FD{payload}^FS\n"

        "^FO0,140\n"
        f"^FB{LABEL_WIDTH_DOTS},2,8,C\n"
        "^A0N,28,28\n"
        f"^FD{package.lot.product.name}^FS\n"

        "^FO0,180\n"
        f"^FB{LABEL_WIDTH_DOTS},2,6,C\n"
        "^A0N,24,24\n"
        f"^FD{lot_text}^FS\n"
        "^XZ"
    )
    return zpl.encode()

def print_label(package: Package):
    print(package.barcode)
    payload = _zpl_for(package)

    # # Open the printer in RAW mode
    # hPrinter = win32print.OpenPrinter(PRINTER_NAME)
    # try:
    #     # Start a raw document
    #     job   = win32print.StartDocPrinter(hPrinter, 1, ("Zebra print", "", "RAW"))
    #     win32print.StartPagePrinter(hPrinter)
    #     win32print.WritePrinter(hPrinter, payload)
    #     win32print.EndPagePrinter(hPrinter)
    #     win32print.EndDocPrinter(hPrinter)
    # finally:
    #     win32print.ClosePrinter(hPrinter)

def print_batch(lines: list[TransactionLine]):
    for line in lines:
        #print_label(line.package) #TODO
        print(line.package.barcode)

if __name__ == "__main__":
    print_label(Package(barcode="1-4073421-01", lot=Lot(serial="4073421", product=Product(name="MICROVETTE 100 K3E"))))