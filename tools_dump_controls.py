import json
from pathlib import Path
from pywinauto import Desktop

matches = []
for window in Desktop(backend="uia").windows():
    try:
        title = window.window_text()
        if "smart" not in title.lower():
            continue
        for control in window.descendants():
            try:
                info = control.element_info
                matches.append({
                    "window": title,
                    "name": info.name,
                    "automation_id": info.automation_id,
                    "control_type": info.control_type,
                    "class_name": info.class_name,
                    "rectangle": str(info.rectangle),
                    "visible": control.is_visible(),
                    "enabled": control.is_enabled()
                })
            except Exception:
                pass
    except Exception:
        pass

Path("data").mkdir(exist_ok=True)
Path("data/smartpro_controls.json").write_text(
    json.dumps(matches, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(f"Đã ghi {len(matches)} control vào data/smartpro_controls.json")
