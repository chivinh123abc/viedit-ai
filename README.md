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
| [frontend](frontend) | viedit-frontend | Giao diện Streamlit, trình biên tập, chấm mù và kết nối backend |
| [backend](backend) | viedit-backend | API, đọc và xuất tệp, dự án, SQLite, lịch sử chỉnh sửa và hàng đợi |
| [ai-service](ai-service) | viedit-ai-service | Dịch nháp, ngữ cảnh, sinh ứng viên, huấn luyện, xếp hạng và đánh giá |

Ví dụ, khi người dùng chọn một lời thoại, frontend gửi mã đoạn đến backend. Backend kiểm tra quyền xử lý và yêu cầu AI service xếp hạng. Frontend hiển thị các phương án cùng dẫn chứng. Khi người dùng duyệt, backend lưu phiên bản đã chọn. Đây là luồng dự kiến cho các bước triển khai tiếp theo. Hiện kho cung cấp cấu trúc, cấu hình và kiểm thử nạp gói.

Mỗi kho con có `requirements.txt` riêng. Chạy `python -m pip install -r requirements.txt` từ kho con nếu chỉ phát triển một thành phần. Các URL tương đối trong `.gitmodules` liên kết bốn kho cùng tài khoản. Đẩy các commit của ba kho con trước khi đẩy kho chính.

## Khởi động trên Windows

Dùng Git và Python **3.13**. Nếu đã có đủ các thư mục trên máy, chạy từ thư mục gốc dự án trong PowerShell.

```powershell
.\setup.cmd
```

Lệnh này chạy `setup.ps1` với chính sách RemoteSigned cho riêng tiến trình đó. Script tạo hoặc kiểm tra `.venv`, cài phụ thuộc cơ bản, tạo `.env` nếu còn thiếu và chạy kiểm thử. Trong VS Code chọn trình thông dịch `.venv\Scripts\python.exe`. Dùng `.\setup.cmd -WithML` để cài thêm các gói ML và Streamlit. Tùy chọn này tải cả PyTorch nên cần thêm dung lượng.

Khung hiện có cấu hình và các gói Python ban đầu. Thử lại cấu hình và việc nạp các gói bằng lệnh sau.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Làm việc với submodule

Tài khoản GitHub của bạn cần quyền đọc cả bốn kho để tải đầy đủ mã nguồn.

```powershell
git clone --recurse-submodules https://github.com/chivinh123abc/viedit-ai.git
cd viedit-ai
git submodule status
```

Nếu đã clone kho chính riêng, chạy `git submodule update --init --recursive` để lấy đúng các commit đã ghim. Trước khi chuyển phiên bản, kiểm tra thay đổi chưa lưu bằng `git status` trong kho chính và kho con.

Ví dụ, khi làm C14, tạo nhánh trong kho chính và kho AI service. Sau khi viết và kiểm thử mã, commit tại kho AI service trước.

```powershell
git switch -c feat/C14-baseline
git -C ai-service switch -c feat/C14-baseline
# Sau khi hoàn thành ai-service/ai_service/rank/baseline.py
git -C ai-service add -- ai_service/rank/baseline.py
git -C ai-service commit -m "C14 Add draft baseline"
git -C ai-service push -u origin feat/C14-baseline
git add -- ai-service
git diff --cached --submodule=log
git commit -m "C14 Update ML baseline"
git push -u origin feat/C14-baseline
```

Nếu kho con được gộp bằng squash, cập nhật liên kết ở kho chính tới commit sau khi gộp để thành viên khác vẫn lấy được đúng mã.

## Cấu hình và dữ liệu

- `src/config.py` đọc `.env` tại thư mục gốc bằng `load_settings()`. Biến môi trường của tiến trình được ưu tiên.
- Mặc định dùng `APP_MODE=mock`, `ALLOW_EXTERNAL=false`, `MAX_REQUESTS=0`, giới hạn 10 MB và một luồng. Chỉ chia sẻ `.env.example`. Không đưa khóa vào bất kỳ kho nào.
- `schemas/`, `ai-service/prompts/`, `fixtures/` và `tests/` lưu cấu trúc dữ liệu, chỉ dẫn mô hình, mẫu thử và kiểm thử chung.
- `tailieurieng/`, `data/`, `private/`, `uploads/`, `exports/` và `.cache/` giữ dữ liệu cục bộ. Trọng số trong `artifacts/` và gói trong `release/` được Git bỏ qua theo mặc định.
- `docs/`, `reports/`, `paper/` và `demo/` lưu tài liệu, số liệu, bài viết và nội dung trình diễn.
