# PDF2Accounting

Ứng dụng Windows hỗ trợ đọc hóa đơn PDF trong ZIP, chuẩn hóa dữ liệu và điều khiển phần mềm kế toán qua kịch bản JSON có thể chỉnh sửa.

> **Trạng thái tích hợp SmartPro:** framework và kịch bản mẫu đã có. Selector, thứ tự trường, thao tác lưới hàng hóa và xác nhận lưu cần được hiệu chỉnh trên đúng phiên bản SmartPro tại máy đích. Không bật chạy thật trước khi kiểm thử.

## Tính năng

- Chọn ZIP, giải nén an toàn các PDF (chặn Zip Slip, giới hạn số lượng/kích thước).
- Đọc text PDF bằng PyMuPDF; PDF scan được đánh dấu để bổ sung OCR ở phiên bản sau.
- Trích xuất thông tin hóa đơn cơ bản và bảng hàng hóa theo cấu trúc văn bản.
- Xem trước dữ liệu JSON, trạng thái kiểm tra, cảnh báo.
- Workflow JSON: click, nhập text, phím, chờ, xác minh text, chụp ảnh; selector theo AutomationId/Name/ControlType/ClassName.
- Placeholder dữ liệu như `${invoice.invoice_number}` và lặp dòng hàng qua `each`.
- Dry-run mặc định; chạy thật phải bật rõ ràng.
- Log theo từng file, không tự retry thao tác lưu để tránh tạo chứng từ trùng.

## Yêu cầu

- Windows 10/11.
- Python 3.11 hoặc 3.12 (khuyến nghị 3.12).
- SmartPro đã cài đặt và người dùng đã đăng nhập.
- Nên chạy ứng dụng PDF2Accounting với cùng mức quyền (thường) với SmartPro. Không chạy nâng quyền nếu không cần thiết.

## Cài đặt

```powershell
cd PDF2Accounting
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

## Cách sử dụng

1. Mở SmartPro và đăng nhập thủ công.
2. Trong PDF2Accounting, chọn file ZIP.
3. Nhấn **Đọc ZIP**. Chương trình trích xuất và phân tích PDF.
4. Chọn hóa đơn để xem JSON và kiểm tra cảnh báo.
5. Chọn scenario `scenarios/smartpro_entry.json`.
6. Chạy **Mô phỏng (dry-run)** để xem thứ tự hành động.
7. Khảo sát control bằng nút **Quét control SmartPro** hoặc chạy:

```powershell
python tools_dump_controls.py
```

8. Sửa selector trong `config/smartpro_selectors.json` và workflow trong `scenarios/smartpro_entry.json`.
9. Chỉ sau khi đã kiểm tra từng trường và thử với dữ liệu test, bật **Cho phép thao tác thật** và chạy một hóa đơn test.

## Workflow JSON

Các action được hỗ trợ:

- `wait`: chờ số giây.
- `focus_window`: focus cửa sổ theo `window_title_re`.
- `click`: click control theo selector.
- `set_text`: đặt text vào control.
- `type_text`: gõ text vào control.
- `press`: gửi phím như `ENTER`, `TAB`, `F12`, `ESC`.
- `verify_text`: xác minh nội dung control.
- `screenshot`: chụp màn hình.
- `log`: ghi thông tin.
- `each`: lặp một nhóm action trên `invoice.items`, biến vòng lặp là `item`.

Selector có thể dùng `automation_id`, `name`, `control_type`, `class_name`. Nếu selector không duy nhất hoặc không tìm thấy, workflow dừng an toàn.

Ví dụ placeholder:
- `${invoice.invoice_number}`
- `${invoice.invoice_date}`
- `${item.name}`
- `${item.quantity}`

**Lưu ý:** workflow mẫu cố ý chưa chứa thao tác lưu tự động. Sau khi xác định đúng nút/phím lưu và cách kiểm tra kết quả, người vận hành mới bổ sung action tương ứng.

## Khảo sát SmartPro

```powershell
python tools_dump_controls.py
```

Lệnh tạo `data/smartpro_controls.json`. File này có thể chứa tên control và nội dung hiển thị trong phần mềm; hãy xem lại trước khi chia sẻ.

Nếu UIA không đọc được bảng nhập liệu, thử backend `win32` bằng cách sửa `backend` trong `config/settings.json` hoặc bổ sung adapter phù hợp. Một số control grid tùy biến không expose đầy đủ accessibility tree.

## Git

```powershell
git init
git add .
git commit -m "Initial PDF2Accounting project"
git branch -M main
git remote add origin https://github.com/YOUR_ACCOUNT/PDF2Accounting.git
git push -u origin main
```

## Cấu trúc

```text
PDF2Accounting/
├── main.py
├── requirements.txt
├── config/
│   ├── settings.json
│   └── smartpro_selectors.json
├── scenarios/
│   └── smartpro_entry.json
├── pdf2accounting/
│   ├── core/
│   ├── automation/
│   └── ui/
├── tests/
├── data/
└── logs/
```

## An toàn và giới hạn

- Không ghi trực tiếp vào database SmartPro.
- Không tự tạo mã khách hàng hoặc tự suy đoán tài khoản kế toán.
- Không coi việc gửi phím F12 là bằng chứng đã lưu. Cần một bước xác minh độc lập.
- Không tự retry sau action lưu nếu chưa rõ chứng từ đã được tạo hay chưa.
- Bộ parser hiện là parser nền cho PDF có text layer; mỗi mẫu hóa đơn cần kiểm thử. PDF scan cần OCR bổ sung.
- Chiết khấu, làm tròn, nhiều mức thuế, phí và hóa đơn điều chỉnh cần quy tắc nghiệp vụ riêng.
Windows desktop starter project for reading invoice PDFs from ZIP files and automating SmartPro through editable JSON scenarios.

The initial source bundle is provided as `PDF2Accounting-source.zip`. Extract it to work with the full project. SmartPro selectors and the save workflow still require calibration on the target installation; dry-run is the safe default.
