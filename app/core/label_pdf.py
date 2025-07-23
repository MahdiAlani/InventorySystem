from __future__ import annotations

import io
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.graphics.barcode import code128
from reportlab.lib.utils import ImageReader

from app.models.package import Package

LABEL_WIDTH_MM  = 51
LABEL_HEIGHT_MM = 25
PAGE_SIZE = (LABEL_WIDTH_MM * mm, LABEL_HEIGHT_MM * mm)

LOGO_PATH = "app/web/static/imgs/horizontal_logo.png"

def _draw_label(c: canvas.Canvas, pkg: Package):
    # ---------- pull data from your model ----------
    receiving_date   = pkg.received_at.strftime("%Y-%m-%d")
    expiry_date      = pkg.expiry_date.strftime("%Y-%m-%d")
    temp_on_arrival  = pkg.temp_on_arrival
    received_by      = ""  # TODO: pkg.received_by.full_name
    # ------------------------------------------------

    # Barcode
    b_val = pkg.barcode.strip()
    bc = code128.Code128(
        b_val,
        barHeight=14*mm,
        barWidth=0.32*mm,  # >= 3 dots on 203 dpi printers
        humanReadable=False
    )
    bw, bh = bc.wrap(0, 0)
    barcode_x = (PAGE_SIZE[0] - bw) / 2
    barcode_y = PAGE_SIZE[1] - bh - 2*mm
    bc.drawOn(c, barcode_x, barcode_y)

    # Logo centered over barcode
    if LOGO_PATH:
        try:
            img = ImageReader(LOGO_PATH)
            logo_w = bw * 0.2
            iw, ih = img.getSize()
            ratio = logo_w / iw
            logo_h = ih * ratio
            logo_x = barcode_x + (bw - logo_w) / 2
            logo_y = barcode_y + (bh - logo_h) / 2
            c.setFillColorRGB(1, 1, 1)
            c.rect(logo_x, logo_y, logo_w, logo_h, stroke=0, fill=1)
            c.drawImage(img, logo_x, logo_y, width=logo_w, height=logo_h, mask='auto')
        except Exception:
            pass

    # Product name
    c.setFont("Helvetica", 8)
    product_name = pkg.lot.product.name[:30]
    c.drawCentredString(PAGE_SIZE[0] / 2,
                        PAGE_SIZE[1] - bh - 6*mm,
                        product_name)

    # Lot & package
    c.setFont("Helvetica", 7)
    lot_line = f"Lot: {pkg.lot.serial}   Pkg: {pkg.seq:02}"
    c.drawCentredString(PAGE_SIZE[0] / 2, 12*mm, lot_line)

    # Info block
    c.setFont("Helvetica", 6)
    info_lines = [
        f"Received: {receiving_date}",
        f"Expiry: {expiry_date}",
        f"Temp on arrival: {temp_on_arrival}",
        f"Received by: {received_by}",
    ]
    y = 8*mm
    for line in info_lines:
        c.drawCentredString(PAGE_SIZE[0] / 2, y, line)
        y -= 2.6*mm

def generate_label_pdf(package: Package) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=PAGE_SIZE)
    c.setPageSize(PAGE_SIZE)
    _draw_label(c, package)
    c.showPage()
    c.save()
    pdf = buf.getvalue()
    buf.close()
    return pdf

def generate_labels_pdf(packages: list[Package]) -> bytes:
    if not packages:
        raise ValueError("No packages provided")

    buf = io.BytesIO()
    c = canvas.Canvas(buf)

    for i, pkg in enumerate(packages):
        c.setPageSize(PAGE_SIZE)
        _draw_label(c, pkg)
        if i != len(packages) - 1:
            c.showPage()

    c.save()
    pdf = buf.getvalue()
    buf.close()
    return pdf
