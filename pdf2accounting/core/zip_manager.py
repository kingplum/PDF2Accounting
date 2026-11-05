from pathlib import Path, PurePosixPath
import zipfile

def extract_pdfs(zip_path, output_dir, max_files=1000, max_bytes=1_073_741_824):
    output = Path(output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    extracted, total = [], 0
    with zipfile.ZipFile(zip_path) as zf:
        infos = [i for i in zf.infolist() if not i.is_dir() and PurePosixPath(i.filename).suffix.lower() == ".pdf"]
        if len(infos) > max_files:
            raise ValueError(f"ZIP có {len(infos)} PDF, vượt giới hạn {max_files}")
        for info in infos:
            total += info.file_size
            if total > max_bytes:
                raise ValueError("Tổng dung lượng giải nén vượt giới hạn cấu hình")
            # Chỉ lấy basename, không dùng đường dẫn bên trong ZIP
            name = PurePosixPath(info.filename).name
            if not name or name in {".", ".."}:
                continue
            target = output / name
            if target.exists():
                target = output / f"{target.stem}_{len(extracted)+1}{target.suffix}"
            with zf.open(info) as src, target.open("wb") as dst:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    dst.write(chunk)
            extracted.append(str(target))
    return extracted
