import re
from decimal import Decimal, InvalidOperation

def _first(patterns, text, flags=re.I):
    for pattern in patterns:
        m = re.search(pattern, text, flags)
        if m:
            return m.group(1).strip()
    return ""

def _money(value):
    if value is None:
        return None
    cleaned = re.sub(r"[^\d,.-]", "", value).replace(".", "").replace(",", ".")
    try:
        return str(Decimal(cleaned))
    except (InvalidOperation, ValueError):
        return None

def parse_invoice(pdf_data):
    text = pdf_data["full_text"]
    invoice_number = _first([r"\bSố\s*:\s*([A-Z0-9/-]+)"], text)
    series = _first([r"Ký\s*hiệu\s*:\s*([A-Z0-9]+)"], text)
    dm = re.search(r"Ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", text, re.I)
    date = f"{int(dm.group(1)):02d}/{int(dm.group(2)):02d}/{dm.group(3)}" if dm else _first(
        [r"Ngày\s*[: ]\s*(\d{2}/\d{2}/\d{4})"], text
    )
    seller_tax = _first([r"Tên người bán:.*?\nMã số thuế:\s*([0-9-]+)"], text)
    buyer_tax = _first([r"Tên người mua:.*?\n(?:Họ tên người mua hàng:.*?\n)?Mã số thuế:\s*([0-9-]+)"], text)
    seller_name = _first([r"Tên người bán:\s*(.+)"], text)
    buyer_name = _first([r"Tên người mua:\s*(.+)"], text)

    lines = text.splitlines()
    def last_amount_after(label):
        for line in lines:
            if re.search(label, line, re.I):
                nums = re.findall(r"(?<!\d)(\d{1,3}(?:\.\d{3})+|\d+)(?!\d)", line)
                if nums:
                    return nums[-1]
        return None

    subtotal = last_amount_after(r"Tổng tiền chưa thuế")
    discount = last_amount_after(r"Tổng tiền chiết khấu")
    total = last_amount_after(r"Tổng tiền thanh toán")
    vat = None
    # Typical VAT summary row: rate, taxable amount, tax amount.
    for line in lines:
        if re.search(r"\b\d{1,2}%", line) and not re.search(r"^\s*\d+\s+Hàng", line, re.I):
            nums = re.findall(r"\d{1,3}(?:\.\d{3})+", line)
            if len(nums) >= 2:
                vat = nums[-1]
                break
    if not vat:
        for idx, line in enumerate(lines):
            if "Tổng tiền thuế" in line and idx + 1 < len(lines):
                nums = re.findall(r"\d{1,3}(?:\.\d{3})+", lines[idx + 1])
                if nums:
                    vat = nums[-1]
                    break

    # Parse table rows on EVERY PDF page. Some invoices continue their item
    # table on page 2+; never restrict extraction to doc[0].
    items = []
    pdf_path = pdf_data.get("path")
    if pdf_path:
        import fitz

        with fitz.open(pdf_path) as doc:
            for page_index, page in enumerate(doc):
                words = page.get_text("words", sort=True)
                if not words:
                    continue

                # Find the table header to avoid mistaking unrelated page numbers
                # or numbered paragraphs for invoice row anchors.
                stt_words = [w for w in words if str(w[4]).strip().upper() == "STT"]
                header_bottom = min((float(w[3]) for w in stt_words), default=0.0)
                anchors = sorted(
                    [(float(w[1]), str(w[4])) for w in words
                     if float(w[0]) < 45
                     and float(w[1]) > header_bottom
                     and re.fullmatch(r"\\d{1,2}", str(w[4]))],
                    key=lambda x: x[0]
                )

                for pos, (y_start, row_no) in enumerate(anchors):
                    y_end = anchors[pos + 1][0] if pos + 1 < len(anchors) else float(page.rect.height)
                    row_words = [w for w in words if y_start - 2 <= float(w[1]) < y_end - 1]

                    def col_text(xmin, xmax):
                        selected = [w for w in row_words if xmin <= (float(w[0]) + float(w[2])) / 2 < xmax]
                        selected.sort(key=lambda w: (round(float(w[1]) / 3), float(w[0])))
                        return " ".join(str(w[4]) for w in selected).strip()

                    nature = col_text(48, 155)
                    name = col_text(175, 260)
                    unit = col_text(260, 315)
                    quantity = col_text(315, 352)
                    unit_price = col_text(352, 410)
                    discount_cell = col_text(410, 450)
                    tax_rate = col_text(450, 500)
                    amount = col_text(500, 580)

                    def first_number(value):
                        match = re.search(r"\\d[\\d.]*", value or "")
                        return match.group(0) if match else None

                    q = first_number(quantity)
                    price = first_number(unit_price)
                    amt = first_number(amount)
                    tax = re.search(r"\\d{1,2}%", tax_rate)
                    row_type = "product"
                    if re.search(r"chiết\\s*khấu", nature, re.I):
                        row_type = "discount"
                    elif re.search(r"ghi\\s*chú|diễn\\s*giải", nature, re.I):
                        row_type = "note"
                    elif re.search(r"khuyến\\s*mại", nature, re.I):
                        row_type = "promotion"

                    items.append({
                        "line_number": int(row_no),
                        "page_number": page_index + 1,
                        "row_type": row_type,
                        "nature": nature,
                        "name": name,
                        "unit": unit,
                        "quantity": int(q.replace(".", "")) if q else 0,
                        "unit_price": _money(price),
                        "discount_amount": _money(first_number(discount_cell)),
                        "vat_rate": tax.group(0) if tax else "",
                        "amount": _money(amt)
                    })
    warnings = []
    if not pdf_data.get("has_text_layer"):
        warnings.append("PDF không có lớp text; cần OCR.")
    if not seller_tax:
        warnings.append("Chưa nhận diện được MST người bán.")
    if not buyer_tax:
        warnings.append("Chưa nhận diện được MST người mua.")
    if not total:
        warnings.append("Chưa nhận diện được tổng thanh toán.")
    if not items:
        warnings.append("Chưa parse được bảng hàng hóa; cần cấu hình parser theo mẫu hóa đơn.")
    elif len(items) < 1:
        warnings.append("Không có dòng hàng hóa.")

    return {
        "source_file": pdf_data["filename"],
        "invoice_series": series,
        "invoice_number": invoice_number,
        "invoice_date": date,
        "document_number": "",
        "seller_name": seller_name,
        "seller_tax_code": seller_tax,
        "buyer_name": buyer_name,
        "buyer_tax_code": buyer_tax,
        "subtotal": _money(subtotal),
        "vat_amount": _money(vat),
        "discount": _money(discount),
        "total": _money(total),
        "items": items,
        "warnings": warnings,
        "raw_text": text
    }
