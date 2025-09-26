from fastapi import FastAPI, UploadFile, File, Form, Request, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from app import converters
from docx import Document
from openpyxl import load_workbook
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
import tempfile
import os

app = FastAPI()

# Paths
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "app" / "static"
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
OUTPUT_DIR = BASE_DIR / "app" / "output"

STATIC_DIR.mkdir(exist_ok=True)
TEMPLATES_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


# ---------------------- Image Conversion ---------------------- #
@app.post("/convert-images")
async def convert_images(
    files: list[UploadFile] = File(...),
    filename: str = Form(None)
):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    output_filename = filename.strip() + ".pdf" if filename else "images_converted.pdf"
    output_file = OUTPUT_DIR / output_filename

    image_list = []
    for file in files:
        try:
            ext = os.path.splitext(file.filename)[1].lower()
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as temp_file:
                temp_file.write(await file.read())
                temp_path = temp_file.name

            # Try to open any valid image format
            img = Image.open(temp_path).convert("RGB")
            image_list.append(img)

        except UnidentifiedImageError:
            # Skip files that are not valid images
            continue
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)  # Clean up temp file

    if not image_list:
        raise HTTPException(status_code=400, detail="No valid image files")

    # Save all images into a single PDF
    image_list[0].save(output_file, save_all=True, append_images=image_list[1:])
    return FileResponse(output_file, filename=output_filename)


# ---------------------- Office Conversion ---------------------- #
@app.post("/convert-office")
async def convert_office(
    files: list[UploadFile] = File(...),
    filename: str = Form(None)
):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    output_filename = filename.strip() + ".pdf" if filename else "office_converted.pdf"
    output_file = OUTPUT_DIR / output_filename

    # Create PDF with reportlab
    c = canvas.Canvas(str(output_file), pagesize=A4)
    width, height = A4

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
                ["\t".join([str(cell.value) if cell.value is not None else "" for cell in row]) for row in sheet.iter_rows()]
            )

        os.unlink(temp_path)  # clean temp file

        if text:
            lines = text.split("\n")
            y = height - 50
            for line in lines:
                if y < 50:
                    c.showPage()
                    y = height - 50
                c.drawString(50, y, line)
                y -= 15
            c.showPage()  # new page for next file

    c.save()
    return FileResponse(output_file, filename=output_filename)
