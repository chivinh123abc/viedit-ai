# ViEdit AI · Câu hỏi nghiên cứu và phạm vi thí điểm

**A11 · Tuần 1, buổi 1**  
Người phụ trách A · Người duyệt C · Bản đề xuất chờ duyệt

## Câu hỏi nghiên cứu

Với cùng một danh sách phương án tiếng Việt cho một nhan đề hoặc một lượt thoại, việc bổ sung thông tin về toàn truyện vào bước xếp hạng có giúp mô hình chọn được phương án mà người đọc chấm cao hơn so với khi chỉ dùng thông tin tại vị trí đang xét không?

Ví dụ, trong *Cố hương*, hai người bạn thuở nhỏ gặp lại nhau sau nhiều năm. Với lời chào “老爷！……”, người dịch có thể cân nhắc “Thưa ông!…” hoặc “Thưa ông chủ!…”. Chi tiết hai người từng xưng hô như anh em giúp người đọc nhận ra sự xa cách trong lần gặp lại. Liệu mô hình có dùng được chi tiết đó để chọn cách gọi phù hợp mà không khiến người đọc hiểu nhầm rằng người này làm thuê cho người kia? Đây là ví dụ minh họa, chưa có đáp án hay kết quả chấm.

## Hai giả thuyết cần kiểm tra riêng

| Giả thuyết | Thông tin bổ sung | Kết quả dự kiến trên truyện chưa dùng để học |
|---|---|---|
| H1 · Nhan đề | Chủ đề, hình ảnh lặp lại và sự kiện có dẫn chứng | S3 thắng S2 nhiều hơn thua khi chọn nhan đề. Người đọc đánh giá mức sát ý, khả năng gợi chủ đề và độ tự nhiên của tên tiếng Việt. |
| H2 · Lời thoại | Người nói, người nghe, quan hệ và sự thay đổi cách xưng hô giữa các cảnh | S3 thắng S2 nhiều hơn thua khi chọn lời thoại. Người đọc đánh giá mức sát ý, khả năng giữ hàm ý và độ tự nhiên của lời nói trong cảnh. |

## Thiết kế so sánh

- **S2** dùng XGBRanker với đặc trưng của câu hoặc nhan đề gốc, bản nháp và từng phương án tiếng Việt.
- **S3** dùng cùng các đặc trưng của S2 và bổ sung đặc trưng từ hồ sơ tác phẩm cùng các đoạn dẫn chứng. Giữ nguyên bản nháp, danh sách ứng viên, tập chia, nhãn học, tham số huấn luyện và người chấm giữa hai hệ thống.
- **S0 và S1** là hai đối chứng bổ sung. S0 giữ bản nháp. S1 để mô hình ngôn ngữ có sẵn chọn trực tiếp từ cùng danh sách.

Mục tiêu là 20 truyện tiếng Anh và 20 truyện tiếng Trung, mỗi truyện lấy một nhan đề và hai lượt thoại. Chọn một lượt có dấu hiệu thay đổi sắc thái hoặc quan hệ và một lượt có thể giữ bản nháp. Chọn vị trí trước khi xem kết quả dịch.

Chia theo tác phẩm, giữ mọi ấn bản của cùng một truyện trong một tập. Nếu đủ mẫu, dùng 24 truyện để học, 8 để hiệu chỉnh và 8 để kiểm thử, tổng cộng 120 ca. Hai truyện chấm thử nằm ngoài ba tập này. Chỉ đánh giá trên tập kiểm thử sau khi khóa cấu hình và quy tắc chấm.

## Đo kết quả và quyết định

Mỗi ca có một bản nháp và tối đa bốn phương án khác. Hai người đọc độc lập chấm danh sách đã đảo thứ tự, ẩn nguồn sinh và thứ hạng. Mỗi người cho điểm 0–2 theo ba tiêu chí trong bảng trên. Một phương án nhận 0 điểm tổng hợp nếu có lỗi nặng hoặc có tiêu chí bằng 0, nhận 2 nếu cả ba đều đạt 2, và nhận 1 trong các trường hợp còn lại có đủ điểm.

**Chỉ số chính đề xuất** là chênh lệch giữa tỷ lệ thắng và tỷ lệ thua của S3 so với S2. Trên cùng một phiếu, so điểm tổng hợp mà người đó cho hai phương án đứng đầu của S3 và S2. S3 được tính thắng nếu điểm cao hơn, hòa nếu bằng nhau và thua nếu thấp hơn. Chọn cùng một phương án cũng là hòa.

**Δ = (số lượt thắng − số lượt thua) / (số lượt thắng + số lượt hòa + số lượt thua).**

Tính Δ riêng cho nhan đề và lời thoại, rồi trình bày thêm kết quả theo từng hướng dịch. Báo số tác phẩm, ca và lượt chấm thực tế. Chỉ tính Δ trên các ca có ít nhất hai phương án, đủ hai phiếu hợp lệ và cả hai hệ thống đều đưa ra lựa chọn. Thống kê riêng ca thiếu phiếu, thiếu căn cứ, bị loại hết hoặc chỉ có một phương án. Khi hệ thống từ chối chọn, báo tỷ lệ từ chối và đánh giá thêm bản nháp được giữ lại.

| Quan sát trên tập kiểm thử | Cách kết luận cho từng giả thuyết |
|---|---|
| Δ dương | Kết quả trên mẫu ủng hộ giả thuyết tương ứng. |
| Δ bằng 0 hoặc âm | Bác bỏ dự đoán “thắng nhiều hơn thua” trên mẫu đó. Ghi rõ mô hình hòa hay kém hơn. |
| Không có lượt so sánh hợp lệ | Chưa đủ dữ liệu để kết luận. |

Ước lượng độ bất định bằng cách lấy mẫu lại theo tác phẩm, giữ các ca và phiếu cùng truyện đi chung. Nếu khoảng ước lượng chứa 0, chưa đủ bằng chứng để khẳng định chiều tác động ngoài mẫu. Với mục tiêu chỉ 8 truyện kiểm thử, kết quả có tính thăm dò.

Đối chiếu thêm tỷ lệ phương án đứng đầu thuộc nhóm người đọc chọn tốt nhất (Top-1), chất lượng ba vị trí đầu (NDCG@3) và tỷ lệ lỗi nặng mới so với bản nháp. Nếu lỗi nặng tăng, nêu rõ rủi ro dù Δ dương. Người biên tập quyết định bản cuối.

## Giới hạn và phần trình diễn

- Thí nghiệm chỉ đo lợi ích của ngữ cảnh ở **bước xếp hạng**. Nếu bước sinh đã dùng toàn truyện, cả S2 và S3 đều nhận các phương án được tạo với thông tin đó.
- Phạm vi gồm nhan đề tác phẩm và lời thoại được chọn trong truyện ngắn Anh–Việt, Trung–Việt. Loại khỏi phạm vi đánh giá chất lượng dịch toàn sách, đặt tên chương, tự phát hiện mọi phép tu từ và huấn luyện lại mô hình ngôn ngữ.
- Tên tiếng Việt đã xuất bản chỉ dùng để tham khảo sau đánh giá. Không đưa tên đó vào đầu vào mô hình hoặc dùng làm đáp án duy nhất.
- Demo minh họa nhập tệp, dịch nháp, mở dẫn chứng, chọn hoặc sửa phương án, hoàn tác và xuất tài liệu. Tốc độ, chi phí và thao tác giao diện được báo cáo riêng. Chỉ dùng phiếu chấm mù trên dữ liệu thật để kiểm tra H1 và H2.

Các quy tắc trên là đề xuất cho lộ trình ViEdit AI. Nhóm thống nhất phép so sánh ở C15 và khóa cách tính, tiêu chí loại cùng phương pháp ước lượng ở A55 trước khi xem kết quả kiểm thử.
