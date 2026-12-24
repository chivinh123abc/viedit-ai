# ViEdit AI

ViEdit AI hỗ trợ biên tập bản dịch văn học Anh–Việt và Trung–Việt. Nhóm kiểm tra xem ngữ cảnh toàn truyện có giúp mô hình xếp hạng nhan đề và lời thoại tốt hơn hay không.

[Câu hỏi nghiên cứu](docs/scope.md)

## Kiến trúc

```text
frontend  →  backend  →  ai-service
                ↓
          SQLite và tệp dự án
```

Kho chính `viedit-ai` giữ cấu hình chung, hợp đồng dữ liệu, tài liệu và kiểm thử tích hợp. Ba kho con được ghim theo commit trong [.gitmodules](.gitmodules).

| Thư mục | Kho GitHub | Trách nhiệm |
|---|---|---|
| [frontend](frontend) | viedit-frontend | Giao diện React, TypeScript và Tailwind CSS cho thư viện và biên tập |
| [backend](backend) | viedit-backend | API, đọc và xuất tệp, dự án, SQLite, lịch sử chỉnh sửa và hàng đợi |
| [ai-service](ai-service) | viedit-ai-service | Dịch nháp, ngữ cảnh, sinh ứng viên, huấn luyện, xếp hạng và đánh giá |

Ví dụ, khi người dùng chọn một lời thoại, frontend gửi mã đoạn đến backend. Backend kiểm tra quyền xử lý và yêu cầu AI service xếp hạng. Frontend hiển thị các phương án cùng dẫn chứng. Khi người dùng duyệt, backend lưu phiên bản đã chọn. Đây là luồng dự kiến cho các bước triển khai tiếp theo. Hiện kho cung cấp cấu trúc, cấu hình và kiểm thử nạp gói.

Frontend quản lý phụ thuộc qua npm. Backend và AI service quản lý phụ thuộc qua `requirements.txt`. Các URL tương đối trong `.gitmodules` liên kết bốn kho cùng tài khoản. Đẩy các commit của ba kho con trước khi đẩy kho chính.

## Cài đặt và kiểm tra trên Windows

Cài Git và Python **3.13**. Dùng PowerShell để clone từ kho chính thức. Cách này giúp Git tìm được cả ba kho con qua URL tương đối trong `.gitmodules`, kể cả khi bạn chỉ fork một kho.

```powershell
git clone --recurse-submodules https://github.com/chivinh123abc/viedit-ai.git
cd viedit-ai
git submodule status
.\setup.cmd
git check-ignore -v -- .env
git ls-files -- .env
```

Nếu đã có bản clone, bắt đầu ở thư mục gốc với `git submodule status`. Cần thấy ba dòng cho `ai-service`, `backend` và `frontend`. Dấu `-` trước SHA báo kho chưa khởi tạo, dấu `+` báo khác phiên bản đã ghim, dấu `U` báo xung đột. Với bản clone mới thiếu kho con, chạy `git submodule update --init --recursive`. Nếu đang phát triển, kiểm tra thay đổi ở từng kho trước khi chuyển phiên bản.

`setup.cmd` chạy `setup.ps1` với RemoteSigned cho tiến trình hiện tại, tạo hoặc kiểm tra `.venv`, cài gói cơ bản, sao chép `.env.example` khi thiếu `.env` và chạy kiểm thử. Trong VS Code chọn `.venv\Scripts\python.exe`. Nếu môi trường cũ dùng sai phiên bản, kiểm tra `py -3.13 --version`, đổi tên môi trường cũ để dự phòng rồi chạy lại. Tùy chọn `.\setup.cmd -WithML` cài thêm phụ thuộc Python của backend, AI service và gói kiểm thử.

Khi cài thành công, kiểm thử kết thúc bằng `OK`, `git check-ignore` chỉ ra quy tắc bỏ qua `.env` và `git ls-files -- .env` không in tên tệp. Chạy lại các bước kiểm tra cơ bản mà không cài thêm gói bằng các lệnh sau.

```powershell
git rev-parse --short HEAD
git submodule status
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Mỗi thành viên ghi SHA kho chính và ba kho con, phiên bản Python, số kiểm thử đạt hoặc lỗi đầu tiên và kết quả kiểm tra bỏ qua `.env`. Không gửi nội dung `.env` hay đường dẫn cá nhân.

### Cài lại đúng bộ phiên bản D15

Bộ phụ thuộc Python đã kiểm tra trên Windows x64 với Python 3.13 được ghi trong `requirements.lock`. Chạy các lệnh dưới đây từ thư mục gốc. Frontend dùng `frontend/package-lock.json` riêng.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q tests backend/tests
Push-Location ai-service
..\.venv\Scripts\python.exe -m pytest -q tests
Pop-Location
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

Để chạy đủ kiểm thử tích hợp B15, checkout backend có B13 và AI service có B14. Khi thử trên máy khác, ghi phiên bản Python, Node.js, SHA bốn kho, số kiểm thử đạt và bước lỗi đầu tiên nếu có.

### Chạy frontend

Dùng Node.js 20.19 trở lên trong nhánh 20 hoặc Node.js từ 22.12. Chạy tại thư mục gốc khi kho frontend đã ở phiên bản TypeScript.

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev
```

Mở [ViEdit cục bộ](http://127.0.0.1:5173). Để kiểm tra bản dựng, chạy `npm.cmd --prefix frontend run build`.

### Thư viện đọc tệp

| Định dạng | Thư viện | Cách dùng dự kiến |
|---|---|---|
| TXT | `pathlib` của Python | Đọc bằng `Path.read_text(encoding="utf-8")`. Dùng `read_bytes()` nếu cần bảo toàn xuống dòng gốc. |
| DOCX | `python-docx` (import `docx`) | Đọc đoạn và kiểu tiêu đề, phát hiện bảng cần xử lý riêng. |
| PDF có chữ | `PyMuPDF` (import `pymupdf`) | Đọc khối chữ theo trang, báo trang không trích được văn bản. |

TXT dùng được với cài đặt cơ bản. Hai gói còn lại nằm trong [backend/requirements.txt](backend/requirements.txt). Để chỉ cài phần backend vào môi trường chung, chạy `.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt`.

## Gửi thay đổi qua pull request

Thành viên fork kho chứa tệp cần sửa trên GitHub. Với tài liệu, mẫu thử chung hoặc phiên bản submodule, fork [viedit-ai](https://github.com/chivinh123abc/viedit-ai). Với mã ứng dụng, fork đúng kho [frontend](https://github.com/chivinh123abc/viedit-frontend), [backend](https://github.com/chivinh123abc/viedit-backend) hoặc [ai-service](https://github.com/chivinh123abc/viedit-ai-service). Nếu cần ghim phiên bản mới, fork thêm kho chính. Giữ URL chính thức trong `.gitmodules`.

Ví dụ dưới đây dùng bản clone chính thức ở bước cài đặt. `origin` trỏ tới kho của `chivinh123abc`. Thay `TEN_BAN` bằng tài khoản GitHub của bạn. Chỉ thêm remote `fork` một lần trong mỗi kho. Kiểm tra `git remote -v` và `git status -sb` tại kho sắp sửa trước khi tạo nhánh.

### Khi sửa kho chính

```powershell
git remote add fork https://github.com/TEN_BAN/viedit-ai.git
git fetch origin
git switch --no-track -c docs/D11-verify-setup origin/main
# Sau khi sửa hướng dẫn và chạy kiểm thử
git add -- README.md
git diff --cached
git commit -m "D11 Document Windows setup and fork workflow"
git push -u fork docs/D11-verify-setup
```

Mở PR từ nhánh trên fork đến `chivinh123abc/viedit-ai:main`. Thành viên có thể đóng góp mà không cần quyền ghi. Chỉ chủ kho `chivinh123abc` thực hiện merge. Chủ kho cũng dùng nhánh riêng và PR, có thể đẩy nhánh lên `origin`.

### Khi sửa một kho con

Ví dụ C14 sửa mã trong AI service. Chạy từ gốc dự án. Đường dẫn sau `git -C ai-service add` tính từ gốc kho con.

```powershell
git -C ai-service remote -v
git -C ai-service status -sb
git -C ai-service remote add fork https://github.com/TEN_BAN/viedit-ai-service.git
git -C ai-service fetch origin
git -C ai-service switch --no-track -c feat/C14-baseline origin/main
# Sau khi viết và kiểm thử baseline
git -C ai-service add -- ai_service/rank/baseline.py
git -C ai-service diff --cached
git -C ai-service commit -m "C14 Add draft baseline"
git -C ai-service push -u fork feat/C14-baseline
```

Mở PR đến `chivinh123abc/viedit-ai-service:main`. Sau khi chủ kho merge, lấy SHA đã gộp trên `main` của kho con, nhất là khi squash. Khi kho con sạch, dùng `git -C ai-service fetch origin` rồi `git -C ai-service switch --detach SHA_DA_GOP` với SHA thật. Ở kho chính, tạo nhánh `chore/C14-pin` từ `origin/main` mới nhất. Chạy `git add -- ai-service` và `git diff --cached --submodule=log`, kiểm tra không lùi phiên bản, rồi commit và đẩy nhánh lên fork kho chính. Mở PR thứ hai đến `chivinh123abc/viedit-ai:main`.

## Cấu hình và dữ liệu

- `src/config.py` đọc `.env` tại thư mục gốc bằng `load_settings()`. Biến môi trường của tiến trình được ưu tiên.
- Mặc định dùng `APP_MODE=mock`, `ALLOW_EXTERNAL=false`, `MAX_REQUESTS=0`, giới hạn 10 MB và một luồng. Chỉ chia sẻ `.env.example`. Không đưa khóa vào bất kỳ kho nào.
- `schemas/`, `ai-service/prompts/`, `fixtures/` và `tests/` lưu cấu trúc dữ liệu, chỉ dẫn mô hình, mẫu thử và kiểm thử chung.
- `tailieurieng/`, `data/`, `private/`, `uploads/`, `exports/` và `.cache/` giữ dữ liệu cục bộ. Trọng số trong `artifacts/` và gói trong `release/` được Git bỏ qua theo mặc định.
- `docs/`, `reports/`, `paper/` và `demo/` lưu tài liệu, số liệu, bài viết và nội dung trình diễn.
