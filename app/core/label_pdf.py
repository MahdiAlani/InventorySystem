from __future__ import annotations

"""Label‑generator tuned for 51×25 mm thermo‑transfer stock.
"""

import io
from typing import List

from reportlab.pdfgen import canvas
from reportlab.graphics.barcode import code128
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader

from app.models.package import Package

# ---------------------------------------------------------------------------
# Layout constants – tweak here only
# ---------------------------------------------------------------------------
LABEL_WIDTH_MM: int = 51
LABEL_HEIGHT_MM: int = 25
PAGE_SIZE = (LABEL_WIDTH_MM * mm, LABEL_HEIGHT_MM * mm)

# Minimal but safe margins
TOP_MARGIN_MM = 0.3
BOTTOM_MARGIN_MM = 1.0
SIDE_MARGIN_MM = 1.2

# Barcode tuned for balance with text
BARCODE_HEIGHT_MM = 12  # was 14 – lowered to free space
BAR_WIDTH_MM = 0.38

LOGO_MAX_WIDTH_RATIO = 0.25
LOGO_PATH = "app/web/static/imgs/horizontal_logo_bw.png"

# Spacing (all in mm) - proper spacing for 7pt font
GAP_AFTER_BARCODE_MM = 2.0
NAME_LOT_GAP_MM = 2.5
LOT_INFO_GAP_MM = 2.0
ROW_SPACING_MM = 2.2

FONT_SIZE_PT = 7  # uniform font size, readable at arm's length

# ---------------------------------------------------------------------------
# Helper – draw logo centred in the barcode
# ---------------------------------------------------------------------------

def _draw_logo_in_barcode(
    c: canvas.Canvas,
    img_reader: ImageReader,
    barcode_x: float,
    barcode_y: float,
    barcode_w: float,
    barcode_h: float,
) -> None:
    iw, ih = img_reader.getSize()
    logo_w = barcode_w * LOGO_MAX_WIDTH_RATIO
    ratio = logo_w / iw
    logo_h = ih * ratio

    if logo_h > barcode_h * 0.7:
        logo_h = barcode_h * 0.7
        logo_w = iw * (logo_h / ih)

    logo_x = barcode_x + (barcode_w - logo_w) / 2
    logo_y = barcode_y + (barcode_h - logo_h) / 2

    c.saveState()
    c.setFillColorRGB(1, 1, 1)
    c.rect(logo_x, logo_y, logo_w, logo_h, stroke=0, fill=1)
    c.restoreState()

    c.drawImage(img_reader, logo_x, logo_y, width=logo_w, height=logo_h, mask="auto")

# ---------------------------------------------------------------------------
# Core drawing routine
# ---------------------------------------------------------------------------

def _draw_label(c: canvas.Canvas, pkg: Package) -> None:  # noqa: C901
    # ---------- gather data ----------
    receiving_date = pkg.created_at.strftime("%Y‑%m‑%d") if pkg.created_at else "N/A"
    expiry_date = pkg.expiration_date.strftime("%Y‑%m‑%d") if pkg.expiration_date else "N/A"
    temp_on_arrival = pkg.temp_on_arrival or "N/A"
    received_by_full = pkg.reserved_by.full_name if pkg.reserved_by else "N/A"
    received_by = received_by_full[:18]  # prevent overflow

    # 1) Barcode (top‑anchored)
    bc_val = pkg.barcode.strip()
    bc = code128.Code128(
        bc_val,
        barHeight=BARCODE_HEIGHT_MM * mm,
        barWidth=BAR_WIDTH_MM * mm,
        humanReadable=False,
    )
    bw, bh = bc.wrap(0, 0)
    barcode_x = (PAGE_SIZE[0] - bw) / 2
    barcode_y = PAGE_SIZE[1] - TOP_MARGIN_MM * mm - bh
    bc.drawOn(c, barcode_x, barcode_y)

    try:
        img = ImageReader(LOGO_PATH)
        _draw_logo_in_barcode(c, img, barcode_x, barcode_y, bw, bh)
    except Exception:
        pass

    y = barcode_y - GAP_AFTER_BARCODE_MM * mm

    # Setup fonts once
    c.setFont("Helvetica-Bold", FONT_SIZE_PT)
    c.drawCentredString(PAGE_SIZE[0] / 2, y, pkg.lot.product.name[:30])
    y -= NAME_LOT_GAP_MM * mm

    c.setFont("Helvetica", FONT_SIZE_PT)
    c.drawCentredString(
        PAGE_SIZE[0] / 2,
        y,
        f"Lot: {pkg.lot.serial}   Pkg: {pkg.seq:02}",
    )
    y -= LOT_INFO_GAP_MM * mm

    left_x = SIDE_MARGIN_MM * mm
    right_x = PAGE_SIZE[0] - SIDE_MARGIN_MM * mm

    rows = [
        (f"Rec: {receiving_date}", f"Exp: {expiry_date}"),
        (f"Temp: {temp_on_arrival}", f"By: {received_by}"),
    ]

    for left_txt, right_txt in rows:
        c.drawString(left_x, y, left_txt)
        c.drawRightString(right_x, y, right_txt)
        y -= ROW_SPACING_MM * mm

    # Ensure we end above the bottom margin; if not, we’d shrink spacing.

# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def generate_label_pdf(package: Package) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=PAGE_SIZE)
    _draw_label(c, package)
    c.showPage()
    c.save()
    return buf.getvalue()


def generate_labels_pdf(packages: List[Package]) -> bytes:
    if not packages:
        raise ValueError("No packages provided")

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=PAGE_SIZE)

    for idx, pkg in enumerate(packages):
        _draw_label(c, pkg)
        if idx != len(packages) - 1:
            c.showPage()

    c.save()
    return buf.getvalue()
