# Hệ thống Học máy Cảnh báo Sớm Sinh viên có Nguy cơ Bỏ học và Rớt môn (OULAD)

Đồ án môn Học máy: **Leakage-Free, Cross-Module, and Fairness-Aware Early Warning System for At-Risk Students under Advisor Capacity Constraints**, xây dựng trên bộ dữ liệu công khai **Open University Learning Analytics Dataset (OULAD)**.

## Chuẩn bị môi trường (Windows, Python 3.13)

```powershell
.\setup.cmd
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Mở EduSignal trên máy

Web dùng React, TypeScript, Vite và Tailwind. Phiên bản đã kiểm tra gồm Python 3.13.14, Node 24.16.0, npm 11.13.0 và Edge. Để dùng cùng các phiên bản thư viện Python trên Windows, thêm `-c reports/python-versions.txt` vào lệnh cài đặt ở trên.

Nếu vừa tải mã và chưa có dữ liệu hay mô hình, chạy `.\.venv\Scripts\python.exe -m src.run_all --workers 4` từ thư mục gốc. Lần đầu cần Internet khi thiếu dữ liệu OULAD. Nếu đã có mô hình, đặc trưng và bảng nghiên cứu, chỉ cần chạy `.\.venv\Scripts\python.exe -m src.export_demo_data` khi cần làm mới JSON.

Mở hai cửa sổ PowerShell ở gốc dự án. Cửa sổ thứ nhất chạy API.

```powershell
.\.venv\Scripts\python.exe -m src.demo_api
```

Cửa sổ thứ hai chạy giao diện. Chỉ chạy npm ci khi cài mới hoặc sau thay đổi tệp khóa.

```powershell
npm.cmd --prefix web ci
npm.cmd --prefix web run dev
```

Mở [EduSignal](http://127.0.0.1:5173/) và dùng Ctrl+C trong từng cửa sổ khi kết thúc.

- **Cố vấn** · Chọn tuần, đợt, môn và 10–30% suất. Tìm mã, sắp xếp, bấm vào dòng để xem 5 đóng góp SHAP của môn nguy cơ cao nhất. Nút xuất CSV lấy toàn bộ danh sách ưu tiên trong bộ lọc, độc lập với ô tìm kiếm.
- **Nghiên cứu** · Chọn một trong 8 mô hình và chỉ số để xem bốn mốc. LOMO giữ lại cả môn của hai năm. Đồ thị Pareto dựa trên CatBoost và gộp hai đợt sau khi phân suất từng đợt.
- **Mô phỏng** · Chọn Học đều hoặc Ngưng hoạt động rồi thay đổi các thanh trượt. Hồ sơ dùng DDD 2013B, biến nền phổ biến, nộp các bài đầu đúng hạn cùng số điểm và lịch nhấp tổng hợp. Mô hình đưa ra xác suất giả lập, chưa đo hiệu quả can thiệp.
- **Dự phòng** · Chạy `npm.cmd --prefix web run build`, sau đó `.\.venv\Scripts\python.exe -m http.server 4173 --bind 127.0.0.1 --directory web/dist`. Mở [bản tĩnh](http://127.0.0.1:4173/). Cố vấn và nghiên cứu chạy trong trình duyệt. Mô phỏng cần API nên chỉ hoạt động trên trang có kết nối API.
- **Dữ liệu** · Các mã SV là mã thay thế. Cả thư mục `web/public/data` và `web/dist` đều chứa dữ liệu theo người, gồm cả thuộc tính nhóm và nhãn kiểm thử. Chỉ dùng trên máy, không đăng bản build lên web công cộng. Dừng và khởi động lại API sau khi thay đổi dữ liệu do API lưu các gói trong bộ nhớ.

## Xác minh độc lập

Sau khi đã có kết quả tham chiếu, lệnh sau ghi đầu ra vào `.cache/replay-*`. Chỉ dùng chung các tệp gốc. Đọc `reports/experiment_summary.md` và `reports/reproduction.json` trong thư mục lần chạy để xem kết quả. Quy trình kiểm tra 7 CSV nguồn, bảng đặc trưng, dự đoán, chỉ số, hình và JSON, sau đó so với mốc hiện có. Nếu đổi mô hình có chủ đích, giữ riêng kết quả cũ trước khi tạo mốc mới.

```powershell
.\.venv\Scripts\python.exe -m src.run_all --verify --workers 10
npm.cmd --prefix web run build
$env:DEMO_API = "1"
npm.cmd --prefix web test
Remove-Item Env:DEMO_API
```

Bài kiểm tra đối chiếu 120 trường hợp cần API tại 127.0.0.1 cổng 8015. Bỏ biến DEMO_API để chỉ chạy kiểm tra tĩnh. [Kết quả đã xác minh](reports/experiment_summary.md) · [Ảnh giao diện](reports/screenshots/).

## Cấu trúc thư mục

| Thư mục | Nội dung |
|---|---|
| `src/` | Tải dữ liệu, kiểm toán dữ liệu, trích xuất đặc trưng theo mốc tuần, phân cụm PCA/K-Means, huấn luyện, đánh giá, công bằng, SHAP và demo |
| `web/` | Giao diện cố vấn, nghiên cứu và mô phỏng cục bộ |
| `data/` | Dữ liệu OULAD gốc và tập đặc trưng đã xử lý (không commit) |
| `artifacts/` | Mô hình đã huấn luyện (không commit) |
| `reports/` | Bảng kết quả, biểu đồ và báo cáo kiểm toán thí nghiệm |
| `tests/` | Kiểm thử tự động (chống rò rỉ dữ liệu, cấu trúc đặc trưng, quy trình đánh giá) |
| `docs/` | Đề cương đề tài (`docs/proposal.md`), tài liệu môn học và mẫu bài báo FJCAI 2027 |
| `tailieurieng/` | Nhật ký tiến độ cục bộ (không commit) |

## Quy trình chạy cơ bản

```powershell
.\.venv\Scripts\python.exe -m src.data_download
.\.venv\Scripts\python.exe -m src.data_audit
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m src.features
.\.venv\Scripts\python.exe -m src.clustering_analysis
.\.venv\Scripts\python.exe -m src.train_eval --workers 4
.\.venv\Scripts\python.exe -m src.ablation_lomo --study both --workers 4
.\.venv\Scripts\python.exe -m src.tuning --workers 4
.\.venv\Scripts\python.exe -m src.sensitivity_calibration
.\.venv\Scripts\python.exe -m src.fairness_study
.\.venv\Scripts\python.exe -m src.explainability
.\.venv\Scripts\python.exe -m src.plots
.\.venv\Scripts\python.exe -m src.benchmark_report
.\.venv\Scripts\python.exe -m src.export_demo_data
```

Mở [báo cáo so sánh](reports/benchmark.html) bằng trình duyệt. Các bảng tổng hợp nằm trong [reports/tables](reports/tables/). Khi thay đổi dữ liệu hoặc đặc trưng, chạy lại các bước theo thứ tự trên. Bước ablation dùng lại xác suất M4 của thí nghiệm chính.

- **Theo thời gian** · Chọn mô hình theo Average Precision (cột `pr_auc`) trung bình qua 5 lượt kiểm định tách theo sinh viên năm 2013. Kiểm thử năm 2014 tách riêng môn mới CCC. Nhãn dương là rớt hoặc rút môn sau thời điểm dự báo.
- **Phân cụm** · Chọn số cụm dựa trên Silhouette năm 2013, sau đó áp dụng cùng phép biến đổi và tâm cụm cho năm 2014.
- **LOMO** · Lần lượt giữ lại một môn của cả hai năm, loại sinh viên trùng khỏi sáu môn dùng để học và so sánh M3 với M4. Đây là thí nghiệm độc lập với phép chia theo thời gian.
- **Ablation** · M1 dùng hồ sơ và đăng ký. Lần lượt thêm bài tập (M2), tương tác học trực tuyến (M3), vị trí so với lớp (M4), thành phần PCA và thông tin cụm (M5).
- **Đối chứng** · [Phân tích kết quả và giới hạn](paper/discussion.md). Chạy `python -m src.tuning --workers 4` sau `src.train_eval` để thử 6 cấu hình cho mỗi họ LR, LightGBM, XGBoost và CatBoost ở tuần 8 và 12. `src.run_all` đã gồm bước này. Báo cáo chính vẫn dùng cấu hình gốc. MLP chọn số vòng theo AP trên các sinh viên tách riêng bên trong mỗi tập huấn luyện.
- **Ngưỡng và công bằng** · `src.sensitivity_calibration` so sánh F1 ở 0,5 với ngưỡng học từ dự đoán ngoài fold năm 2013. `src.fairness_study` báo cáo song song chênh Recall toàn bộ, chênh khi chỉ tính nhóm từ 200 lượt và độ lệch chuẩn có trọng số. Mọi nhóm vẫn được phân suất. Hình 3 đối chiếu ΔAP và ΔBrier trong LOMO.
- **Độ nhạy** · Giữ CatBoost M4. Hiệu chuẩn sigmoid trên logit và Isotonic trên xác suất ngoài mẫu từ năm 2013. Hoãn điểm TMA đến 7 ngày sau mốc muộn hơn giữa hạn bài và ngày nộp. Vẫn ghi nhận lượt nộp. Kịch bản giữ cả người đã rút chỉ dùng làm đối chứng, không ghi đè dữ liệu chính.
- **Công bằng** · Phân suất riêng theo đợt, tối đa một suất mỗi người. Hai bảng `fairness_*` chính dùng quy mô nhóm nhân tỷ lệ nguy cơ năm 2013 để đặt hạn ngạch mục tiêu. Hai bảng có hậu tố `_dp` chỉ dùng quy mô nhóm. Nội suy theo α rồi làm tròn theo phần dư. Mỗi lần chỉ điều chỉnh một thuộc tính. Đánh giá chênh lệch sau phân suất, không dùng nhãn 2014 để đặt hạn ngạch.
- **SHAP** · Tính TreeSHAP của CatBoost trên log-odds. Cộng các cột mã hóa của cùng trường trước khi lấy trị tuyệt đối. Bốn ca minh họa là người học một môn gần trung vị điểm nguy cơ của từng nhóm lỗi. Mã ca chỉ là tuần và loại lỗi.
- **Hình** · Bảy PNG trong [reports/figures](reports/figures/) rộng 7,16 inch ở 300 DPI. Dùng môi trường `figure*` và `width=\textwidth` khi đặt hình trải hai cột. Giữ thư mục này cạnh `benchmark.html` để trang hiển thị hình.
