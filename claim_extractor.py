
import re
from pathlib import Path

try:
    from .document_reader import read_pdf
except ImportError:
    from document_reader import read_pdf


def extract_claim_details(pdf_path):

    pages = read_pdf(pdf_path)

    full_text = "\n".join(
        page["text"] for page in pages
    )

    patterns = {
        "patient_name": r"Patient:\s*(.+)",
        "hospital_name": r"Hospital:\s*(.+)",
        "treatment": r"Treatment:\s*(.+)",
        "bill_amount": r"Total Bill:\s*(?:INR|Rs\.?|₹)?\s*([\d,]+)",
        "admission_date": r"Admission Date:\s*(\d{4}-\d{2}-\d{2})",
        "discharge_date": r"Discharge Date:\s*(\d{4}-\d{2}-\d{2})"
    }

    claim_details = {}

    for field, pattern in patterns.items():

        match = re.search(
            pattern,
            full_text,
            re.IGNORECASE
        )

        if match:
            value = match.group(1).strip()

            if field == "bill_amount":
                value = int(value.replace(",", ""))

            claim_details[field] = value

        else:
            claim_details[field] = None

    claim_details["extraction_status"] = (
        "complete"
        if all(
            claim_details[field] is not None
            for field in patterns
        )
        else "incomplete"
    )

    return claim_details


if __name__ == "__main__":

    pdf_path = (
        Path(__file__).resolve().parent.parent
        / "data"
        / "test_cases"
        / "scanned_bill.pdf"
    )

    result = extract_claim_details(pdf_path)

    print("\n========== EXTRACTED CLAIM DETAILS ==========\n")

    for key, value in result.items():
        print(f"{key}: {value}")
