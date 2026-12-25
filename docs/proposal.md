# Đề cương Dự án Học máy (ML Course Project)

## 1. Tên đề tài
- **Tiếng Việt:** Hệ thống Học máy Cảnh báo Sớm Sinh viên có Nguy cơ Bỏ học và Rớt môn theo Tiến độ Học kỳ: Đánh giá Chống Rò rỉ, Chuyển giao Liên môn và Can thiệp Công bằng theo Nguồn lực
- **Tiếng Anh:** Leakage-Free, Cross-Module, and Fairness-Aware Early Warning System for At-Risk Students under Advisor Capacity Constraints
- **Định dạng báo cáo cuối kỳ:** Bài báo theo mẫu hội thảo `docs/FJCAI2027_Template_LaTeX.tex` (IEEEtran).

## 2. Đặt vấn đề & Ý nghĩa xã hội
Tỷ lệ sinh viên bỏ học hoặc không hoàn thành môn học trong đào tạo đại học và trực tuyến gây lãng phí lớn về học phí, thời gian và nguồn lực giảng dạy. Tuy nhiên, nhiều mô hình dự đoán học thuật cơ bản mắc 4 hạn chế thực tế:
1. **Rò rỉ dữ liệu thời gian (Temporal & Unregistration Leakage):** Dùng dữ liệu tương tác cả học kỳ hoặc giữ lại sinh viên đã rút môn trước thời điểm cảnh báo, tạo điểm số cao giả tạo nhưng vô dụng ngoài đời thực.
2. **Chỉ kiểm định chia ngẫu nhiên (Random Split):** Không kiểm tra xem mô hình học ở học kỳ trước có dự báo tốt cho học kỳ sau (Temporal Shift) hay cho một môn học hoàn toàn mới (Cross-Module Shift) hay không.
3. **Bỏ qua giới hạn nguồn lực can thiệp:** Ngoài thực tế, đội ngũ cố vấn học tập chỉ có thể hỗ trợ chuyên sâu một tỷ lệ nhất định (ví dụ Top 15%–20% sinh viên nguy cơ cao nhất), nên cần tối ưu theo ngân sách can thiệp (*Recall@Top-K%* & hiệu chuẩn xác suất) chứ không chỉ Accuracy ở ngưỡng 0.5.
4. **Thiếu minh bạch và có nguy cơ thiên vị nhóm yếu thế:** Nếu mô hình chỉ đưa ra con số xác suất "hộp đen" hoặc có tỷ lệ bỏ sót cao hơn ở nhóm sinh viên vùng khó khăn (`imd_band`) hay nền tảng học vấn thấp, hệ thống cảnh báo có thể làm trầm trọng thêm bất bình đẳng giáo dục.

## 3. Bộ dữ liệu
- **Nguồn:** Open University Learning Analytics Dataset (**OULAD**, giấy phép CC-BY 4.0, https://analyse.kmi.open.ac.uk/open_dataset).
- **Cấu trúc:** 7 bảng quan hệ thật từ 7 môn học (`AAA`–`GGG`) qua 4 học kỳ (`2013B`, `2013J`, `2014B`, `2014J`), bao gồm thông tin nhân khẩu học (`studentInfo`), lịch sử đăng ký/rút môn (`studentRegistration`), thông tin môn (`courses`), bài tập và điểm nộp (`assessments`, `studentAssessment`), danh mục tài liệu (`vle`) và hơn 10,6 triệu dòng nhật ký tương tác theo ngày (`studentVle`).
- **Biến mục tiêu chính (`at_risk`):** `1` nếu `final_result ∈ {Fail, Withdrawn}`, `0` nếu `final_result ∈ {Pass, Distinction}`.
- **Kiểm chứng độ nhạy mục tiêu phụ (`withdrawn_only`):** `1` nếu `final_result == Withdrawn`, `0` cho các nhóm còn lại.

## 4. Thiết kế chống rò rỉ theo mốc tuần
Xét 4 mốc cảnh báo sớm trong học kỳ: **Tuần 4 (Ngày 28), Tuần 8 (Ngày 56), Tuần 12 (Ngày 84), Tuần 16 (Ngày 112)**:
- Tại mốc tuần $k$ (ngày cắt $T = 7k$):
  1. **Chỉ giữ sinh viên đang theo học (Active Cohort):** Yêu cầu ngày đăng ký đã biết và `date_registration <= T`. Loại toàn bộ bản ghi có `date_unregistration <= T` (vì nhà trường đã biết các sinh viên này rút môn từ trước hoặc đúng ngày $T$).
  2. **Cắt cứng nhật ký tương tác:** Chỉ tổng hợp `studentVle` có `date <= T` (bao gồm cả tương tác chuẩn bị trước khai giảng `date < 0`).
  3. **Cắt cứng điểm & nộp bài:** Chỉ tính các bài nộp có `date_submitted <= T` thuộc các bài tập có hạn nộp `date <= T` (tránh rò rỉ các bài thi/bài tập tương lai).
  4. **Mọi bộ tiền xử lý (Imputer, Scaler, One-Hot, PCA, K-Means, Calibrator)** chỉ được `fit` trên tập huấn luyện, sau đó `transform` sang tập kiểm thử.

## 5. Phương pháp & Liên kết với chương trình môn Học máy
1. **Phân tích không giám sát hành vi học tập (`ML_Ch07 K-Means`, `ML_Ch08 PCA`):**
   - Giảm chiều bằng PCA và phân cụm K-Means trên các đặc trưng tương tác VLE và bài tập (fit trên khóa 2013) để khám phá các nhóm chân dung học tập (*Consistent Learners*, *Early Disengagers*, *Assessment-Driven*, *Low-Activity*), đánh giá bằng Silhouette Score & tỷ lệ rủi ro thực tế theo từng cụm.
2. **Hệ thống mô hình có giám sát (`ML_Ch02–Ch06` + Ensemble hiện đại):**
   - Tuyến tính & chuẩn hóa: Logistic Regression L2.
   - Cây & Rừng: Decision Tree, Random Forest.
   - Biên lớn: Linear SVM (với hiệu chuẩn xác suất).
   - Boosting hiện đại: LightGBM, XGBoost, CatBoost.
   - Mạng nơ-ron MLP hai lớp ẩn 32 và 16 nút. Chọn số vòng theo AP trên 20% nhóm sinh viên tách từ tập huấn luyện.
   - Đối chứng tinh chỉnh trên 2013 ở tuần 8 và 12 cho LR, LightGBM, XGBoost và CatBoost. Xem [thảo luận kết quả](../paper/discussion.md).
3. **Kịch bản đánh giá (`ML_Ch04 Model Evaluation`):**
   - **Kịch bản A (Temporal Cohort Split):** Train `2013B + 2013J` → Test `2014B + 2014J` (GroupKFold 5 phần theo `id_student` trên tập train để tránh rò rỉ sinh viên học nhiều môn).
   - **Kịch bản B (Leave-One-Module-Out):** Train trên 6 môn → Test trên môn thứ 7 chưa từng xuất hiện (đánh giá khả năng triển khai cho môn học mới).
   - **Thước đo:** PR-AUC (chính), ROC-AUC, F1, Brier Score, ECE, và **Recall@Top-K% / Precision@Top-K%** tại các mức sức chứa cố vấn $K \in \{10\%, 15\%, 20\%, 25\%, 30\%\}$.
4. **Ablation Study:**
   - (M1) Chỉ hồ sơ nhân khẩu học & đăng ký → (M2) + Kết quả bài tập đến tuần $k$ → (M3) + Đặc trưng nhật ký VLE tích lũy & xu hướng gần đây → (M4) + Vị trí tương đối trong lớp → (M5) + Đặc trưng cụm hành vi (PCA + K-Means).
5. **Kiểm toán & Giảm thiểu Thiên vị dưới Giới hạn Sức chứa (Fairness-Aware Capacity-Constrained Intervention):**
   - Đo độ chênh lệch hiệu năng (*TPR Gap / Equal Opportunity Difference*, *Selection Rate Gap / Demographic Parity Difference*, *Calibration Gap*) theo `imd_band`, `highest_education`, `age_band`, `gender`, `disability`.
   - Đề xuất & đánh giá chiến lược **hậu xử lý điều chỉnh ngưỡng theo nhóm có ràng buộc tổng sức chứa $K$** để cân bằng giữa *Recall tổng thể* và *giảm khoảng cách bỏ sót sinh viên nhóm yếu thế*.
6. **Giải thích hành động được (Actionable SHAP) & Demo trực quan:**
   - SHAP toàn cục (yếu tố nào quan trọng nhất ở Tuần 4 vs Tuần 12) + SHAP cá nhân hóa thành lý do cảnh báo dễ đọc cho cố vấn học tập trong ứng dụng Streamlit.

## 6. Tài liệu tham khảo chính (2017–2026)
1. Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). *Open University Learning Analytics dataset*. Scientific Data, 4, 170171.
2. Da Silva et al. (2026). *Temporal Dropout Risk in Learning Analytics: A Harmonized Survival Benchmark Across Dynamic and Early-Window Representations*. arXiv:2604.08870.
3. Elsayed, A. A., Wardat, Y., Kamalov, F., & Sulieman, H. (2026). *Toward Sustainable and Equitable AI in Education Through a Regional Fairness Audit of Dropout Prediction Using the OULAD Dataset*. Sustainability (MDPI), DOI: 10.3390/su18189440.
4. Mia, M. S., & Baroom, M. A. A. (2026). *Leakage-Free, Explainable and Fairness-Aware Early Prediction of At-Risk Students: A Temporal Validation Study on the Open University Learning Analytics Dataset*. IJRIS, DOI: 10.65138/ijris.2026.v4i11.386.
5. Zerkouk, M., Mihoubi, M., & Chikhaoui, B. (2025). *SentiDrop: A Multi Modal Machine Learning model for Predicting Dropout in Distance Learning*. arXiv:2507.10421.
6. *Counterfactual Fairness Evaluation of Machine Learning Models on Educational Datasets* (2025). arXiv:2504.11504.
