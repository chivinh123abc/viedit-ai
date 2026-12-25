# Độ ổn định của dự báo và phân bổ suất cố vấn trên OULAD

## Thiết kế đối chứng

Đơn vị dự báo là một lượt đăng ký còn hiệu lực ở tuần 4, 8, 12 hoặc 16. Nhãn chính gộp trượt và rút môn. Tất cả mô hình trong so sánh theo thời gian học trên 2013 và được đánh giá trên 2014. Kiểm định chéo dùng 5 phần theo mã sinh viên để các đăng ký của cùng người luôn nằm trong cùng một phần. AP là Average Precision, lưu ở cột `pr_auc`.

Đây là phân tích độ nhạy bổ sung sau khi đã xem kết quả chính. Dù toàn bộ quyết định chọn tham số và ngưỡng dựa trên năm 2013, năm 2014 đã được sử dụng để đánh giá trước đó. Vì vậy các phân tích dưới đây có tính thăm dò. Cần một khóa học độc lập để xác nhận trước khi triển khai.

## Thứ hạng mô hình thay đổi sau tinh chỉnh

Mỗi họ có sáu cấu hình M4, bao gồm cấu hình gốc. Với LR, hệ số phạt L2 α nhận các giá trị 0,01, 0,1, 1, 10, 100 và 1.000. Với ba mô hình boosting, kết hợp 120 hoặc 240 cây với ba mức độ phức tạp. LightGBM dùng 12, 23 hoặc 40 lá, XGBoost dùng độ sâu 3, 5 hoặc 7, CatBoost dùng 4, 6 hoặc 8. Các tham số còn lại được giữ nguyên. Tổng cộng có 240 lượt huấn luyện kiểm định cho 48 cấu hình theo tuần. Cả 40 điểm AP theo fold ở cấu hình gốc đều khớp với thí nghiệm chính.

Chọn cấu hình có AP trung bình cao nhất trong từng họ và từng tuần trên 2013. Khi bằng nhau, ưu tiên cấu hình gốc nếu nó đồng hạng cao nhất. Sau đó huấn luyện lại trên toàn bộ 2013 và chấm trên 2014. Hạng dưới đây chỉ tính trong bốn họ có tinh chỉnh.

| Tuần | Mô hình | Cấu hình được chọn | AP CV 2013 | AP 2014 gốc → mới | Hạng gốc → mới |
|---|---|---|---:|---:|---:|
| 8 | LightGBM | 120 cây, 12 lá | 0,8220 | 0,7847 → 0,7883 | 3 → 1 |
| 8 | CatBoost | 240 cây, sâu 4 | 0,8232 | 0,7884 → 0,7872 | 2 → 2 |
| 8 | XGBoost | 240 cây, sâu 3 | 0,8226 | 0,7900 → 0,7854 | 1 → 3 |
| 8 | LR | α = 1 | 0,8179 | 0,7761 → 0,7761 | 4 → 4 |
| 12 | LR | α = 10 | 0,8299 | 0,8193 → 0,8203 | 2 → 1 |
| 12 | CatBoost | 120 cây, sâu 6 | 0,8378 | 0,8200 → 0,8200 | 1 → 2 |
| 12 | LightGBM | 120 cây, 12 lá | 0,8363 | 0,8155 → 0,8162 | 3 → 3 |
| 12 | XGBoost | 240 cây, sâu 3 | 0,8360 | 0,8093 → 0,8154 | 4 → 4 |

CatBoost đứng đầu AP kiểm định năm 2013 tại cả hai mốc. Hạng nhất trên 2014 thay đổi sau tinh chỉnh. Khoảng cách giữa hai họ dẫn đầu sau tinh chỉnh chỉ là 0,115 điểm phần trăm ở tuần 8 và 0,036 ở tuần 12. Các chênh lệch mô tả này chưa chứng minh ưu thế thống kê. Giữ nguyên CatBoost M4 cấu hình gốc trong các phân tích tiếp theo để tránh chọn lại theo kết quả kiểm thử.

[Điểm từng fold](../reports/tables/tuning_folds_2013.csv) · [Lưới](../reports/tables/tuning_grid_2013.csv) · [Kết quả 2014](../reports/tables/tuning_temporal_results.csv)

## Mạng nơ-ron nhẹ

MLPClassifier dùng hai lớp ẩn 32 và 16 nút, ReLU, Adam, tốc độ học 0,001 và phạt L2 0,01. Mỗi lần huấn luyện tách 20% nhóm sinh viên bên trong tập học để chọn số vòng theo AP. Dừng nếu 6 vòng liên tiếp không cải thiện quá 0,0001 hoặc đạt 80 vòng. Khởi tạo lại và học trên toàn bộ tập huấn luyện với số vòng đã chọn. Bảng ghi số vòng ở lần huấn luyện cuối trên 2013.

| Tuần | Số vòng | AP MLP | AP LR | AP CatBoost |
|---|---:|---:|---:|---:|
| 4 | 9 | 0,7117 | 0,7042 | 0,7298 |
| 8 | 12 | 0,7739 | 0,7761 | 0,7884 |
| 12 | 12 | 0,8174 | 0,8193 | 0,8200 |
| 16 | 10 | 0,8476 | 0,8429 | 0,8495 |

MLP vượt LR ở tuần 4 và 16. CatBoost có AP cao hơn MLP ở cả bốn mốc. Kết luận giới hạn ở kiến trúc và hạt giống đã thử. SVM trong [bảng tám mô hình](../reports/tables/main_temporal_results.csv) là LinearSVC có hiệu chuẩn sigmoid.

## Ngưỡng học trên dự đoán ngoài fold

Với mỗi cặp tuần và nhãn, tạo xác suất CatBoost ngoài fold trên 2013. Chọn ngưỡng tối đa F1 trong các xác suất phân biệt, ưu tiên ngưỡng cao hơn nếu hòa. Cố định ngưỡng khi chấm năm 2014. Quy tắc cảnh báo là xác suất lớn hơn hoặc bằng ngưỡng. Bảng làm tròn ngưỡng để trình bày.

| Tuần | F1 trượt hoặc rút, 0,5 → t* | t* | F1 chỉ rút, 0,5 → t* | t* | Cảnh báo chỉ rút, 0,5 → t* |
|---|---:|---:|---:|---:|---:|
| 4 | 64,60% → 68,30% | 0,3325 | 8,63% → 41,03% | 0,2110 | 260 → 4.103 |
| 8 | 67,73% → 69,83% | 0,3602 | 4,33% → 38,60% | 0,1703 | 122 → 4.114 |
| 12 | 70,60% → 70,70% | 0,3351 | 2,09% → 33,54% | 0,1678 | 41 → 3.032 |
| 16 | 73,26% → 74,16% | 0,3858 | 2,18% → 32,80% | 0,1359 | 28 → 2.939 |

Ở tuần 12, ngưỡng mới của nhãn chỉ rút đạt Precision 27,64% và Recall 42,65%. F1 tăng do thay đổi điểm quyết định trên cùng dự đoán. Thứ tự rủi ro và AP giữ nguyên. Khi sức chứa cố định, vẫn dùng Recall@K và Precision@K theo số suất để đánh giá chính sách. [Độ nhạy theo nhãn](../reports/tables/sensitivity_withdrawn_and_leakage.csv)

## Khi tỷ lệ nền thay đổi, phân suất theo lịch sử có thể làm rộng chênh lệch Recall

Phân tích dùng ngân sách 20% trong từng đợt, mỗi sinh viên tối đa một suất mỗi đợt. Nếu có nhiều đăng ký, lấy điểm rủi ro cao nhất và xem là ca dương khi có ít nhất một môn trượt hoặc rút. Với α = 0, xếp theo rủi ro chung. Với α = 1, trọng số phân suất cho mỗi nhóm bằng quy mô hiện tại nhân tỷ lệ nguy cơ năm 2013 của nhóm. Đây là cách xấp xỉ mục tiêu cơ hội ngang nhau. Công thức không bảo đảm Recall bằng nhau.

**Nhóm từ 55 tuổi.** Ở tuần 8, tỷ lệ nguy cơ của nhóm này tăng từ 16/73 (21,92%) năm 2013 lên 36/106 (33,96%) năm 2014. Ở tuần 12, con số tương ứng là 16/73 và 32/102 (31,37%). Khi đổi từ α = 0 sang α = 1 ở tuần 12, số suất của nhóm giảm từ 13 xuống 11. Số ca phát hiện giảm từ 10 xuống 8 trên 32 ca dương, kéo Recall từ 31,25% xuống 25,00%. Trong khi đó, Recall nhóm 0–35 tuổi chỉ giảm từ 46,36% xuống 45,49%.

| Thước đo chênh lệch theo tuổi, tuần 12 | α = 0 | α = 1 |
|---|---:|---:|
| Recall cao nhất trừ thấp nhất, toàn bộ nhóm | 15,11 đpt | 20,49 đpt |
| Cùng phép đo, chỉ nhóm có ít nhất 200 lượt | 5,61 đpt | 2,21 đpt |
| Độ lệch chuẩn Recall có trọng số theo quy mô | 2,81 đpt | 1,97 đpt |

Mỗi ca dương được phát hiện thêm trong nhóm từ 55 tuổi làm Recall tuần 12 thay đổi 3,125 điểm phần trăm. Khi chỉ dùng các nhóm lớn hoặc đặt trọng số theo quy mô, kết luận về chiều thay đổi đảo ngược. Ngưỡng 200 lượt là phép kiểm tra độ nhạy sau phân bổ. Báo cáo chính giữ tất cả nhóm có ca dương, kể cả các nhóm nhỏ. Không ai mất suất do bước lọc khi báo cáo.

**Trình độ và IMD.** Ở tuần 8 với α = 0, nhóm không có bằng cấp chính quy có Recall 36/73 (49,32%, n = 131), còn nhóm sau đại học đạt 11/50 (22,00%, n = 184). Chênh lệch toàn bộ là 27,32 điểm phần trăm, giảm còn 6,88 khi chỉ tính nhóm từ 200 lượt. Nhóm IMD 0–30% có Recall 45,40%, cao hơn nhóm 30–70% (40,74%) và 70–100% (36,57%). Nhóm thiếu IMD đạt 31,65% và cần được theo dõi riêng vì chưa biết phân vị.

**Giới hạn suy luận.** Tỷ lệ nền lịch sử thấp hơn tỷ lệ quan sát năm sau có thể khiến phân bổ tĩnh đánh giá thấp nhu cầu của nhóm nhỏ. Dữ liệu cũng cho thấy ở tuần 8, chênh lệch theo tuổi giảm từ 15,45 xuống 14,60 điểm phần trăm khi tăng α. Dịch chuyển tỷ lệ nền vì thế chưa đủ để giải thích nhân quả. Thứ tự điểm, làm tròn suất từng đợt và ít ca dương đều có thể ảnh hưởng. Khi đánh giá trên khóa tiếp theo, cần theo dõi số ca dương, số suất và Recall của từng nhóm cùng với thước đo tổng hợp.

[Chi tiết từng nhóm](../reports/tables/fairness_audit_detail.csv) · [Độ nhạy theo tỷ lệ nền](../reports/tables/fairness_group_sensitivity.csv) · [Đối chứng theo quy mô](../reports/tables/fairness_group_sensitivity_dp.csv)

## Chuyển giao sang môn mới

Trong LOMO, giữ lại một môn của cả hai năm và loại sinh viên trùng khỏi tập huấn luyện sáu môn còn lại. Với 2.407 lượt đăng ký môn GGG tuần 8, thêm đặc trưng tương đối trong lớp vào CatBoost làm AP giảm từ 0,5702 xuống 0,5623 nhưng Brier giảm từ 0,4650 xuống 0,2548. Sai số bình phương trung bình của xác suất giảm mạnh dù khả năng xếp hạng theo AP giảm nhẹ. Brier còn phụ thuộc khả năng phân biệt, nên chỉ số này riêng lẻ chưa đủ kết luận hiệu chuẩn tốt hơn. Ở tuần 12, ΔBrier của GGG tăng 0,0126. Lợi ích thay đổi theo mốc quan sát.

![Hình 3. AP theo nhóm đặc trưng và hai phép đo LOMO](../reports/figures/fig3_ablation_and_lomo.png)

**Hình 3.** (a) AP của CatBoost theo nhóm đặc trưng tích lũy. (b) Thay đổi AP theo điểm phần trăm. (c) Thay đổi Brier theo đơn vị gốc. Cả hai bản đồ đều lấy M4 trừ M3, màu xanh biểu thị cải thiện. [Số liệu LOMO](../reports/tables/lomo_results.csv)
