
import pymupdf
import pytesseract

from PIL import Image
from pathlib import Path
from io import BytesIO


PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Tesseract installation path on Windows
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


def read_pdf(pdf_path):
    """Extract text from normal and scanned PDF pages."""

    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    extracted_pages = []

    with pymupdf.open(pdf_path) as document:

        for page_number, page in enumerate(document, start=1):

            # First, try normal PDF text extraction
            text = page.get_text("text").strip()
            extraction_method = "PyMuPDF"

            # If no selectable text exists, use OCR
            if not text:

                print(f"Page {page_number}: Scanned page detected. Running OCR...")

                pixmap = page.get_pixmap(
                    matrix=pymupdf.Matrix(2, 2),
                    alpha=False
                )

                image_bytes = pixmap.tobytes("png")
                image = Image.open(BytesIO(image_bytes))

                text = pytesseract.image_to_string(
                    image,
                    lang="eng"
                ).strip()

                extraction_method = "Tesseract OCR"

            extracted_pages.append({
                "page": page_number,
                "text": text,
                "method": extraction_method
            })

    return extracted_pages


def create_test_pdf():
    """Create a fictional hospital bill for testing."""

    test_folder = PROJECT_ROOT / "data" / "test_cases"
    test_folder.mkdir(parents=True, exist_ok=True)

    pdf_path = test_folder / "sample_claim.pdf"

    document = pymupdf.open()
    page = document.new_page()

    page.insert_text(
        (72, 72),
        "CLAIMSHIELD - SAMPLE HOSPITAL BILL\n"
        "Patient: Rahul Sharma\n"
        "Hospital: Demo City Hospital\n"
        "Treatment: Hospitalisation\n"
        "Total Bill: INR 100000\n"
        "Admission Date: 2026-10-20\n"
        "Discharge Date: 2026-10-24",
        fontsize=12
    )

    document.save(pdf_path)
    document.close()

    return pdf_path


def create_scanned_test_pdf():
    """Create a PDF containing an image-based hospital bill."""

    from PIL import Image, ImageDraw, ImageFont

    test_folder = PROJECT_ROOT / "data" / "test_cases"
    test_folder.mkdir(parents=True, exist_ok=True)

    image_path = test_folder / "scanned_bill.png"
    pdf_path = test_folder / "scanned_bill.pdf"

    image = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(image)

    font_path = r"C:\Windows\Fonts\arial.ttf"
    font = ImageFont.truetype(font_path, 38)

    lines = [
        "CLAIMSHIELD - SCANNED HOSPITAL BILL",
        "",
        "Patient: Demo Patient",
        "Hospital: Demo City Hospital",
        "Treatment: Hospitalisation",
        "Total Bill: INR 150000",
        "Admission Date: 2026-10-20",
        "Discharge Date: 2026-10-24"
    ]

    y = 150

    for line in lines:
        draw.text((100, y), line, fill="black", font=font)
        y += 90

    image.save(image_path)

    document = pymupdf.open()
    page = document.new_page(width=595, height=842)

    page.insert_image(
        page.rect,
        filename=str(image_path)
    )

    document.save(pdf_path)
    document.close()

    return pdf_path




if __name__ == "__main__":

    print("\nTEST 1: Normal PDF")

    normal_pdf = create_test_pdf()
    normal_pages = read_pdf(normal_pdf)

    for page in normal_pages:
        print(f"\nPage: {page['page']}")
        print(f"Method: {page['method']}")
        print(page["text"])

    print("\nTEST 2: Scanned PDF")

    scanned_pdf = create_scanned_test_pdf()
    scanned_pages = read_pdf(scanned_pdf)

    for page in scanned_pages:
        print(f"\nPage: {page['page']}")
        print(f"Method: {page['method']}")
        print(page["text"])

    print("\nDOCUMENT READER TESTS COMPLETED!")
