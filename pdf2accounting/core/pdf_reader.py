from pathlib import Path
import fitz

def read_pdf(pdf_path):
    path = Path(pdf_path)
    doc = fitz.open(path)
    pages = []
    for index, page in enumerate(doc, start=1):
        text = page.get_text("text", sort=True)
        pages.append({"page": index, "text": text})
    full_text = "\n".join(p["text"] for p in pages)
    return {
        "filename": path.name,
        "path": str(path.resolve()),
        "page_count": len(doc),
        "has_text_layer": bool(full_text.strip()),
        "pages": pages,
        "full_text": full_text
    }
