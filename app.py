import io
import math
import os
import tempfile
import zipfile
from dataclasses import dataclass

import pandas as pd
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

FIRST_PAGE_STUDENTS = 28
LATER_PAGE_STUDENTS = 30
FIRST_PAGE_HDR_H = 0.6
LATER_PAGE_HDR_H = 0.25
COLLEGE_NAME = "Shri K.J.Polytechnic, Bharuch"
DEPT_NAME = "Chemical Engineering Department"


@dataclass
class SubjectInfo:
    subject: str
    subject_code: str
    faculty_name: str


def format_enrollment(enrollment):
    if pd.isna(enrollment):
        return ""
    try:
        return str(int(float(str(enrollment).strip()))).zfill(12)
    except (ValueError, TypeError):
        return str(enrollment).strip()


def load_excel(file_bytes: bytes) -> pd.DataFrame:
    df = pd.read_excel(io.BytesIO(file_bytes), sheet_name=0)
    df.columns = [str(c).strip() for c in df.columns]

    rename = {}
    for col in df.columns:
        low = col.lower().replace(" ", "").replace(".", "").replace("_", "")
        if low in ["sr", "srno", "sno", "serial", "no", "slno", "rollno"]:
            rename[col] = "Sr"
        elif low in ["enrollment", "enrollmentno", "enrollmentnumber", "enroll", "enrollno", "admissionno"]:
            rename[col] = "Enrollment"
        elif low in ["name", "studentname", "fullname", "studname"]:
            rename[col] = "Name"
        elif low in ["batch", "batchno", "batchname", "practbatch"]:
            rename[col] = "Batch"
        elif low in ["division", "div", "divisionname", "theorydiv"]:
            rename[col] = "Division"
    df.rename(columns=rename, inplace=True)

    required = {"Enrollment", "Name"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")

    if "Batch" in df.columns:
        df["Batch"] = df["Batch"].ffill()
    if "Division" in df.columns:
        df["Division"] = df["Division"].ffill()

    df["Enrollment"] = df["Enrollment"].apply(format_enrollment)
    df = df[df["Enrollment"].str.strip() != ""]
    df = df[~df["Name"].astype(str).str.strip().str.lower().isin(["nan", "none", ""])]
    df = df.reset_index(drop=True)
    df["Sr"] = range(1, len(df) + 1)
    return df


def filter_students(df: pd.DataFrame, column: str, value: str) -> pd.DataFrame:
    if column not in df.columns:
        return pd.DataFrame()
    result = df[df[column].astype(str).str.strip().str.upper() == value.strip().upper()].copy()
    result.reset_index(drop=True, inplace=True)
    result["Sr"] = range(1, len(result) + 1)
    return result


def create_muster_pdf(df: pd.DataFrame, semester: str, term: str, muster_type: str, type_value: str, subject_info: SubjectInfo, sign_option: int, output_dir: str):
    is_theory = muster_type == "theory"
    fname = f"{'Theory' if is_theory else 'Practical'}Muster_{semester}-{type_value}_{term}.pdf"
    output_path = os.path.join(output_dir, fname)

    att_cols = 30 if is_theory else 15
    title_line = f"Term: {term}     Division: {semester}-{type_value}" if is_theory else f"Term: {term}   Semester: {semester}      Batch: {type_value}"
    footer_text = f"{semester}-{type_value}"
    font_size = 7 if is_theory else 8

    data_rows = [[row["Sr"], row["Enrollment"], row["Name"]] + [""] * att_cols for _, row in df.iterrows()]
    for _ in range(3):
        data_rows.append(["", "", ""] + [""] * att_cols)

    doc = SimpleDocTemplate(
        output_path,
        pagesize=landscape(A4),
        topMargin=1.4 * inch,
        bottomMargin=0.4 * inch,
        leftMargin=0.15 * inch,
        rightMargin=0.15 * inch,
    )

    width = doc.width
    sr_w = 0.35 * inch
    if is_theory:
        enr_w = 1.0 * inch
        name_w = 2.2 * inch
        att_w = (width - sr_w - enr_w - name_w) / att_cols
    else:
        att_w = 0.35 * inch
        rem = width - sr_w - att_cols * att_w
        enr_w = rem * 0.30
        name_w = rem * 0.70

    col_widths = [sr_w, enr_w, name_w] + [att_w] * att_cols
    headers = ["Sr", "Enrollment", "Name"] + [str(i) for i in range(1, att_cols + 1)]

    total_pages = 1 if len(data_rows) <= FIRST_PAGE_STUDENTS else 1 + math.ceil((len(data_rows) - FIRST_PAGE_STUDENTS) / LATER_PAGE_STUDENTS)

    story, idx, page = [], 0, 1
    while idx < len(data_rows):
        if page > 1:
            story.append(PageBreak())
        count = min(FIRST_PAGE_STUDENTS if page == 1 else LATER_PAGE_STUDENTS, len(data_rows) - idx)
        row_h = [(FIRST_PAGE_HDR_H if page == 1 else LATER_PAGE_HDR_H) * inch] + [None] * count
        table_data = [headers] + data_rows[idx:idx + count]
        table = Table(table_data, colWidths=col_widths, rowHeights=row_h)
        table.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
            ("VALIGN", (0, 1), (-1, -1), "MIDDLE"),
            ("VALIGN", (0, 0), (-1, 0), "TOP"),
            ("ALIGN", (0, 0), (0, -1), "CENTER"),
            ("ALIGN", (3, 0), (-1, -1), "CENTER"),
            ("FONTSIZE", (0, 0), (-1, -1), font_size),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]))
        story.append(table)
        idx += count
        page += 1

    def draw_sign_block(canvas, doc_obj):
        canvas.saveState()
        lm, box_w, box_h = doc_obj.leftMargin, doc_obj.width, 0.65 * inch
        box_y = doc_obj.bottomMargin + 0.45 * inch
        mid_x = lm + box_w / 2
        canvas.line(mid_x, box_y, mid_x, box_y + box_h)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawCentredString(lm + box_w / 4, box_y + 0.12 * inch, "Faculty Signature")
        canvas.drawCentredString(lm + 3 * box_w / 4, box_y + 0.12 * inch, "HOD Signature")
        canvas.restoreState()

    def draw_header(canvas, doc_obj):
        canvas.saveState()
        style = ParagraphStyle("T", parent=getSampleStyleSheet()["Heading1"], fontSize=10, alignment=1)
        y = doc_obj.height + doc_obj.topMargin - 0.2 * inch
        for text in [COLLEGE_NAME, DEPT_NAME, title_line]:
            p = Paragraph(text, style)
            p.wrapOn(canvas, doc_obj.width, doc_obj.topMargin)
            p.drawOn(canvas, doc_obj.leftMargin, y)
            y -= 16
        y -= 9

        lw = [0.8 * inch, 3.0 * inch, 1.1 * inch, 1.5 * inch, 1.3 * inch]
        lw.append(doc_obj.width - sum(lw))
        subject_table = Table([[
            "Subject:", subject_info.subject,
            "Subject Code:", subject_info.subject_code,
            "Faculty Name:", subject_info.faculty_name,
        ]], colWidths=lw, rowHeights=[0.3 * inch])
        subject_table.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.7, colors.black),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BACKGROUND", (0, 0), (0, 0), colors.lightgrey),
            ("BACKGROUND", (2, 0), (2, 0), colors.lightgrey),
            ("BACKGROUND", (4, 0), (4, 0), colors.lightgrey),
            ("FONTNAME", (0, 0), (0, 0), "Helvetica-Bold"),
            ("FONTNAME", (2, 0), (2, 0), "Helvetica-Bold"),
            ("FONTNAME", (4, 0), (4, 0), "Helvetica-Bold"),
        ]))
        subject_table.wrapOn(canvas, doc_obj.width, 0.3 * inch)
        subject_table.drawOn(canvas, doc_obj.leftMargin, y)
        canvas.restoreState()

    def draw_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica-Bold", 10)
        fy = 0.25 * inch
        cx = doc_obj.leftMargin + doc_obj.width / 2
        tw = canvas.stringWidth(footer_text, "Helvetica-Bold", 10)
        canvas.drawString(cx - tw / 2, fy, footer_text)
        canvas.drawRightString(doc_obj.leftMargin + doc_obj.width - 0.3 * inch, fy, f"Page {canvas._pageNumber}")
        canvas.restoreState()

    def should_draw_sign():
        if sign_option == 3:
            return False
        if sign_option == 1 and not is_theory:
            return False
        return True

    def on_first_page(canvas, doc_obj):
        draw_header(canvas, doc_obj)
        draw_footer(canvas, doc_obj)
        if total_pages == 1 and should_draw_sign():
            draw_sign_block(canvas, doc_obj)

    def on_later_pages(canvas, doc_obj):
        draw_footer(canvas, doc_obj)
        if canvas._pageNumber == total_pages and should_draw_sign():
            draw_sign_block(canvas, doc_obj)

    doc.build(story, onFirstPage=on_first_page, onLaterPages=on_later_pages)
    return output_path


def build_zip(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zipf:
        for path in files:
            zipf.write(path, arcname=os.path.basename(path))
    buffer.seek(0)
    return buffer


st.set_page_config(page_title="Muster Generator", layout="wide")
st.title("Muster Generator (Windows + Android via browser)")
st.caption("Upload Excel, generate theory/practical PDFs, then download all as ZIP.")

uploaded = st.file_uploader("Upload student Excel file", type=["xlsx", "xls"])

col1, col2, col3 = st.columns(3)
semester = col1.text_input("Semester", "6")
term = col2.text_input("Term", "252")
sign_option = col3.selectbox("Sign block", [1, 2, 3], index=1, format_func=lambda x: {1: "Theory only", 2: "Both", 3: "None"}[x])

s1, s2, s3 = st.columns(3)
subject = s1.text_input("Subject name")
subject_code = s2.text_input("Subject code")
faculty_name = s3.text_input("Faculty name")

include_theory = st.checkbox("Generate theory muster", True)
include_practical = st.checkbox("Generate practical muster", True)

if uploaded:
    try:
        df = load_excel(uploaded.getvalue())
        st.success(f"Loaded {len(df)} students")

        div_options = sorted(df["Division"].dropna().astype(str).str.strip().str.upper().unique()) if "Division" in df.columns else []
        bat_options = sorted(df["Batch"].dropna().astype(str).str.strip().str.upper().unique()) if "Batch" in df.columns else []

        selected_divs = st.multiselect("Divisions (theory)", div_options, default=div_options)
        selected_bats = st.multiselect("Batches (practical)", bat_options, default=bat_options)

        if st.button("Generate musters"):
            output_files = []
            info = SubjectInfo(subject=subject, subject_code=subject_code, faculty_name=faculty_name)
            with tempfile.TemporaryDirectory() as tmpdir:
                if include_theory:
                    for div in selected_divs:
                        fdf = filter_students(df, "Division", div)
                        if not fdf.empty:
                            output_files.append(create_muster_pdf(fdf, semester, term, "theory", div, info, sign_option, tmpdir))

                if include_practical:
                    for bat in selected_bats:
                        fdf = filter_students(df, "Batch", bat)
                        if not fdf.empty:
                            output_files.append(create_muster_pdf(fdf, semester, term, "practical", bat, info, sign_option, tmpdir))

                if not output_files:
                    st.warning("No PDFs generated. Please check selected divisions/batches.")
                else:
                    zip_data = build_zip(output_files)
                    st.download_button(
                        label="Download all PDFs (ZIP)",
                        data=zip_data,
                        file_name=f"muster_{semester}_{term}.zip",
                        mime="application/zip",
                    )
                    st.success(f"Generated {len(output_files)} PDF file(s).")
    except Exception as exc:
        st.error(f"Unable to process file: {exc}")
