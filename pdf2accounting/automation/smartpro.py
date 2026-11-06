import unicodedata
from pywinauto import Desktop


TARGET_TITLE = "NHAP PHAT SINH"


def normalize_title(value):
    """Normalize Vietnamese window titles for reliable matching."""
    value = unicodedata.normalize("NFD", value or "")
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return value.replace("đ", "d").replace("Đ", "D").upper().strip()


def find_entry_dialog():
    """
    Find the currently open SmartPro 'NHẬP PHÁT SINH' dialog.

    PID and HWND are discovered at runtime; they are never persisted because
    Windows assigns new values when SmartPro is restarted.
    """
    matches = []
    for window in Desktop(backend="win32").windows():
        try:
            title = window.window_text()
            if TARGET_TITLE not in normalize_title(title):
                continue
            visible = window.is_visible()
            if not visible:
                continue
            info = window.element_info
            matches.append({
                "window": window,
                "title": title,
                "pid": info.process_id,
                "handle": window.handle,
                "class_name": info.class_name,
            })
        except Exception:
            continue

    if not matches:
        raise RuntimeError(
            "Không tìm thấy cửa sổ 'NHẬP PHÁT SINH'. "
            "Hãy mở SmartPro và mở màn hình nhập phát sinh trước."
        )
    if len(matches) > 1:
        details = ", ".join(
            f"title={item['title']!r}, pid={item['pid']}, hwnd={item['handle']}"
            for item in matches
        )
        raise RuntimeError(
            f"Tìm thấy {len(matches)} cửa sổ 'NHẬP PHÁT SINH', không thể chọn an toàn: {details}"
        )
    return matches[0]


def scan_entry_controls(connection):
    """Return a diagnostic snapshot of controls in the detected dialog."""
    window = connection["window"]
    controls = []
    for control in window.descendants():
        try:
            info = control.element_info
            rect = info.rectangle
            controls.append({
                "name": info.name or "",
                "control_id": getattr(info, "control_id", None),
                "automation_id": getattr(info, "automation_id", "") or "",
                "control_type": getattr(info, "control_type", "") or "",
                "class_name": getattr(info, "class_name", "") or "",
                "friendly_class_name": control.friendly_class_name(),
                "text": control.window_text() or "",
                "visible": control.is_visible(),
                "enabled": control.is_enabled(),
                "rectangle": {
                    "left": rect.left, "top": rect.top,
                    "right": rect.right, "bottom": rect.bottom,
                },
            })
        except Exception:
            continue
    return controls
