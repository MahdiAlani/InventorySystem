"""Utilities to generate a PDF label for a `Package`.

The label matches the information originally printed on the physical
label: a Code-128 barcode, product name, lot number and package sequence.
It fits a 51 × 25 mm label (≈ 2 × 1 inch).
"""

from __future__ import annotations

import io
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.graphics.barcode import code128

from app.models.package import Package

# Label dimensions in millimetres (matches original ZPL definition)
LABEL_WIDTH_MM = 51
LABEL_HEIGHT_MM = 25

# Calculated points (1 pt = 1/72 in ≈ 0.352 mm)
PAGE_SIZE = (LABEL_WIDTH_MM * mm, LABEL_HEIGHT_MM * mm)


def generate_label_pdf(package: Package) -> bytes:
    """Return a PDF *bytes* representing the label for *package*.

    The PDF is created entirely in-memory so it can be streamed back to the
    client without touching the file-system.
    """

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=PAGE_SIZE)

    # -------------------------------------------------------------------
    # Barcode (Code-128)
    # -------------------------------------------------------------------
    barcode_val = package.barcode
    barcode = code128.Code128(barcode_val, barHeight=14 * mm, humanReadable=False)
    bw, bh = barcode.wrap(0, 0)
    barcode.drawOn(c, (PAGE_SIZE[0] - bw) / 2, PAGE_SIZE[1] - bh - 2 * mm)

    # -------------------------------------------------------------------
    # Product name (centre-aligned)
    # -------------------------------------------------------------------
    c.setFont("Helvetica", 8)
    product_name = package.lot.product.name
    c.drawCentredString(PAGE_SIZE[0] / 2, PAGE_SIZE[1] - bh - 6 * mm, product_name[:30])

    # -------------------------------------------------------------------
    # Lot & package number (bottom centre)
    # -------------------------------------------------------------------
    lot_line = f"Lot: {package.lot.serial}   Pkg: {package.seq:02}"
    c.setFont("Helvetica", 7)
    c.drawCentredString(PAGE_SIZE[0] / 2, 2 * mm, lot_line)

    c.showPage()
    c.save()

    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


# -------------------------------------------------
# Batch PDF generation (multiple labels)
# -------------------------------------------------

def generate_labels_pdf(packages: list["Package"]) -> bytes:
    """Return a single PDF (bytes) containing one page per *package* label.

    This simply reuses the drawing logic of *generate_label_pdf* for each
    package but writes all pages into a single in-memory PDF so it can be
    streamed directly to the client. No temporary files are created.
    """

    import io as _io
    from reportlab.pdfgen import canvas as _canvas

    if not packages:
        raise ValueError("No packages provided to generate_labels_pdf")

    buf = _io.BytesIO()
    c = _canvas.Canvas(buf, pagesize=PAGE_SIZE)

    for idx, pkg in enumerate(packages):
        # Re-draw the content for each label.
        # This repeats the code in *generate_label_pdf* but avoids an import
        # loop or dependence on external PDF merging libraries.

        # -------------------------------------------------------------
        # Barcode (Code-128)
        # -------------------------------------------------------------
        b_val = pkg.barcode
        barcode = code128.Code128(b_val, barHeight=14 * mm, humanReadable=False)
        bw, bh = barcode.wrap(0, 0)
        barcode.drawOn(c, (PAGE_SIZE[0] - bw) / 2, PAGE_SIZE[1] - bh - 2 * mm)

        # Product name (centre-aligned)
        c.setFont("Helvetica", 8)
        prod_name = pkg.lot.product.name
        c.drawCentredString(PAGE_SIZE[0] / 2, PAGE_SIZE[1] - bh - 6 * mm, prod_name[:30])

        # Lot & package number (bottom centre)
        lot_line = f"Lot: {pkg.lot.serial}   Pkg: {pkg.seq:02}"
        c.setFont("Helvetica", 7)
        c.drawCentredString(PAGE_SIZE[0] / 2, 2 * mm, lot_line)

        # New page unless last label
        c.showPage()

    c.save()
    pdf_bytes = buf.getvalue()
    buf.close()
    return pdf_bytes 