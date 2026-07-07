import os
from datetime import date
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from app.core.config import settings

def generate_prescription_pdf(
    pdf_path: str,
    clinic,
    doctor,
    doctor_profile,
    patient,
    consultation,
    prescription,
    items
) -> str:
    """
    Renders a professional clinical prescription PDF using ReportLab
    matching the Canva template design system and brand metrics.
    """
    # Create the directory for the PDF if it doesn't exist
    os.makedirs(os.path.dirname(os.path.abspath(pdf_path)), exist_ok=True)

    # Set up letter size document with custom margins
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=letter,
        rightMargin=40, leftMargin=40,
        topMargin=40, bottomMargin=40
    )
    
    styles = getSampleStyleSheet()
    
    # Custom palette matching Canva Templates
    primary_color = colors.HexColor("#065492")          # Deep Blue
    secondary_color = colors.HexColor("#1A9BAA")        # Teal Accent
    dark_slate = colors.HexColor("#1E293B")             # High Contrast Text
    light_teal = colors.HexColor("#F3FAFB")             # Pale Shaded Background
    border_accent = colors.HexColor("#CBE5E8")          # Teal Shaded Borders
    
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=22,
        textColor=primary_color,
        spaceAfter=2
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
    
    normal_text = ParagraphStyle(
        "NormalText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=dark_slate,
        leading=12
    )
    
    rx_header_style = ParagraphStyle(
        "RxHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=16,
        textColor=secondary_color,
        spaceBefore=12,
        spaceAfter=4
    )
    
    story = []
    
    # 1. Header (Clinic details & Doctor credentials)
    header_data = [
        [
            Paragraph(f"<b>{clinic.name}</b>", title_style),
            Paragraph(f"<b>Dr. {doctor.full_name}</b><br/>{doctor_profile.qualification or ''}<br/>Reg No: {doctor_profile.registration_number or ''}", normal_text)
        ],
        [
            Paragraph(f"{clinic.address or ''}<br/>Phone: {clinic.phone or ''} | Email: {clinic.email or ''}", normal_text),
            Paragraph(f"<b>Specialization:</b> {doctor_profile.specialization or ''}", normal_text)
        ]
    ]
    header_table = Table(header_data, colWidths=[310, 210])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1),
        ('TOPPADDING', (0,0), (-1,-1), 1),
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
    
    # 2. Patient Demographics Box (Shaded light-teal container)
    age = "Unspecified"
    if patient.date_of_birth:
        today = date.today()
        dob = patient.date_of_birth
        calculated_age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        age = f"{calculated_age} yrs"
        
    demo_data = [
        [
            Paragraph(f"<b>Patient Name:</b> {patient.full_name}", normal_text),
            Paragraph(f"<b>Date:</b> {prescription.issued_at.strftime('%d-%b-%Y')}", normal_text)
        ],
        [
            Paragraph(f"<b>Age / Gender:</b> {age} / {patient.gender.value.capitalize()}", normal_text),
            Paragraph(f"<b>Contact:</b> {patient.phone}", normal_text)
        ],
        [
            Paragraph(f"<b>Blood Group:</b> {patient.blood_group or 'Not Specified'}", normal_text),
            Paragraph(f"<b>Allergies:</b> {patient.known_allergies or 'None Reported'}", normal_text)
        ]
    ]
    demo_table = Table(demo_data, colWidths=[260, 260])
    demo_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), light_teal),
        ('BOX', (0,0), (-1,-1), 1, border_accent),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('PADDING', (0,0), (-1,-1), 6),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.white),
    ]))
    story.append(demo_table)
    story.append(Spacer(1, 12))
    
    # 3. Clinical Findings Summary
    primary_diag = ""
    other_diags = []
    for d in consultation.diagnoses:
        if d.is_primary:
            primary_diag = d.diagnosis_text
        else:
            other_diags.append(d.diagnosis_text)
            
    findings = []
    if consultation.chief_complaint:
        findings.append(f"<b>Chief Complaint:</b> {consultation.chief_complaint}")
        
    diag_summary = primary_diag or "General Consultation"
    if other_diags:
        diag_summary += f" ({', '.join(other_diags)})"
    findings.append(f"<b>Diagnosis:</b> {diag_summary}")
    
    # Add baseline height & weight
    vitals_parts = []
    if consultation.vitals_height:
        vitals_parts.append(f"Height: {consultation.vitals_height}")
    if consultation.vitals_weight:
        vitals_parts.append(f"Weight: {consultation.vitals_weight}")
    if consultation.vitals_bp:
        vitals_parts.append(f"BP: {consultation.vitals_bp}")
    if consultation.vitals_pulse:
        vitals_parts.append(f"Pulse: {consultation.vitals_pulse}")
    if consultation.vitals_temperature:
        vitals_parts.append(f"Temp: {consultation.vitals_temperature}")
        
    if vitals_parts:
        findings.append(f"<b>Vitals:</b> {', '.join(vitals_parts)}")
        
    findings_html = "<br/>".join(findings)
    findings_para = Paragraph(findings_html, normal_text)
    story.append(findings_para)
    story.append(Spacer(1, 10))
    
    # 4. Prescribed Medicines (Rx symbol)
    story.append(Paragraph("Rx", rx_header_style))
    
    # Medicines list grid
    table_data = [[
        Paragraph("<b>Medicine</b>", normal_text),
        Paragraph("<b>Form</b>", normal_text),
        Paragraph("<b>Dosage</b>", normal_text),
        Paragraph("<b>Frequency</b>", normal_text),
        Paragraph("<b>Duration</b>", normal_text),
        Paragraph("<b>Instructions</b>", normal_text),
    ]]
    
    for item in items:
        # Wrap Medicine details with generic subtext
        med_desc = f"<b>{item.medicine.name}</b>"
        if item.medicine.generic_name:
            med_desc += f"<br/><font size=7 color='#64748b'>{item.medicine.generic_name}</font>"
            
        table_data.append([
            Paragraph(med_desc, normal_text),
            Paragraph(item.medicine.form.value.capitalize(), normal_text),
            Paragraph(item.dosage, normal_text),
            Paragraph(item.frequency or "-", normal_text),
            Paragraph(f"{item.duration_days} days" if item.duration_days else "-", normal_text),
            Paragraph(item.special_instructions or "-", normal_text),
        ])
        
    meds_table = Table(table_data, colWidths=[160, 50, 60, 70, 60, 120])
    meds_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('LINEBELOW', (0,0), (-1,0), 1.5, primary_color),
        ('LINEBELOW', (0,1), (-1,-1), 0.5, border_accent),
        ('BACKGROUND', (0,0), (-1,0), light_teal),
    ]))
    story.append(meds_table)
    story.append(Spacer(1, 15))
    
    # 5. General Advice
    if prescription.advice:
        advice_section = [
            Paragraph("<b>General Advice / Patient Instructions:</b>", section_heading),
            Paragraph(prescription.advice.replace("\n", "<br/>"), normal_text),
            Spacer(1, 10)
        ]
        story.extend(advice_section)
        
    # 6. Signature (Aligned bottom-right)
    sig_elements = []
    sig_elements.append(Spacer(1, 15))
    
    # Check signature path
    sig_img = None
    if doctor_profile.signature_image_path:
        abs_sig_path = os.path.abspath(os.path.join(settings.UPLOAD_DIR, doctor_profile.signature_image_path))
        if os.path.exists(abs_sig_path):
            try:
                sig_img = Image(abs_sig_path, width=1.2*inch, height=0.4*inch)
            except Exception:
                pass
                
    if sig_img:
        sig_data = [
            ["", sig_img],
            ["", Paragraph("<b>Authorized Clinician Signature</b>", normal_text)],
            ["", Paragraph(f"Dr. {doctor.full_name}", normal_text)]
        ]
    else:
        sig_data = [
            ["", Paragraph("<b>Digitally Authorized By</b>", normal_text)],
            ["", Paragraph(f"Dr. {doctor.full_name}", normal_text)],
            ["", Paragraph(f"Reg No: {doctor_profile.registration_number or ''}", normal_text)]
        ]
        
    sig_table = Table(sig_data, colWidths=[355, 165])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (1,0), (1,-1), 'RIGHT'),
        ('VALIGN', (0,0), (-1,-1), 'BOTTOM'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1),
    ]))
    sig_elements.append(sig_table)
    
    story.append(KeepTogether(sig_elements))
    
    # Build Document PDF flow
    doc.build(story)
    return pdf_path
