from pathlib import Path
import json

class SelectorStore:
    def __init__(self, path="config/smartpro_selectors.json"):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text(encoding="utf-8"))

    def get(self, key):
        selector = self.data.get("controls", {}).get(key)
        if not selector:
            raise KeyError(f"Chưa cấu hình selector: {key}")
        if not any(selector.values()):
            raise ValueError(f"Selector {key} đang trống")
        return selector
