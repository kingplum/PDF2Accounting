import json, threading
from pathlib import Path
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QLineEdit, QFileDialog, QTableWidget, QTableWidgetItem, QTextEdit,
    QCheckBox, QMessageBox, QSplitter, QComboBox
)
from PySide6.QtCore import Qt, QObject, Signal
from ..core.pipeline import process_zip
from ..automation.smartpro import find_entry_dialog, scan_entry_controls

class Signals(QObject):
    log = Signal(str)
    finished = Signal()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF2Accounting")
        self.resize(1150, 760)
        self.zip_path = ""
        self.invoices = []
        self.stop_event = threading.Event()
        self.smartpro_connection = None
        self.signals = Signals()
        self.signals.log.connect(self.append_log)
        self.signals.finished.connect(self.on_finished)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)

        top = QHBoxLayout()
        self.zip_edit = QLineEdit()
        self.zip_edit.setPlaceholderText("Chọn file ZIP chứa hóa đơn PDF")
        browse = QPushButton("Chọn ZIP")
        browse.clicked.connect(self.browse_zip)
        process = QPushButton("Đọc ZIP")
        process.clicked.connect(self.load_zip)
        top.addWidget(self.zip_edit, 1); top.addWidget(browse); top.addWidget(process)
        layout.addLayout(top)

        split = QSplitter(Qt.Horizontal)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["PDF", "Số HĐ", "Ngày HĐ", "Tổng thanh toán", "Kiểm tra"])
        self.table.cellClicked.connect(self.show_invoice)
        self.preview = QTextEdit(); self.preview.setReadOnly(True)
        split.addWidget(self.table); split.addWidget(self.preview)
        split.setSizes([570, 570])
        layout.addWidget(split, 1)

        controls = QHBoxLayout()
        self.scenario = QLineEdit("scenarios/smartpro_entry.json")
        scenario_btn = QPushButton("Chọn kịch bản")
        scenario_btn.clicked.connect(self.browse_scenario)
        self.dry = QCheckBox("Mô phỏng (không thao tác SmartPro)")
        self.dry.setChecked(True)
        self.live = QCheckBox("Cho phép thao tác thật")
        self.live.setChecked(False)
        run = QPushButton("Chạy hóa đơn đang chọn")
        run.clicked.connect(self.run_selected)
        scan = QPushButton("Kết nối / quét SmartPro")
        scan.clicked.connect(self.scan_controls)
        controls.addWidget(QLabel("Scenario:")); controls.addWidget(self.scenario, 1)
        controls.addWidget(scenario_btn); controls.addWidget(self.dry)
        controls.addWidget(self.live); controls.addWidget(run); controls.addWidget(scan)
        layout.addLayout(controls)

        self.log = QTextEdit(); self.log.setReadOnly(True); self.log.setMaximumHeight(150)
        layout.addWidget(QLabel("Nhật ký"))
        layout.addWidget(self.log)
        self.statusBar().showMessage("Sẵn sàng. Chế độ mặc định là mô phỏng.")
        self.append_log("Ứng dụng sẵn sàng. SmartPro chỉ được dò khi bạn bấm Kết nối / quét SmartPro.")

    def append_log(self, msg):
        self.log.append(msg)

    def detect_smartpro_on_startup(self):
        """Discover the current SmartPro PID when the app starts."""
        try:
            self.smartpro_connection = find_entry_dialog()
            info = self.smartpro_connection
            self.append_log(
                f"Đã nhận diện SmartPro: {info['title']} | PID={info['pid']} "
                f"| HWND={info['handle']}. PID/handle được lấy mới mỗi lần chạy."
            )
            self.statusBar().showMessage(f"Đã kết nối SmartPro (PID {info['pid']})")
        except Exception as exc:
            self.smartpro_connection = None
            self.append_log(f"SmartPro chưa sẵn sàng: {exc}")

    def browse_zip(self):
        options = QFileDialog.Option.DontUseNativeDialog
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn ZIP", "", "ZIP (*.zip)", options=options
        )
        if path:
            self.zip_path = path; self.zip_edit.setText(path)

    def browse_scenario(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn scenario", "scenarios", "JSON (*.json)")
        if path: self.scenario.setText(path)

    def load_zip(self):
        path = self.zip_edit.text().strip()
        if not path:
            QMessageBox.warning(self, "Thiếu ZIP", "Hãy chọn file ZIP trước.")
            return
        try:
            self.invoices = process_zip(path, "data")
            self.table.setRowCount(len(self.invoices))
            for r, inv in enumerate(self.invoices):
                vals = [
                    inv.get("source_file", ""),
                    inv.get("invoice_number", ""),
                    inv.get("invoice_date", ""),
                    inv.get("total", ""),
                    "Hợp lệ" if inv.get("validation", {}).get("valid") else "Cần kiểm tra"
                ]
                for c, val in enumerate(vals):
                    self.table.setItem(r, c, QTableWidgetItem(str(val)))
            Path("data/invoices.json").write_text(
                json.dumps(self.invoices, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            self.append_log(f"Đã đọc {len(self.invoices)} PDF. JSON: data/invoices.json")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi đọc ZIP", str(exc))

    def show_invoice(self, row, column):
        if 0 <= row < len(self.invoices):
            self.preview.setPlainText(json.dumps(self.invoices[row], ensure_ascii=False, indent=2))

    def run_selected(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.invoices):
            QMessageBox.warning(self, "Chưa chọn", "Chọn một hóa đơn trong danh sách.")
            return
        inv = self.invoices[row]
        if not inv.get("validation", {}).get("valid"):
            QMessageBox.warning(self, "Dữ liệu chưa hợp lệ", "Hãy kiểm tra lỗi bắt buộc trước khi chạy.")
            return
        dry_run = self.dry.isChecked() or not self.live.isChecked()
        if not dry_run:
            answer = QMessageBox.warning(
                self, "Xác nhận thao tác thật",
                "Chương trình sẽ điều khiển SmartPro. Scenario phải được kiểm thử và có thể làm thay đổi dữ liệu kế toán. Tiếp tục?",
                QMessageBox.Yes | QMessageBox.No
            )
            if answer != QMessageBox.Yes: return
        scenario = self.scenario.text().strip()
        try:
            from ..automation.runner import WorkflowRunner
            runner = WorkflowRunner(
                scenario, dry_run=dry_run,
                log_callback=self.signals.log.emit,
                stop_event=self.stop_event
            )
            runner.run(inv)
        except Exception as exc:
            self.append_log(f"WORKFLOW ERROR: {exc}")

    def scan_controls(self):
        try:
            # Re-discover every time: SmartPro may have been restarted or the
            # entry dialog may have been reopened with a different PID/HWND.
            self.smartpro_connection = find_entry_dialog()
            info = self.smartpro_connection
            scan_result = scan_entry_controls(info)
            found = scan_result["controls"]
            Path("data").mkdir(exist_ok=True)
            output = {
                "window": info["title"],
                "pid": info["pid"],
                "handle": info["handle"],
                "class_name": info["class_name"],
                "backend": "win32",
                "scan_method": scan_result["method"],
                "control_count": scan_result["count"],
                "controls": found,
            }
            Path("data/smartpro_controls_win32.json").write_text(
                json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self.append_log(
                f"Đã kết nối {info['title']} | PID={info['pid']} | "
                f"HWND={info['handle']} | quét được {len(found)} control "
                f"(cách quét: {scan_result['method']}). "
                "Lưu data/smartpro_controls_win32.json"
            )
            self.statusBar().showMessage(f"SmartPro đã kết nối (PID {info['pid']})")
        except Exception as exc:
            self.smartpro_connection = None
            QMessageBox.warning(self, "Không kết nối được SmartPro", str(exc))
            self.append_log(f"SMARTPRO: {exc}")

    def on_finished(self):
        self.statusBar().showMessage("Hoàn tất")

def run_app():
    app = QApplication([])
    window = MainWindow()
    window.show()
    app.exec()
