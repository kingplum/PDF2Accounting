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

    # Parse common Vietnamese invoice table rows. Unsupported layouts remain warnings.
    row_re = re.compile(
        r"^\s*(\d+)\s+Hàng.*?\s+(.+?)\s+(\S+)\s+(\d+)\s+([\d.]+)\s+(?:[\d.]+\s+)?(\d{1,2}%)\s+([\d.]+)\s*$",
        re.I
    )
    raw_lines = []
    items = []
    for line_index, line in enumerate(lines):
        m = row_re.match(line)
        if not m:
            continue
        idx, name, unit, qty, unit_price, tax_rate, amount = m.groups()
        description_parts = [name.strip()]
        for continuation in lines[line_index + 1:]:
            if row_re.match(continuation):
                break
            stripped = continuation.strip()
            if not stripped:
                if description_parts:
                    continue
            elif re.search(r"^(Thuế suất|Tổng tiền)", stripped, re.I):
                break
            elif len(description_parts) < 4:
                cleaned = re.sub(r"^hóa,?\s*dịch\s*", "", stripped, flags=re.I)
                cleaned = re.sub(r"^vụ\s*", "", cleaned, flags=re.I)
                cleaned = cleaned.strip()
                if cleaned:
                    description_parts.append(cleaned)
        items.append({
            "line_number": int(idx),
            "name": " ".join(description_parts),
            "unit": unit.strip(),
            "quantity": int(qty),
            "unit_price": _money(unit_price),
            "vat_rate": tax_rate,
            "amount": _money(amount)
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
