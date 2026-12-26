import io
from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_billing_pdf(doc) -> bytes:
    buf = io.BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("title", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#0f172a"))
    sub_style = ParagraphStyle("sub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), leading=13)
    bold_style = ParagraphStyle("bold", parent=styles["Normal"], fontSize=10, textColor=colors.HexColor("#0f172a"), leading=14)

    elements = []
    header_data = [
        [
            Paragraph(f"<b>{settings.BRAND_NAME}</b><br/>{settings.COMPANY_ADDRESS}<br/>GSTIN: {settings.COMPANY_GSTIN} · State: {settings.COMPANY_STATE} ({settings.COMPANY_STATE_CODE})<br/>{settings.COMPANY_EMAIL} · {settings.COMPANY_PHONE}", sub_style),
            Paragraph(f"<b>{doc.get_doc_type_display().upper()}</b><br/>No: <b>{doc.document_number}</b><br/>Date: {doc.issue_date}<br/>Due: {doc.due_date or '—'}<br/>Status: {doc.status.replace('_', ' ').title()}", bold_style),
        ]
    ]
    header_table = Table(header_data, colWidths=[105 * mm, 69 * mm])
    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, 0), 1.5, colors.HexColor("#4f46e5")),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 10),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 8 * mm))

    cust = doc.customer
    bill_to = Paragraph(
        f"<b>Bill To:</b><br/>{cust.display_name} ({cust.customer_code})<br/>"
        f"{cust.billing_address or '—'}<br/>{cust.city}, {cust.state} ({cust.state_code}) {cust.postal_code}<br/>"
        f"GSTIN: {cust.gstin or 'Unregistered'} · Place of Supply: {doc.place_of_supply}",
        sub_style,
    )
    elements.append(bill_to)
    elements.append(Spacer(1, 6 * mm))

    rows = [["#", "Description", "HSN/SAC", "Qty", "Rate (INR)", "GST %", "Amount (INR)"]]
    for idx, item in enumerate(doc.items.all(), start=1):
        rows.append([
            str(idx),
            item.description,
            item.hsn_sac,
            f"{item.quantity:,.2f}",
            f"{item.unit_price:,.2f}",
            f"{item.tax_rate:.1f}%",
            f"{item.line_subtotal:,.2f}",
        ])

    item_table = Table(rows, colWidths=[10 * mm, 64 * mm, 20 * mm, 16 * mm, 24 * mm, 16 * mm, 24 * mm], repeatRows=1)
    item_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(item_table)
    elements.append(Spacer(1, 6 * mm))

    totals_rows = [
        ["Subtotal", f"INR {doc.subtotal:,.2f}"],
        ["Discount", f"- INR {doc.discount_amount:,.2f}"],
        ["Taxable Value", f"INR {doc.taxable_amount:,.2f}"],
    ]
    if doc.is_interstate:
        totals_rows.append(["IGST", f"INR {doc.igst_amount:,.2f}"])
    else:
        totals_rows.append(["CGST", f"INR {doc.cgst_amount:,.2f}"])
        totals_rows.append(["SGST", f"INR {doc.sgst_amount:,.2f}"])
    totals_rows.extend([
        ["Grand Total", f"INR {doc.total_amount:,.2f}"],
        ["Amount Paid", f"INR {doc.amount_paid:,.2f}"],
        ["Balance Due", f"INR {doc.balance_due:,.2f}"],
    ])
    totals_table = Table(totals_rows, colWidths=[45 * mm, 35 * mm], hAlign="RIGHT")
    totals_table.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("LINEABOVE", (0, -3), (-1, -3), 1, colors.HexColor("#0f172a")),
        ("FONTNAME", (0, -3), (-1, -3), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#eef2ff")),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(totals_table)
    elements.append(Spacer(1, 10 * mm))

    if doc.notes:
        elements.append(Paragraph(f"<b>Notes:</b> {doc.notes}", sub_style))
        elements.append(Spacer(1, 3 * mm))
    elements.append(Paragraph(f"<b>Terms & Conditions:</b> {doc.terms}", sub_style))
    elements.append(Spacer(1, 8 * mm))
    elements.append(Paragraph(f"This is a computer-generated document issued by {settings.BRAND_NAME}.", ParagraphStyle("foot", parent=sub_style, fontSize=8, textColor=colors.HexColor("#94a3b8"))))

    pdf.build(elements)
    return buf.getvalue()
