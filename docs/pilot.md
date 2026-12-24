# ViEdit AI · Biên bản chuẩn bị duyệt quy trình A15

**Trạng thái** · Đã chuẩn bị quy trình và ghi nhận một lượt tự đọc cả sáu ca. Chờ người đọc độc lập và C duyệt.

## Phạm vi đưa ra duyệt

- Chấm theo hai hướng Anh–Việt và Trung–Việt. Đối tượng là nhan đề tác phẩm và lượt thoại đã chọn trong truyện ngắn.
- Mỗi hướng dùng ba ca A14, gồm một nhan đề và hai lượt thoại. Hai truyện A14 dành cho chấm thử để thống nhất hướng dẫn. Giữ các ca và các ấn bản cùng nhóm ngoài tập huấn luyện, hiệu chỉnh mô hình và đánh giá nghiên cứu.
- Chấm **sát ý**, **giữ hàm ý hoặc sắc thái**, và **tự nhiên trong tiếng Việt**, mỗi tiêu chí từ 0 đến 2. Thang điểm và phép so sánh theo [phạm vi nghiên cứu](scope.md). Quy tắc nhận diện lỗi và quyết định theo [hướng dẫn Editor](editor.md).

## Bố trí người đọc

| Hướng | Suất chính | Điều kiện trước khi xác nhận | Thay thế khi thiếu người |
| --- | --- | --- | --- |
| Anh–Việt | 2 người | Đọc được truyện Anh nguyên văn, giải thích dấu hiệu trong ngữ cảnh và nhận xét tiếng Việt. | Mời một người dự phòng cùng hướng và kiểm tra bằng một ví dụ tự soạn. |
| Trung–Việt | 2 người | Đọc được chữ Hán và tiếng Trung văn học trong mẫu đã chọn, giải thích cách xưng hô và nhận xét tiếng Việt. | Mời một người dự phòng đọc được văn cổ trong mức cần thiết của mẫu. |

A xác nhận năng lực và thời gian qua một ví dụ ngắn ngoài A14. Người dự phòng dùng cùng hướng dẫn và chấm độc lập như người chính. Nếu một hướng vẫn thiếu người đủ khả năng, ghi hướng đó đang chờ và trình C duyệt phạm vi thực hiện trước khi báo kết quả.

A giữ thông tin người đọc, liên hệ và xác nhận năng lực trong `private/raters.csv`. Khi thảo luận hoặc tổng hợp chỉ dùng mã người đọc. Nếu A tham gia chấm, nhờ một người ngoài lượt chấm giữ bảng đối chiếu mã phương án để A vẫn đọc mù.

## Cách chạy lượt đọc thử

1. Người điều phối chuẩn bị ba ca cho mỗi hướng. Mỗi ca có nguyên văn, ngữ cảnh hoặc dẫn chứng, cùng các cách diễn đạt được so sánh. Dùng mã trung tính, đổi thứ tự hiển thị và ẩn đâu là bản nháp, nguồn tạo, loại phương án, thứ hạng và lý do chọn.
2. Hai người mỗi hướng chấm độc lập trước khi trao đổi. Với mỗi phương án, ghi ba điểm, lỗi nặng nếu có, và dẫn chứng ngắn. Với cả ca, ghi mã được chọn, danh sách đồng hạng, loại tất cả hoặc chưa đủ căn cứ.
3. Người điều phối đối chiếu sau khi nhận đủ phiếu của lượt đó. Với bốn suất chính, chạy đủ ba ca mỗi người sẽ có **12 phiếu cấp ca**. Ghi riêng chỗ hiểu khác nhau, mã đoạn liên quan và quy tắc trong hướng dẫn cần làm rõ.
4. A tổng hợp điểm cần sửa và đưa C duyệt phạm vi, phương án thay thế và hướng dẫn cập nhật. Phiếu, liên hệ và bảng đối chiếu mã phương án giữ trong vùng riêng.

### Các câu hỏi cần nhóm xác nhận

| Tình huống cần thử | Câu hỏi để thống nhất |
| --- | --- |
| Hai cách diễn đạt cùng giữ được ý và sắc thái | Khi nào ghi đồng hạng và cần dẫn đoạn nào để giải thích? |
| Cả nhóm phương án sai một sự việc hoặc thêm nội dung thiếu căn cứ | Dấu hiệu nào đủ để loại hết? |
| Chưa xác định được người nói hoặc thiếu đoạn trước đó | Cần bổ sung thông tin nào trước khi quyết định? |
| Cách xưng hô đúng nghĩa đen nhưng lệch quan hệ | Sự lệch này làm giảm điểm sắc thái hay là lỗi nặng trong ca cụ thể? |

Khi có bất đồng, ghi `case_id`, tiêu chí, hai cách hiểu, mã đoạn hỗ trợ từng cách hiểu, cách xử lý đã thống nhất và người xác nhận. Chưa có bất đồng thực tế được ghi nhận ở mốc chuẩn bị này.

## Rà soát trước buổi duyệt

| Hạng mục | Kết quả |
| --- | --- |
| Bộ A14 | Có sáu ca với đúng một nhan đề và hai lượt thoại mỗi hướng. Mỗi ca được đánh dấu dùng cho chấm thử. |
| Tình huống diễn tập | C13 có nhóm đồng hạng và nhóm loại hết để thử giải thích thao tác. |
| Giới hạn của D14 | D14 hiển thị bản nháp và phương án theo nhãn. Dùng phiếu riêng đã che thông tin khi cần chấm mù. |
| Người đọc và phạm vi | Bốn suất chính và hai suất dự phòng đã có trong mẫu quản lý riêng. Đang chờ A xác nhận người tham gia và C duyệt phạm vi. |

## Lời mời để A gửi khi đã xác định người đọc

> Nhóm ViEdit đang thử cách chấm bản dịch nhan đề và lời thoại. Bạn có thể đọc ba ca theo hướng mình phụ trách và nhận xét độc lập về độ sát ý, sắc thái và độ tự nhiên không? Nhóm sẽ dùng kết quả để làm rõ hướng dẫn chấm. Nếu tham gia được, bạn cho A biết hướng ngôn ngữ bạn có thể đọc và thời gian phù hợp nhé.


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
