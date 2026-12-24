# ViEdit AI · Quy trình so sánh S0–S3 (C15)

Mục tiêu là đo **ngữ cảnh toàn truyện có giúp chọn phương án dịch tốt hơn ở bước xếp hạng** hay không. So sánh chính là S3 với S2. Tách kết quả nhan đề và đối thoại để đối chiếu hai giả thuyết trong [phạm vi nghiên cứu](scope.md).

## 1. Khóa dữ liệu trước khi chạy

- Mỗi ca có một bản nháp và tối đa bốn phương án khác, dùng mã `case_id` và `candidate_id`. Lưu danh sách đã khóa, phiên bản sinh và mã kiểm tra nội dung. Giữ nguyên cả mã lẫn câu chữ cho S0, S1, S2 và S3.
- Chia train/dev/test theo **nhóm tác phẩm và ấn bản**. Mục tiêu nếu đủ dữ liệu là 24/8/8 truyện, mỗi truyện có một nhan đề và hai lượt thoại. Giữ C13 để thử giao diện và A14 để hiệu chỉnh hướng dẫn chấm, ngoài các tập nghiên cứu.
- Chọn ca trước khi xem đầu ra dịch. Dùng train để học và dev để chốt đặc trưng, tham số và quy tắc. Khóa cấu hình ở A55 trước khi chạy test.
- Dữ liệu có `allow_external=false` được xử lý cục bộ. Ghi rõ ca nào S1 chưa chạy được theo phạm vi cho phép. Phép so sánh chính S3–S2 vẫn dùng các ca hợp lệ của hai hệ này.

## 2. Bốn hệ thống nhìn thấy gì

| Hệ thống | Đầu vào ở bước chọn | Đầu ra |
| --- | --- | --- |
| **S0 · Giữ bản nháp** | Nhóm ứng viên đã khóa và cờ `is_draft`. | Mã phương án có cờ bản nháp. Báo lỗi có mã ca nếu bản nháp thiếu hoặc trùng. |
| **S1 · Mô hình sẵn có chọn trực tiếp** | Cùng danh sách ứng viên, nguyên văn, ngữ cảnh gần và hồ sơ, dẫn chứng toàn truyện mà S3 được phép dùng. Cố định phiên bản mô hình, chỉ dẫn và thiết lập suy luận. | Một mã ứng viên hợp lệ hoặc từ chối. Mã ngoài danh sách được ghi lỗi. |
| **S2 · XGBRanker cục bộ** | Đặc trưng từ nhan đề hoặc câu gốc, cửa sổ ngữ cảnh gần theo C24, bản nháp và phương án đang xét. | Danh sách mã xếp hạng và lựa chọn đầu. |
| **S3 · XGBRanker toàn truyện** | Cùng đặc trưng S2, thêm hồ sơ tác phẩm, quan hệ nhân vật, lần lặp có ý nghĩa và dẫn chứng truy xuất từ toàn truyện. | Danh sách mã xếp hạng và lựa chọn đầu. |

Giữ chung dữ liệu học, nhãn, ứng viên, người chấm, tham số so sánh và hạt giống của S2/S3. Ghi rõ phiên bản hồ sơ và đoạn dẫn chứng để truy ngược. Nếu bước sinh phương án đã đọc toàn truyện, kết quả chỉ đo **lợi ích bổ sung ở bước chọn**.

## 3. Chấm mù và xử lý hòa

Hai người đọc độc lập xem nguyên văn, dẫn chứng và cùng văn bản ứng viên. Đảo thứ tự hiển thị và che nguồn sinh, nhãn bản nháp, thứ hạng. Ghi ba điểm 0–2 cho sát ý, sắc thái hoặc hàm ý, và tự nhiên. Ghi lỗi nặng kèm căn cứ. Chi tiết chất lượng nhan đề, câu lặp, xưng hô và giọng truyện nằm trong [biên bản A15](pilot.md).

Điểm tổng hợp của một ứng viên trên một phiếu là **0** nếu có lỗi nặng hoặc tiêu chí bằng 0, là **2** nếu cả ba đạt 2, và là **1** cho các trường hợp còn lại có đủ điểm. Phiếu thiếu điểm được tách riêng.

- Người chấm có thể đánh dấu nhiều phương án cùng tốt nhất. Top-1 tính đúng nếu mã đứng đầu thuộc tập mã được chọn.
- Nếu S2 hoặc S3 có điểm xếp hạng bằng nhau, dùng cùng thứ tự phá hòa ổn định dựa trên mã ca, mã ứng viên và một hạt giống khóa trước. Hệ thống vẫn trả một mã đầu.
- Khi hai hệ chọn cùng mã hoặc hai mã có cùng điểm trên phiếu, ghi **hòa**. “Loại hết” và “thiếu căn cứ” được lưu riêng. Nếu hệ thống từ chối dự đoán, báo độ phủ và phân tích riêng bản thực tế được giữ lại.

## 4. Chỉ số chính và báo cáo

So S3 và S2 trên **cùng một phiếu**. Điểm phương án S3 chọn lớn hơn, bằng hoặc nhỏ hơn điểm phương án S2 chọn lần lượt là thắng, hòa hoặc thua.

**Δ = (thắng − thua) / (thắng + hòa + thua).**

Tính Δ riêng cho nhan đề và lời thoại. Ca đưa vào phép tính cần ít nhất hai phương án, hai phiếu hợp lệ và hai hệ đều có lựa chọn. Ví dụ, 3 lượt thắng, 1 hòa và 2 thua cho Δ = (3 − 2) / 6 = 1/6. Đây là số minh họa cách tính.

Báo thêm Top-1, NDCG@3 khi hệ có danh sách xếp hạng, tỷ lệ lỗi nặng mới so với bản nháp và độ phủ. NDCG@3 dùng mức lợi ích `2^điểm − 1`, chuẩn hóa theo thứ tự tốt nhất trên cùng phiếu và tách ca có điểm lý tưởng bằng 0. Tách Anh–Việt, Trung–Việt, nhan đề và thoại. Ghi số tác phẩm, ca, phiếu, số lỗi và mẫu số của từng tỷ lệ. Giữ mọi ca cùng truyện khi lấy mẫu lại để xem độ bất định. Dùng A55 để khóa chi tiết ước lượng trước khi mở test.

Δ dương ủng hộ dự đoán trên mẫu. Δ bằng 0 thể hiện hòa theo chỉ số này, Δ âm thể hiện S3 kém hơn. Báo cả ca bị tệ đi và lỗi nặng mới dù chỉ số chung tăng. Nếu thiếu lượt so sánh hợp lệ, ghi chưa đủ dữ liệu.

## 5. Kiểm tra trước khi chấm

- Đối chiếu cho mỗi ca một nhóm ứng viên cố định. Nếu hệ không trả đủ mã, trả mã lạ hoặc chọn ngoài danh sách thì ghi lỗi.
- Kiểm tra dấu vết nguồn, quyền xử lý và việc tách bộ chấm thử khỏi nghiên cứu.
- Lưu phiên bản dữ liệu, mô hình, chỉ dẫn và bảng ánh xạ riêng. Có thể dùng C13 để kiểm tra thứ tự và ca lỗi trước khi chạy dữ liệu nghiên cứu.
