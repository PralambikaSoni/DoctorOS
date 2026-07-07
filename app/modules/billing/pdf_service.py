import os
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from app.core.config import settings

def generate_invoice_pdf(
    pdf_path: str,
    clinic,
    invoice,
    patient,
    items,
    payments
) -> str:
    """
    Renders a professional, beautifully styled Invoice PDF using ReportLab
    matching the Canva template design system and colors.
    """
    # Create target directories
    os.makedirs(os.path.dirname(os.path.abspath(pdf_path)), exist_ok=True)

    # Set up letter size document
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=letter,
        rightMargin=40, leftMargin=40,
        topMargin=40, bottomMargin=40
    )
    
    styles = getSampleStyleSheet()
    
    # Custom palette matching Canva templates
    primary_color = colors.HexColor("#065492")          # Deep Blue
    secondary_color = colors.HexColor("#1A9BAA")        # Teal Accent
    dark_slate = colors.HexColor("#1E293B")             # High Contrast Text
    light_teal = colors.HexColor("#F3FAFB")             # Shaded background
    border_accent = colors.HexColor("#CBE5E8")          # Shaded borders
    
    title_style = ParagraphStyle(
        "InvoiceTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=24,
        textColor=primary_color,
        spaceAfter=2
    )
    
    normal_text = ParagraphStyle(
        "NormalText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=dark_slate,
        leading=12
    )
    
    totals_text = ParagraphStyle(
        "TotalsText",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        textColor=primary_color,
        leading=14
    )
    
    section_heading = ParagraphStyle(
        "SectionHead",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=primary_color,
        spaceBefore=10,
        spaceAfter=4
    )
    
    story = []
    
    # 1. Header (Clinic details & Invoice branding)
    header_data = [
        [
            Paragraph(f"<b>{clinic.name}</b>", title_style),
            Paragraph(f"<font size=14 color='#065492'><b>INVOICE</b></font><br/><b>Invoice No:</b> {invoice.invoice_number}<br/><b>Date:</b> {invoice.invoice_date.strftime('%d-%b-%Y')}", normal_text)
        ],
        [
            Paragraph(f"{clinic.address or ''}<br/>Phone: {clinic.phone or ''} | Email: {clinic.email or ''}", normal_text),
            Paragraph(f"<b>Status:</b> {invoice.status.value.replace('_', ' ').upper()}", normal_text)
        ]
    ]
    header_table = Table(header_data, colWidths=[310, 210])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2),
        ('TOPPADDING', (0,0), (-1,-1), 2),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 8))
    
    # Accent dividing bar
    divider = Table([[""]], colWidths=[520], rowHeights=[2])
    divider.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (0,0), primary_color),
        ('TOPPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(divider)
    story.append(Spacer(1, 10))
    
    # 2. Patient Billing Profile (Shaded box)
    patient_data = [
        [
            Paragraph(f"<b>Billed To:</b> {patient.full_name}", normal_text),
            Paragraph(f"<b>Patient ID:</b> {patient.id}", normal_text)
        ],
        [
            Paragraph(f"<b>Contact:</b> {patient.phone}", normal_text),
            Paragraph(f"<b>Email:</b> {patient.email or '-'}", normal_text)
        ],
        [
            Paragraph(f"<b>Address:</b> {patient.address or '-'}", normal_text),
            Paragraph(f"<b>Gender:</b> {patient.gender.value.capitalize()}", normal_text)
        ]
    ]
    patient_table = Table(patient_data, colWidths=[260, 260])
    patient_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), light_teal),
        ('BOX', (0,0), (-1,-1), 1, border_accent),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('PADDING', (0,0), (-1,-1), 6),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.white),
    ]))
    story.append(patient_table)
    story.append(Spacer(1, 15))
    
    # 3. Invoice Items List Grid
    table_data = [[
        Paragraph("<b>#</b>", normal_text),
        Paragraph("<b>Item Description</b>", normal_text),
        Paragraph("<b>Unit Price</b>", normal_text),
        Paragraph("<b>Qty</b>", normal_text),
        Paragraph("<b>Total (INR)</b>", normal_text),
    ]]
    
    for idx, item in enumerate(items, 1):
        table_data.append([
            Paragraph(str(idx), normal_text),
            Paragraph(item.description, normal_text),
            Paragraph(f"Rs. {item.unit_price:.2f}", normal_text),
            Paragraph(str(item.quantity), normal_text),
            Paragraph(f"Rs. {item.total_price:.2f}", normal_text),
        ])
        
    items_table = Table(table_data, colWidths=[30, 250, 90, 50, 100])
    items_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('LINEBELOW', (0,0), (-1,0), 1.5, primary_color),
        ('LINEBELOW', (0,1), (-1,-1), 0.5, border_accent),
        ('BACKGROUND', (0,0), (-1,0), light_teal),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 12))
    
    # 4. Summation Box (Right-aligned details block)
    balance_due = invoice.total - invoice.amount_paid
    totals_data = [
        [Paragraph("Subtotal", normal_text), Paragraph(f"Rs. {invoice.subtotal:.2f}", normal_text)],
        [Paragraph("Discount", normal_text), Paragraph(f"- Rs. {invoice.discount:.2f}", normal_text)],
        [Paragraph("Tax", normal_text), Paragraph(f"+ Rs. {invoice.tax:.2f}", normal_text)],
        [Paragraph("<b>Total Amount</b>", totals_text), Paragraph(f"<b>Rs. {invoice.total:.2f}</b>", totals_text)],
        [Paragraph("Amount Paid", normal_text), Paragraph(f"Rs. {invoice.amount_paid:.2f}", normal_text)],
        [Paragraph("<b>Balance Due</b>", totals_text), Paragraph(f"<b>Rs. {balance_due:.2f}</b>", totals_text)],
    ]
    
    totals_table = Table(totals_data, colWidths=[130, 90])
    totals_table.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('LINEBELOW', (0,2), (1,2), 1, primary_color),
        ('LINEBELOW', (0,4), (1,4), 1, primary_color),
    ]))
    
    wrapper_data = [["", totals_table]]
    wrapper_table = Table(wrapper_data, colWidths=[300, 220])
    wrapper_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('ALIGN', (1,0), (1,-1), 'RIGHT'),
    ]))
    story.append(wrapper_table)
    story.append(Spacer(1, 15))
    
    # 5. Payments History (If paid)
    if payments:
        story.append(Paragraph("<b>Payment Receipts Summary</b>", section_heading))
        pay_data = [[
            Paragraph("<b>Receipt Date</b>", normal_text),
            Paragraph("<b>Payment Method</b>", normal_text),
            Paragraph("<b>Reference Info</b>", normal_text),
            Paragraph("<b>Amount Paid</b>", normal_text),
        ]]
        for pay in payments:
            pay_data.append([
                Paragraph(pay.recorded_at.strftime('%d-%b-%Y %H:%M'), normal_text),
                Paragraph(pay.payment_method.value.upper(), normal_text),
                Paragraph(pay.reference_note or "-", normal_text),
                Paragraph(f"Rs. {pay.amount:.2f}", normal_text),
            ])
        pay_table = Table(pay_data, colWidths=[130, 110, 150, 130])
        pay_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('PADDING', (0,0), (-1,-1), 4),
            ('LINEBELOW', (0,0), (-1,0), 1, secondary_color),
            ('LINEBELOW', (0,1), (-1,-1), 0.5, border_accent),
        ]))
        story.append(pay_table)
        story.append(Spacer(1, 15))
        
    # 6. Footer Signature
    sig_elements = []
    sig_elements.append(Spacer(1, 15))
    sig_data = [
        ["", Paragraph("<b>Authorized Clinic Signature</b>", normal_text)],
        ["", Paragraph("Nagpur Clinic Office", normal_text)]
    ]
    sig_table = Table(sig_data, colWidths=[360, 160])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (1,0), (1,-1), 'RIGHT'),
        ('VALIGN', (0,0), (-1,-1), 'BOTTOM'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1),
    ]))
    sig_elements.append(sig_table)
    story.append(KeepTogether(sig_elements))
    
    # Compile
    doc.build(story)
    return pdf_path
