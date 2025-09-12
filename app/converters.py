from PIL import Image
from pypdf import PdfWriter
from docx import Document
from openpyxl import load_workbook
import tempfile
import os


async def convert_images_to_pdf(files, output_path):
    """Convert multiple images to single PDF"""
    image_list = []
    for file in files:
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in [".jpg", ".jpeg", ".png"]:
            continue

        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as temp_file:
            temp_file.write(await file.read())
            temp_path = temp_file.name

        img = Image.open(temp_path).convert("RGB")
        image_list.append(img)

    if image_list:
        image_list[0].save(output_path, save_all=True, append_images=image_list[1:])


async def convert_office_to_pdf(files, output_path):
    """Convert multiple DOCX/XLSX to single PDF"""
    pdf_writer = PdfWriter()

    for file in files:
        ext = os.path.splitext(file.filename)[1].lower()

        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as temp_file:
            temp_file.write(await file.read())
            temp_path = temp_file.name

        text = ""
        if ext == ".docx":
            doc = Document(temp_path)
            text = "\n".join([p.text for p in doc.paragraphs])

        elif ext == ".xlsx":
            wb = load_workbook(temp_path)
            sheet = wb.active
            text = "\n".join(
                ["\t".join([str(cell.value) for cell in row]) for row in sheet.iter_rows()]
            )

        if text:
            page = pdf_writer.add_blank_page(width=595, height=842)
            page.insert_textbox((50, 750), text, font_size=10)

    with open(output_path, "wb") as f:
        pdf_writer.write(f)
