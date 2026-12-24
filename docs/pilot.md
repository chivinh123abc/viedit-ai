# ViEdit AI · Biên bản tự đọc thử A15

**Trạng thái** · Hoàn tất theo phạm vi một người. Đã đọc đủ sáu ca A14 và ghi lại phương án ưu tiên cùng lý do.

## Phạm vi và cách thực hiện

1. Đọc một nhan đề và hai lượt thoại mỗi hướng Anh–Việt và Trung–Việt. Đối chiếu nguyên văn cùng các đoạn dẫn chứng trước khi chọn hoặc tự sửa.
2. Ghi mã ca, câu ưu tiên, lý do và chỗ còn phân vân. Dùng các tiêu chí sát ý, giữ hàm ý hoặc sắc thái, và tự nhiên trong tiếng Việt. Xem [hướng dẫn Editor](editor.md).
3. Giữ nhận xét trong `private/calibration/self_review_a15.jsonl`. Kết quả là ghi chú của một người để hoàn thiện hướng dẫn. Bộ A14 được giữ riêng khỏi huấn luyện và đánh giá nghiên cứu theo [phạm vi nghiên cứu](scope.md).

## Kết quả và bàn giao

Đã đối chiếu đủ sáu ca A14 và lưu thêm một nhận xét về câu thoại lặp trong mẫu C13. Các yêu cầu chất lượng đã được gắn vào thẻ triển khai, kiểm thử và nghiệm thu bên dưới.

## Tiêu chí chất lượng rút từ lượt tự đọc

Người dùng đã đọc cả sáu ca A14 và thử thêm một ca tự soạn. Các lựa chọn và câu tự sửa được lưu như ghi chú hiệu chỉnh của một người. Nhóm có thể dùng bộ tiêu chí dưới đây để duyệt bản dịch toàn văn khi tính năng đó sẵn sàng.

| Tiêu chí | Cách đối chiếu bản dịch |
| --- | --- |
| Nhan đề và tên riêng | Giữ hình ảnh hoặc tên làm trọng tâm. Chỉ thêm chi tiết khi có căn cứ và cần cho người đọc hiểu. |
| Câu thoại lặp có chủ ý | Đọc cả hai lần xuất hiện. Khi sự lặp lại tạo hiệu ứng, bản dịch phải giữ được liên hệ giữa hai câu và vẫn hợp nghĩa ở từng cảnh. |
| Xưng hô nhất quán | Dựa vào người nói, người nghe và quan hệ đã có bằng chứng. Khi quan hệ chưa rõ, ghi điểm cần xem lại để người biên tập quyết định. |
| Hàm ý và nhịp đối đáp | Đọc câu trước và sau. Giữ được hàm ý, nhịp câu và lối nói đối nhau nếu chúng có tác dụng trong cảnh. |
| Giọng thoại trong truyện viết | Câu thoại phải phù hợp cách đọc truyện và vẫn nghe như lời của nhân vật. Với truyện cổ, giữ mức trang trọng, sự nhún nhường và vai vế có trong ngữ cảnh. |
| Bản xuất toàn văn | Đối chiếu các câu đã sửa và các chỗ lặp ở nhiều đoạn để xác nhận bản xuất giữ đúng bản đã chốt, đúng người nói và đủ đoạn theo thứ tự. |

Khi kiểm tra chất lượng, đọc cả nhan đề, các lượt thoại và đoạn dẫn chứng liên quan. Có thể chấp nhận nhiều cách diễn đạt nếu đều đáp ứng tiêu chí. Các ca A14 dùng để thống nhất cách chấm. Đo chất lượng mô hình bằng tập truyện giữ riêng cho nghiên cứu.

## Theo dõi tiêu chí đến bản phát hành

| Tiêu chí hoặc công đoạn | Thẻ chịu trách nhiệm |
| --- | --- |
| Giữ nhan đề, tên riêng và hình ảnh chính | C21 xây chỉ dẫn. A61 tạo ca kiểm tra. A62 kiểm tra ngữ nghĩa. |
| Câu lặp, xưng hô, hàm ý và giọng thoại | B32 cung cấp các vị trí và quan hệ có căn cứ. C22 bổ sung chỉ dẫn. A61 và A62 chạy ca kiểm tra. |
| Tối ưu và kiểm tra lại | A62 dùng lỗi trên tập phát triển để sửa rồi chạy lại cùng ca. C74 báo ca cải thiện và ca tệ đi. Tập kiểm thử cuối giữ riêng. |
| Giữ nguyên bản đã chốt khi xuất | D61 đối chiếu nội dung, thứ tự và đủ đoạn ở PDF và DOCX. |
| Nghiệm thu cuối | D85 đối chiếu bằng chứng từ A62, C74 và D61. Ghi phần chưa đạt theo tiêu chí, người xử lý và lần kiểm tra lại. |
