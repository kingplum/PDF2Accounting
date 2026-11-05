from pathlib import Path
from .zip_manager import extract_pdfs
from .pdf_reader import read_pdf
from .parser import parse_invoice
from .validator import validate_invoice

def process_zip(zip_path, work_dir):
    pdf_dir = Path(work_dir) / "extracted"
    paths = extract_pdfs(zip_path, pdf_dir)
    results = []
    for path in paths:
        try:
            data = read_pdf(path)
            invoice = parse_invoice(data)
            check = validate_invoice(invoice)
            invoice["validation"] = check
            results.append(invoice)
        except Exception as exc:
            results.append({
                "source_file": Path(path).name,
                "validation": {"valid": False, "errors": [str(exc)], "warnings": []}
            })
    return results
