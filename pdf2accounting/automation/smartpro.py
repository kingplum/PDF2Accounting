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
            if not window.is_visible():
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


def _scan_with_pywinauto(window):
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


def _scan_with_win32gui(hwnd):
    """
    Fallback to the native Win32 child-window enumeration API.

    Some SmartPro/WinForms builds expose child HWNDs through EnumChildWindows
    even when pywinauto's descendants() returns an empty list.
    """
    import win32gui

    handles = []

    def collect(child_hwnd, _):
        handles.append(child_hwnd)
        return True

    win32gui.EnumChildWindows(hwnd, collect, None)
    controls = []
    for child_hwnd in handles:
        try:
            left, top, right, bottom = win32gui.GetWindowRect(child_hwnd)
            try:
                control_id = win32gui.GetDlgCtrlID(child_hwnd)
            except Exception:
                control_id = None
            controls.append({
                "name": win32gui.GetWindowText(child_hwnd) or "",
                "control_id": control_id,
                "handle": child_hwnd,
                "class_name": win32gui.GetClassName(child_hwnd),
                "text": win32gui.GetWindowText(child_hwnd) or "",
                "visible": bool(win32gui.IsWindowVisible(child_hwnd)),
                "enabled": bool(win32gui.IsWindowEnabled(child_hwnd)),
                "rectangle": {
                    "left": left, "top": top,
                    "right": right, "bottom": bottom,
                },
            })
        except Exception:
            continue
    return controls


def scan_entry_controls(connection):
    """Scan dialog controls, using native Win32 enumeration if needed."""
    window = connection["window"]
    controls = _scan_with_pywinauto(window)
    method = "pywinauto"

    if not controls:
        controls = _scan_with_win32gui(connection["handle"])
        method = "win32gui_fallback"

    # Keep the method in the returned metadata so an empty scan is diagnosable.
    return {
        "method": method,
        "count": len(controls),
        "controls": controls,
    }
