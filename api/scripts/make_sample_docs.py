#!/usr/bin/env python3
"""Generate the sample corpus used by the demo.

Four files, chosen to exercise different parts of the pipeline:

  msa.pdf        multi-page born-digital contract (numbered clauses)
  handbook.pdf   policy document (the question most clients actually ask)
  manual.pdf     equipment manual with a table of error codes
  invoice.pdf    a *scanned* page -- an image of text, no text layer at all,
                 so it only becomes searchable after Tesseract reads it

Run:  python scripts/make_sample_docs.py ../samples
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

STYLES = getSampleStyleSheet()
BODY = ParagraphStyle("Body", parent=STYLES["BodyText"], fontSize=10.5, leading=15, spaceAfter=8)
H1 = ParagraphStyle("H1", parent=STYLES["Heading1"], fontSize=15, spaceAfter=14)
H2 = ParagraphStyle("H2", parent=STYLES["Heading2"], fontSize=11.5, spaceBefore=12, spaceAfter=6)


def _build(path: Path, blocks: list) -> None:
    doc = SimpleDocTemplate(
        str(path),
        pagesize=LETTER,
        leftMargin=1 * inch,
        rightMargin=1 * inch,
        topMargin=1 * inch,
        bottomMargin=1 * inch,
        title=path.stem,
    )
    doc.build(blocks)
    print(f"  wrote {path.name}")


def msa(path: Path) -> None:
    blocks = [
        Paragraph("MASTER SERVICES AGREEMENT", H1),
        Paragraph(
            "This Master Services Agreement (the &quot;Agreement&quot;) is entered into as of "
            "14 March 2025 between Northwind Logistics Inc., a Delaware corporation "
            "(&quot;Client&quot;), and Grayline Systems LLC, a California limited liability company "
            "(&quot;Supplier&quot;).",
            BODY,
        ),
        Paragraph("1. DEFINITIONS", H2),
        Paragraph(
            "1.1 &quot;Services&quot; means the professional services described in each Statement of "
            "Work executed under this Agreement. 1.2 &quot;Deliverables&quot; means any work product "
            "Supplier provides to Client under a Statement of Work. 1.3 &quot;Confidential "
            "Information&quot; means non-public information disclosed by either party and marked "
            "confidential, or which a reasonable person would understand to be confidential.",
            BODY,
        ),
        Paragraph("2. TERM", H2),
        Paragraph(
            "2.1 This Agreement begins on the Effective Date and continues for an initial term "
            "of twenty-four (24) months. 2.2 It renews automatically for successive twelve (12) "
            "month periods unless either party gives written notice of non-renewal at least "
            "sixty (60) days before the end of the then-current term.",
            BODY,
        ),
        Paragraph("3. FEES AND PAYMENT", H2),
        Paragraph(
            "3.1 Client shall pay the fees set out in each Statement of Work. 3.2 Supplier "
            "invoices monthly in arrears. 3.3 Invoices are payable Net 45 days from the date of "
            "receipt. 3.4 Undisputed amounts outstanding more than fifteen (15) days past due "
            "accrue interest at 1.0% per month. 3.5 Fees exclude taxes; Client is responsible "
            "for all sales, use and value-added taxes other than taxes on Supplier's income.",
            BODY,
        ),
        Paragraph("4. RATE INCREASES", H2),
        Paragraph(
            "4.1 Supplier may increase rates no more than once in any twelve (12) month period. "
            "4.2 Any increase is capped at four percent (4%) and requires ninety (90) days' "
            "prior written notice to Client.",
            BODY,
        ),
        PageBreak(),
        Paragraph("5. INTELLECTUAL PROPERTY", H2),
        Paragraph(
            "5.1 On full payment of the fees for the relevant Statement of Work, Supplier "
            "assigns to Client all right, title and interest in the Deliverables. 5.2 Supplier "
            "retains ownership of its pre-existing tools, libraries and know-how, and grants "
            "Client a perpetual, non-exclusive licence to use them as embedded in the "
            "Deliverables.",
            BODY,
        ),
        Paragraph("6. CONFIDENTIALITY", H2),
        Paragraph(
            "6.1 Each party shall protect the other's Confidential Information with no less "
            "than reasonable care. 6.2 The confidentiality obligations survive for five (5) "
            "years after termination, except for trade secrets, which are protected for as long "
            "as they remain trade secrets.",
            BODY,
        ),
        Paragraph("7. DATA PROTECTION", H2),
        Paragraph(
            "7.1 Supplier shall process Client personal data only as instructed by Client. "
            "7.2 Supplier shall notify Client of any personal data breach without undue delay "
            "and in any event within seventy-two (72) hours of becoming aware of it. "
            "7.3 Supplier shall not transfer Client personal data outside the European Economic "
            "Area without Client's prior written consent.",
            BODY,
        ),
        Paragraph("8. SERVICE LEVELS", H2),
        Paragraph(
            "8.1 Supplier shall maintain 99.5% monthly uptime for hosted components. "
            "8.2 If uptime falls below 99.5% in a month, Client is entitled to a service credit "
            "of 5% of that month's fees; below 98.0%, the credit is 15%. 8.3 Service credits are "
            "Client's sole remedy for missed service levels and must be claimed within thirty "
            "(30) days of the end of the affected month.",
            BODY,
        ),
        PageBreak(),
        Paragraph("9. WARRANTIES", H2),
        Paragraph(
            "9.1 Supplier warrants that the Services will be performed in a professional and "
            "workmanlike manner by suitably qualified personnel. 9.2 Supplier warrants that the "
            "Deliverables will conform to the specifications in the applicable Statement of Work "
            "for ninety (90) days after acceptance.",
            BODY,
        ),
        Paragraph("10. LIMITATION OF LIABILITY", H2),
        Paragraph(
            "10.1 Neither party is liable for indirect, incidental, special or consequential "
            "damages, or for lost profits or lost data. 10.2 Each party's total aggregate "
            "liability under this Agreement is limited to the fees paid or payable by Client in "
            "the twelve (12) months immediately preceding the event giving rise to the claim. "
            "10.3 The cap in clause 10.2 does not apply to liability for breach of "
            "confidentiality, infringement of intellectual property rights, a party's gross "
            "negligence or wilful misconduct, or Client's obligation to pay fees.",
            BODY,
        ),
        Paragraph("11. TERMINATION", H2),
        Paragraph(
            "11.1 Either party may terminate this Agreement for convenience on thirty (30) "
            "days' written notice. 11.2 Either party may terminate immediately on written "
            "notice if the other party commits a material breach and fails to cure it within "
            "fifteen (15) days of being notified. 11.3 On termination, Client shall pay for all "
            "Services performed up to the effective date of termination. 11.4 Supplier shall, on "
            "request and at Client's cost, provide reasonable transition assistance for up to "
            "sixty (60) days after termination.",
            BODY,
        ),
        Paragraph("12. GOVERNING LAW", H2),
        Paragraph(
            "12.1 This Agreement is governed by the laws of the State of Delaware, without "
            "regard to its conflict of laws rules. 12.2 The parties submit to the exclusive "
            "jurisdiction of the state and federal courts located in Wilmington, Delaware. "
            "12.3 Before filing suit, the parties shall attempt resolution through good-faith "
            "escalation to each party's executive sponsor for fifteen (15) business days.",
            BODY,
        ),
    ]
    _build(path, blocks)


def handbook(path: Path) -> None:
    blocks = [
        Paragraph("NORTHWIND LOGISTICS — EMPLOYEE HANDBOOK", H1),
        Paragraph("Revision 7, effective 1 January 2026. Supersedes Revision 6.", BODY),
        Paragraph("SECTION 3 — PAID TIME OFF", H2),
        Paragraph(
            "3.1 Full-time employees accrue 18 days of paid time off per year, accruing at 1.5 "
            "days per completed month of service. 3.2 Employees in their first 90 days accrue "
            "PTO but may not take it except with written approval from their manager and the "
            "People team. 3.3 Up to 5 unused PTO days carry over into the following calendar "
            "year; anything above 5 days is forfeited on 31 January.",
            BODY,
        ),
        Paragraph("SECTION 4 — REMOTE AND HYBRID WORK", H2),
        Paragraph(
            "4.1 Office-based roles follow a hybrid schedule of three days on site per week, "
            "with Tuesday and Thursday designated as all-hands days. 4.2 Fully remote "
            "arrangements require VP approval and are reviewed every six months. 4.3 Employees "
            "working remotely from outside their country of employment for more than 20 "
            "consecutive days must notify the People team in advance, because of tax residency "
            "rules.",
            BODY,
        ),
        Paragraph("SECTION 5 — EXPENSES", H2),
        Paragraph(
            "5.1 Expenses must be submitted within 30 days of being incurred. 5.2 Receipts are "
            "required for any single expense of USD 25 or more. 5.3 Domestic flights should be "
            "booked in economy; flights longer than six hours may be booked in premium economy. "
            "5.4 Meal reimbursement is capped at USD 60 per day while travelling. 5.5 Approved "
            "expenses are paid out with the next payroll run after approval.",
            BODY,
        ),
        PageBreak(),
        Paragraph("SECTION 6 — EQUIPMENT", H2),
        Paragraph(
            "6.1 Each employee is issued a laptop on a 36-month refresh cycle. 6.2 A home "
            "office allowance of USD 500 is available once every two years, claimed through the "
            "expenses system. 6.3 Lost or stolen equipment must be reported to IT Security "
            "within 24 hours.",
            BODY,
        ),
        Paragraph("SECTION 7 — LEAVING THE COMPANY", H2),
        Paragraph(
            "7.1 Employees are asked to give four weeks' written notice; managers and above are "
            "asked to give eight weeks. 7.2 Accrued and unused PTO is paid out in the final "
            "payroll. 7.3 All company equipment must be returned within five business days of "
            "the last working day.",
            BODY,
        ),
    ]
    _build(path, blocks)


def manual(path: Path) -> None:
    blocks = [
        Paragraph("GRAYLINE GL-400 CONVEYOR CONTROLLER — SERVICE MANUAL", H1),
        Paragraph("Document GL400-SM Rev C. For qualified maintenance personnel only.", BODY),
        Paragraph("2. SCHEDULED MAINTENANCE", H2),
        Paragraph(
            "2.1 Inspect and tension the drive belt every 500 operating hours. 2.2 Replace the "
            "air filter cartridge every 2,000 operating hours, or every 1,000 hours in dusty "
            "environments. 2.3 Lubricate the idler bearings every 1,000 operating hours with "
            "NLGI Grade 2 lithium grease. 2.4 Replace the backup battery on the controller board "
            "every 36 months regardless of hours.",
            BODY,
        ),
        Paragraph("3. TORQUE SPECIFICATIONS", H2),
        Paragraph(
            "3.1 Motor mount bolts: 48 Nm. 3.2 Drive pulley set screws: 12 Nm. 3.3 Terminal "
            "block screws: 0.8 Nm. Over-torquing the terminal block is the most common cause of "
            "intermittent E-204 faults.",
            BODY,
        ),
        PageBreak(),
        Paragraph("4. FAULT CODES", H2),
        Paragraph(
            "E-101 — Mains undervoltage. Supply dropped below 198 VAC. Check incoming supply "
            "and the inline fuse F1.",
            BODY,
        ),
        Paragraph(
            "E-118 — Motor overcurrent. Draw exceeded 14.5 A for more than two seconds. Check "
            "for a jammed belt or a seized idler bearing before resetting.",
            BODY,
        ),
        Paragraph(
            "E-204 — Encoder signal lost. The controller saw no pulses for 400 ms while the "
            "drive was commanded. Inspect the encoder cable shield and the terminal block "
            "torque; see section 3.3.",
            BODY,
        ),
        Paragraph(
            "E-250 — Thermal trip. Heatsink exceeded 85 degrees Celsius. Clear the vents and "
            "confirm the fan spins freely. The unit will not restart until the heatsink falls "
            "below 70 degrees Celsius.",
            BODY,
        ),
        Paragraph(
            "E-311 — Safety circuit open. An emergency stop or guard interlock is engaged. "
            "The fault latches and requires a manual reset at the panel after the circuit is "
            "restored.",
            BODY,
        ),
        Paragraph("5. WARRANTY", H2),
        Paragraph(
            "5.1 The controller carries a 24-month warranty from the date of commissioning. "
            "5.2 The warranty is void if the unit has been opened by anyone other than an "
            "authorised service partner, or if fault code history shows more than three E-250 "
            "thermal trips without a recorded vent cleaning.",
            BODY,
        ),
    ]
    _build(path, blocks)


SCANNED_LINES = [
    "GRAYLINE SYSTEMS LLC",
    "1180 Harrison Street, Oakland, CA 94612",
    "",
    "INVOICE",
    "",
    "Invoice number:  GS-2026-0418",
    "Invoice date:    04 February 2026",
    "Due date:        21 March 2026   (Net 45)",
    "",
    "Bill to:",
    "  Northwind Logistics Inc.",
    "  Accounts Payable",
    "  400 Canal Street, Wilmington, DE 19801",
    "",
    "Purchase order:  NW-PO-77421",
    "Statement of Work: SOW-04 Platform Migration",
    "",
    "Description                              Qty     Rate      Amount",
    "-----------------------------------------------------------------",
    "Senior engineer, January 2026            148   185.00    27,380.00",
    "Solution architect, January 2026          32   240.00     7,680.00",
    "Project management, January 2026          24   140.00     3,360.00",
    "GL-400 controller spares (3 units)         3   910.00     2,730.00",
    "-----------------------------------------------------------------",
    "                                     Subtotal           41,150.00",
    "                                     Tax (0%)                0.00",
    "                                     TOTAL DUE USD      41,150.00",
    "",
    "Remit to: Pacific Commerce Bank, account 4417-882190",
    "Late payments accrue interest at 1.0% per month under clause 3.4",
    "of the Master Services Agreement dated 14 March 2025.",
]


def scanned_invoice(path: Path) -> None:
    """Render text into a bitmap and wrap the bitmap in a PDF.

    The result has no text layer, which is exactly the file type that breaks
    naive document pipelines. A light rotation and a grey background imitate a
    real desk scanner so the OCR step is doing genuine work.
    """
    width, height = 1700, 2200
    image = Image.new("L", (width, height), 243)
    draw = ImageDraw.Draw(image)

    font = None
    for candidate in (
        "/System/Library/Fonts/Supplemental/Courier New.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/Library/Fonts/Courier New.ttf",
    ):
        try:
            font = ImageFont.truetype(candidate, 30)
            break
        except Exception:
            continue
    if font is None:
        font = ImageFont.load_default()

    y = 150
    for line in SCANNED_LINES:
        draw.text((140, y), line, fill=38, font=font)
        y += 46

    image = image.rotate(-0.4, expand=False, fillcolor=243)
    image.save(path, "PDF", resolution=200.0)
    print(f"  wrote {path.name}  (image-only: needs OCR)")


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "samples").resolve()
    out.mkdir(parents=True, exist_ok=True)
    print(f"generating sample corpus in {out}")
    msa(out / "msa.pdf")
    handbook(out / "handbook.pdf")
    manual(out / "manual.pdf")
    scanned_invoice(out / "invoice-scanned.pdf")
    print("done")


if __name__ == "__main__":
    main()
