import win32print

import sys
import os
import smtplib
from typing import cast
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.models.transaction_line import TransactionLine
from app.models.package import Package
from app.models.lot import Lot
from app.models.product import Product
from email.message import EmailMessage

def send_email(to_addrs, subject, body):
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", 587))
    username  = os.getenv("SMTP_USER")
    password  = os.getenv("SMTP_PASS")

    if not all([smtp_host, username, password]):
        raise RuntimeError("Missing SMTP configuration in env variables")

    smtp_host = cast(str, smtp_host)
    username  = cast(str, username)
    password  = cast(str, password)

    # Build the message
    msg = EmailMessage()
    msg["From"]    = username
    msg["To"]      = (", ".join(to_addrs)
                      if isinstance(to_addrs, (list, tuple))
                      else to_addrs)
    msg["Subject"] = subject
    msg.set_content(body)

    # connect and authenticate
    with smtplib.SMTP(smtp_host, smtp_port) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.login(username, password)
        smtp.send_message(msg)

    print(f"Sent email to {msg['To']} via {smtp_host}:{smtp_port}")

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

    # Open the printer in RAW mode
    hPrinter = win32print.OpenPrinter(PRINTER_NAME)
    try:
        # Start a raw document
        job   = win32print.StartDocPrinter(hPrinter, 1, ("Zebra print", "", "RAW"))
        win32print.StartPagePrinter(hPrinter)
        win32print.WritePrinter(hPrinter, payload)
        win32print.EndPagePrinter(hPrinter)
        win32print.EndDocPrinter(hPrinter)
    finally:
        win32print.ClosePrinter(hPrinter)

def print_batch(lines: list[TransactionLine]):
    for line in lines:
        #print_label(line.package) #TODO
        print(line.package.barcode)

if __name__ == "__main__":
    print_label(Package(barcode="1-4073421-01", lot=Lot(serial="4073421", product=Product(name="MICROVETTE 100 K3E"))))