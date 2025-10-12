import os
import smtplib
import ssl
from email.message import EmailMessage
from dotenv import load_dotenv
from app.models.package import Package
from app.models.lot import Lot
from app.models.transaction_line import TransactionLine
from app.models.product import Product

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT_SSL = 465  # SSL

# Support both names to match .env and .env.example variants
# Load .env early so getenv works even if the process wasn't launched with envs set
load_dotenv(override=True)
EMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")


def send_email(to_addrs: list[str], subject: str, body: str):
    """Send a plaintext email to one or more recipients via Gmail SMTP.

    Requires environment variables:
    - GMAIL_ADDRESS (or DEFAULT_GMAIL_ADDRESS)
    - GMAIL_APP_PASSWORD (or DEFAULT_GMAIL_APP_PASSWORD)
    """
    if not EMAIL_ADDRESS or not APP_PASSWORD:
        raise RuntimeError(
            "Missing email credentials: set GMAIL_ADDRESS and GMAIL_APP_PASSWORD (or DEFAULT_* variants)."
        )

    if isinstance(to_addrs, str):
        to_addrs = [to_addrs]
    if not to_addrs:
        raise ValueError("to_addrs must contain at least one recipient")

    msg = EmailMessage()
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = ", ".join(to_addrs)
    msg["Subject"] = subject
    msg.set_content(body)

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT_SSL, context=context) as smtp:
        smtp.login(EMAIL_ADDRESS, APP_PASSWORD)
        smtp.send_message(msg)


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