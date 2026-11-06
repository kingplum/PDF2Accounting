import json, re, time
from pathlib import Path
from pywinauto.keyboard import send_keys
from .selectors import SelectorStore
from .smartpro import find_entry_dialog

class WorkflowError(RuntimeError):
    pass

class WorkflowRunner:
    def __init__(self, scenario_path, selector_path="config/smartpro_selectors.json",
                 dry_run=True, log_callback=None, stop_event=None):
        self.scenario = json.loads(Path(scenario_path).read_text(encoding="utf-8"))
        self.selectors = SelectorStore(selector_path)
        self.dry_run = dry_run
        self.log = log_callback or print
        self.stop_event = stop_event
        self.window = None
        self.connection = None

    def _check_stop(self):
        if self.stop_event and self.stop_event.is_set():
            raise WorkflowError("Đã yêu cầu dừng workflow")

    def _resolve(self, value, context):
        if not isinstance(value, str):
            return value
        def repl(match):
            path = match.group(1).split(".")
            obj = context
            for part in path:
                obj = obj[int(part)] if isinstance(obj, list) else obj[part]
            return "" if obj is None else str(obj)
        return re.sub(r"\$\{([^}]+)\}", repl, value)

    def _control(self, target):
        selector = self.selectors.get(target)
        if self.window is None:
            raise WorkflowError("Chưa kết nối cửa sổ")
        matches = self.window.descendants(**selector)
        if len(matches) != 1:
            raise WorkflowError(f"Selector '{target}' trả về {len(matches)} control; yêu cầu đúng 1.")
        return matches[0]

    def run(self, invoice):
        context = {"invoice": invoice}
        self._execute(self.scenario.get("actions", []), context)

    def _execute(self, actions, context):
        for step in actions:
            self._check_stop()
            action = step["action"]
            if action == "each":
                path = step.get("items", "invoice.items").split(".")
                values = context
                for part in path:
                    values = values[part]
                for index, item in enumerate(values):
                    child = dict(context)
                    child["item"] = item
                    child["item_index"] = index
                    self._execute(step.get("actions", []), child)
                continue

            if action == "log":
                self.log(self._resolve(step.get("message", ""), context))
            elif action == "wait":
                time.sleep(float(step.get("seconds", 1)))
            elif action == "focus_window":
                if self.dry_run:
                    self.log("[DRY] focus_window (SmartPro PID sẽ được phát hiện khi chạy thật)")
                else:
                    self.connection = find_entry_dialog()
                    self.window = self.connection["window"]
                    self.window.set_focus()
                    self.log(
                        f"Đã focus {self.connection['title']} "
                        f"(PID={self.connection['pid']}, HWND={self.connection['handle']})"
                    )
            elif action in ("click", "set_text", "type_text", "verify_text"):
                target = step["target"]
                value = self._resolve(step.get("value", ""), context)
                if self.dry_run:
                    self.log(f"[DRY] {action} {target} {value}")
                    continue
                control = self._control(target)
                if action == "click":
                    control.click_input()
                elif action == "set_text":
                    try:
                        control.set_edit_text(value)
                    except Exception:
                        control.click_input()
                        control.type_keys("^a")
                        control.type_keys(value, with_spaces=True)
                elif action == "type_text":
                    control.click_input()
                    control.type_keys(value, with_spaces=True)
                elif action == "verify_text":
                    actual = control.window_text()
                    if value not in actual:
                        raise WorkflowError(f"Xác minh thất bại tại {target}: {actual!r}")
            elif action == "press":
                key = step["key"]
                self.log(f"[{'DRY' if self.dry_run else 'LIVE'}] press {key}")
                if not self.dry_run:
                    send_keys("{" + key.upper() + "}")
            elif action == "screenshot":
                name = self._resolve(step.get("name", "capture"), context)
                path = Path("screenshots")
                path.mkdir(exist_ok=True)
                filename = path / (re.sub(r"[^A-Za-z0-9_.-]", "_", name) + ".png")
                self.log(f"Screenshot: {filename}")
                if not self.dry_run:
                    from pyautogui import screenshot
                    screenshot().save(filename)
            else:
                raise WorkflowError(f"Action không hỗ trợ: {action}")
