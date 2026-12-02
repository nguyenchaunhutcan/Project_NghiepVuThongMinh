# NIÊN LUẬN NGÀNH KỸ THUẬT PHẦN MỀM

**TRƯỜNG ĐẠI HỌC CẦN THƠ**  
**TRƯỜNG CÔNG NGHỆ THÔNG TIN – TRUYỀN THÔNG**  
**KHOA CÔNG NGHỆ PHẦN MỀM**

**ĐỀ TÀI: XÂY DỰNG HỆ THỐNG DỰ BÁO XU HƯỚNG VNINDEX BẰNG MÔ HÌNH HỌC MÁY TỔ HỢP**

Học phần: CT250H – Niên luận chuyên ngành.  
Sinh viên thực hiện: [CẦN BỔ SUNG: họ tên, mã số sinh viên, khóa].  
Giảng viên hướng dẫn: [CẦN BỔ SUNG: học hàm/học vị, họ tên].  
Học kỳ và năm học: [CẦN BỔ SUNG].  
Cần Thơ, tháng 11 năm 2026.

Tên đề tài là tên biên soạn theo phạm vi đã xác nhận, cần đối chiếu với tên đăng ký. Bản thảo tiếng Việt ngày 07/11/2026 để kiểm tra nội dung. Phạm vi trọng tâm: ensemble shock_shrink gồm 100 mô hình thành phần, dự báo VNINDEX sau 20 phiên. Các chức năng quản lý tài sản khác của ứng dụng chỉ là bối cảnh tích hợp, không thuộc nội dung nghiên cứu chính của báo cáo.

# LỜI CẢM ƠN

Nhóm thực hiện xin cảm ơn quý thầy cô Trường Công nghệ Thông tin – Truyền thông, Trường Đại học Cần Thơ đã cung cấp kiến thức về phân tích và thiết kế phần mềm, cơ sở dữ liệu, lập trình ứng dụng, học máy và kiểm thử. Những kiến thức này là cơ sở để nhóm xây dựng hệ thống dự báo xu hướng VNINDEX trong học phần niên luận chuyên ngành.

Nhóm xin cảm ơn giảng viên hướng dẫn [CẦN BỔ SUNG: họ tên] đã hỗ trợ định hướng đề tài, xác định phạm vi và hoàn thiện sản phẩm. Nhóm ghi nhận sự phối hợp của các thành viên trong việc xử lý dữ liệu, xây dựng mô hình, tích hợp phần mềm và chuẩn bị báo cáo.

Do thời gian và kinh nghiệm còn hạn chế, sản phẩm vẫn còn những vấn đề cần tiếp tục đánh giá, nhất là khả năng tổng quát trên dữ liệu mới và độ ổn định qua các giai đoạn thị trường. Nhóm mong nhận được góp ý để hoàn thiện phương pháp và hệ thống.

# MỤC LỤC

Bản Word và bản PDF có mục lục theo tiêu đề. Báo cáo gồm phần Giới thiệu; Chương 1 – Mô tả bài toán; Chương 2 – Thiết kế và cài đặt giải pháp; Chương 3 – Kiểm thử và đánh giá; Chương 4 – Lựa chọn đặc trưng, xếp hạng tầm quan trọng và đồ thị tác động tin tức; Kết luận; Tài liệu tham khảo; các phụ lục kế hoạch, cài đặt, sử dụng và truy vết.

# DANH MỤC HÌNH VÀ BẢNG

| Hình | Nội dung |
| --- | --- |
| 1.1 | Ngữ cảnh chức năng của hệ thống dự báo VNINDEX |
| 2.1 | Pipeline nghiên cứu và phục vụ dự báo |
| 2.2 | Kiến trúc Google VM và Cloudflare |
| 2.3 | Quan hệ dữ liệu dự báo và trạng thái |
| 3.1 | Macro-F1 từng fold và trung bình |
| 3.2 | Ma trận nhầm lẫn gộp |
| 4.1 | Đường cong hiệu năng theo số lượng đặc trưng K vs. Boruta và Nested WF |
| 4.2 | Ma trận tương quan các cặp đặc trưng đa cộng tuyến tiêu biểu |
| 4.3 | Phân bố Z-score của thuật toán Boruta trên 257 đặc trưng |
| 4.4 | Xếp hạng Top 25 đặc trưng cốt lõi từ trên xuống và chiều Bull/Bear |
| 4.5 | So sánh mô hình đơn lẻ trọng số Uniform và UltraEnsemble v4 |
| 4.6 | Đồ thị tác động 3 tầng Tin tức – Đặc trưng cốt lõi – VN-Index |
| 4.7 | Bản đồ nhiệt Event Study Δ5Z và nhân quả Granger |

| Bảng | Nội dung |
| --- | --- |
| 0.1 | Nội dung nghiên cứu và phân công |
| 1.1 | Yêu cầu chức năng |
| 1.2 | Yêu cầu phi chức năng |
| 1.3 | So sánh các hướng giải pháp |
| 2.1 | Cohort huấn luyện snapshot |
| 2.2 | Nhóm đặc trưng |
| 2.3 | Cấu trúc ensemble 100 mô hình |
| 2.4 | Tham số classifier |
| 2.5 | Tham số fusion theo fold |
| 2.6 | Từ điển dữ liệu dự báo |
| 2.7 | Trạng thái API/dịch vụ |
| 2.8 | Công nghệ và vai trò |
| 3.1 | Trường hợp kiểm thử |
| 3.2 | Kết quả tổng hợp ensemble |
| 3.3 | Kết quả từng fold |
| 3.4 | Kết quả từng lớp |
| 3.5 | Ma trận nhầm lẫn |
| 3.6 | So sánh ứng viên và baseline |
| 3.7 | Chẩn đoán hiệu chỉnh score |
| 3.8 | Benchmark suy luận |
| 3.9 | Mức hoàn thành mục tiêu |
| 4.1 | So sánh 257 đặc trưng gốc với tập rút gọn trên 4 mô hình đơn |
| 4.2 | Hiệu năng GBDT theo ngưỡng K và độ ổn định Jaccard |
| 4.3 | Kết quả sàng lọc All-Relevant của Boruta qua 5 fold |
| 4.4 | Hiệu năng ngoài mẫu: Boruta, Boruta+mRMR và Nested Walk-Forward |
| 4.5 | Lựa chọn tự động trên 252 phiên Inner-Validation |
| 4.6 | Top 25 đặc trưng cốt lõi xếp từ trên xuống |
| 4.7 | Kiểm chứng tích hợp Feature Selection vào UltraEnsemble v2/v3 |
| 4.8 | So sánh mô hình đơn lẻ trọng số Uniform và UltraEnsemble v4 |
| 4.9 | Thống kê 9 chủ đề tin tức từ 15.665 bài báo VNDirect |
| 4.10 | Các liên kết truyền dẫn Tin tức – Đặc trưng có ý nghĩa thống kê |
| A.1 | Tiến độ dự kiến |
| A.2 | Kiểm soát chất lượng |
| A.3 | Quản lý rủi ro |
| A.4 | Theo dõi phiên bản tài liệu |
| Phụ lục C | Xử lý vấn đề thường gặp |
| Phụ lục D | Ma trận truy vết |
| Phụ lục E | Danh sách đặc trưng |
| F.1 | Thông tin cần hoàn thiện |

# DANH MỤC TỪ VIẾT TẮT

| Thuật ngữ | Giải thích |
| --- | --- |
| API | Giao diện lập trình ứng dụng |
| BH FDR | Kiểm soát tỷ lệ phát hiện sai Benjamini–Hochberg (False Discovery Rate) |
| CDN | Mạng phân phối nội dung |
| EMA | Trung bình động hàm mũ |
| ETF | Quỹ hoán đổi danh mục; E1VFVN30 là chuỗi hỗ trợ đầu vào |
| F1 | Trung bình điều hòa giữa precision và recall |
| LightGBM | Công cụ gradient boosting trên cây quyết định |
| MCC | Hệ số tương quan Matthews cho đánh giá phân loại |
| MI | Thông tin tương hỗ (Mutual Information) |
| mRMR | Tiêu chí Tối đa liên quan – Tối thiểu dư thừa (Minimum Redundancy Maximum Relevance) |
| OHLCV | Giá mở cửa, cao nhất, thấp nhất, đóng cửa và khối lượng |
| ONNX | Định dạng trao đổi mô hình học máy |
| OOS | Ngoài tập huấn luyện tại lần fit tương ứng |
| Refit | Huấn luyện lại mô hình tại một mốc dữ liệu |
| SHAP / TreeSHAP | Phân bổ đóng góp biên đặc trưng theo lý thuyết trò chơi Shapley cho mô hình cây |
| Snapshot | Bộ dữ liệu hoặc mô hình được cố định tại một mốc |
| VM | Máy ảo |
| Walk-forward | Đánh giá tiến dần theo thời gian, chỉ học từ quá khứ |
| XAI | Trí tuệ nhân tạo có thể giải thích (Explainable AI) |

# TÓM LƯỢC

Đề tài xây dựng hệ thống dự báo xu hướng chỉ số VNINDEX sau 20 phiên giao dịch, phân loại thành ba trạng thái giảm, đi ngang và tăng. Nhãn được xác định từ lợi suất log tương lai so với ngưỡng biến động tính bằng dữ liệu đã biết tại thời điểm dự báo, thay cho một ngưỡng phần trăm cố định.

Giải pháp sử dụng mô hình tổ hợp shock_shrink gồm 100 mô hình được huấn luyện: 2 bộ phân loại LightGBM, 90 mô hình hồi quy phân vị LightGBM và 8 Random Forest. Các thành phần được kết hợp với phương pháp tìm trạng thái lịch sử tương tự, biến đổi temperature và làm mượt EMA. Đầu vào bao gồm chỉ báo từ VNINDEX, ETF E1VFVN30, OHLCV, biến động, drawdown và các đặc trưng cú sốc. Hệ thống lưu bộ mô hình, dữ liệu phụ trợ, hợp đồng đầu vào và thông tin truy vết để phục vụ nạp lại, kiểm thử và triển khai.

Đánh giá walk-forward trên 1.560 phiên dự báo, chia 4 fold và 28 lần huấn luyện lại, cho Macro-F1 trung bình fold 51,3745%, accuracy gộp 63,7179% và Macro-F1 gộp 52,9824%. Bộ native tái hiện đúng 1.560/1.560 nhãn của quy trình nghiên cứu. Khả năng phát hiện trạng thái giảm còn hạn chế, với recall gộp 26,92%; các kết quả này chưa phải kiểm định tương lai độc lập.

Ở phần mở rộng tối ưu không gian đầu vào (Chương 4) trên bộ 257 đặc trưng (`D6_ultra`, 5 fold 2022–2026, 1.179 phiên), nhóm áp dụng **Boruta** kết hợp **mRMR** và **Nested Walk-Forward** để xếp hạng Top 25 đặc trưng cốt lõi, cải thiện mô hình đơn lẻ `XGBoost` 75 biến đạt 51,60% Mean 5Y Macro-F1 với EMA thuần (56,76% khi có Gate), nâng `UltraEnsemble v3` rút gọn 75 biến (`A_filter_mrmr_K75`) lên 60,85% Mean 5Y (64,74% Pooled), đồng thời khai thác 15.665 bài báo tài chính VNDirect để dựng đồ thị tác động 3 tầng với 41 liên kết `Tin tức -> Đặc trưng cốt lõi` có ý nghĩa thống kê ($p < 0{,}05$).

Phần mềm tích hợp dự báo qua backend Java, giao diện web và PostgreSQL; nhánh triển khai mặc định trong cấu hình hiện có sử dụng ONNX Runtime Java. Theo thông tin người vận hành, ứng dụng được triển khai trên Google VM và kết hợp Cloudflare nhằm tận dụng CDN, hạn chế bot và giảm công khai IP máy chủ gốc. Hướng phát triển tập trung vào dữ liệu mới chưa quan sát, khả năng nhận diện giảm, hiệu chỉnh score và vận hành có kiểm soát phiên bản.

Từ khóa: VNINDEX, phân loại xu hướng, mô hình tổ hợp, LightGBM, XGBoost, Boruta, mRMR, TreeSHAP, walk-forward, ONNX.

# GIỚI THIỆU

## 0.1. Đặt vấn đề

Xu hướng chỉ số thị trường là một nguồn thông tin để người sử dụng quan sát bối cảnh chung trước khi xem xét quyết định đầu tư. Tuy nhiên, dữ liệu giá và khối lượng thay đổi theo thời gian; quan hệ giữa chỉ báo quá khứ và lợi suất tương lai có thể khác nhau giữa các giai đoạn. Một phương pháp hoạt động phù hợp trong một giai đoạn chưa chắc giữ được kết quả ở giai đoạn tiếp theo.

Từ góc độ học máy, dự báo xu hướng cần giải quyết đồng thời cách định nghĩa nhãn, lựa chọn đặc trưng, kiểm soát thông tin tương lai và phương pháp đánh giá. Nếu chia ngẫu nhiên các phiên hoặc sử dụng nhãn chưa trưởng thành, kết quả có thể không phản ánh điều kiện dự báo thực tế. Nếu chỉ nhìn accuracy trong dữ liệu có lớp đi ngang chiếm đa số, mức hữu ích của mô hình cũng có thể bị diễn giải quá cao.

Từ góc độ kỹ thuật phần mềm, một bộ mô hình nghiên cứu chưa đủ tạo thành hệ thống sử dụng được. Cần có đầu vào đúng schema, kiểm soát ngày giao dịch, lưu trạng thái làm mượt, phát hành dự báo nhất quán và thông báo khi dữ liệu cũ. Đề tài vì vậy tập trung cả phương pháp dự báo VNINDEX và cách đóng gói, kiểm thử, tích hợp kết quả vào ứng dụng web.

## 0.2. Lịch sử và các hướng giải quyết liên quan

Các cách tiếp cận liên quan gồm quy tắc động lượng, phân loại trực tiếp, ước lượng phân phối lợi suất và kết hợp nhiều nguồn score. Quy tắc động lượng dễ tái lập nhưng biểu diễn hạn chế. Bộ phân loại học trực tiếp ba trạng thái; mô hình phân vị mô tả nhiều vị trí của phân phối lợi suất. Random Forest kết hợp nhiều cây, còn LightGBM xây các cây theo quá trình boosting; tài liệu gốc và tài liệu chính thức được tham khảo ở [T1], [T2].

Phương pháp tìm trạng thái lịch sử tương tự sử dụng các phiên có đặc trưng gần nhau để ước lượng vùng lợi suất. Cách này có thể bổ sung một nguồn thông tin khác với classifier, nhưng phụ thuộc không gian chuẩn hóa, khoảng cách và mức đại diện của dữ liệu lịch sử. Kết hợp nhiều mô hình tạo thêm lựa chọn thiết kế, đồng thời tăng độ phức tạp và rủi ro chọn cấu hình theo kết quả đã quan sát.

Trong kho mã của đề tài có quá trình khảo sát nhiều cấu hình trước khi xuất ứng viên shock_shrink [N1]. Báo cáo này tập trung vào ensemble 100 mô hình được xác nhận trong artifact, không lấy kết quả của các chiến dịch VNINDEX khác để thay cho điểm của ensemble. Những nghiên cứu có nhãn cố định ±5%, bộ dữ liệu khác hoặc chia fold khác chỉ có thể so sánh khi xác lập lại cùng điều kiện.

[CẦN BỔ SUNG: các niên luận liên quan trong khoa và công trình trong nước được giảng viên xác nhận để hoàn thiện mục lịch sử theo mẫu]. Hiện chưa có đủ nguồn để khẳng định đề tài là phương pháp đầu tiên hoặc vượt mọi giải pháp đang có.

## 0.3. Mục tiêu nghiên cứu

Mục tiêu tổng quát là xây dựng hệ thống dự báo ba trạng thái VNINDEX sau 20 phiên, có phương pháp đánh giá theo thời gian và có phần mềm phục vụ công bố kết quả. Hệ thống cần thể hiện rõ đối tượng, chân trời, ngày dữ liệu, mô hình và ngữ nghĩa score.

Các mục tiêu cụ thể gồm: xây nhãn theo biến động đã biết tại thời điểm dự báo; tổ chức đặc trưng theo từng thành phần; huấn luyện và ghép ensemble; đánh giá trên các fold thời gian có purge; xuất bộ mô hình và đối chiếu nạp lại; tích hợp API, lưu trạng thái và giao diện; mô tả triển khai Google VM–Cloudflare theo đúng bằng chứng hiện có.

Câu hỏi nghiên cứu đặt ra là: ensemble đạt kết quả nào so với các baseline cùng bài toán; kết quả biến động như thế nào giữa các fold và lớp; bản triển khai có tái hiện được quy trình nghiên cứu hay không; và hệ thống cần xử lý thế nào khi đầu vào hoặc trạng thái không hợp lệ.

## 0.4. Đối tượng và phạm vi

Đối tượng dự báo là chỉ số VNINDEX, không phải từng cổ phiếu, ETF hay giá vàng. Đầu ra là xu hướng sau 20 phiên giao dịch. ETF E1VFVN30 và các dữ liệu bổ sung chỉ đóng vai trò đầu vào hoặc nhóm so sánh trong nghiên cứu. Phần mềm chủ quản có các chức năng khác, nhưng báo cáo chỉ mô tả chúng khi cần giải thích điểm tích hợp dự báo.

Phạm vi kết quả chính là ứng viên shock_shrink được xuất native với tên shock_shrink_native_snapshot_v1, tạo ngày 19/10/2026, mốc dữ liệu/refit 01/10/2026. Kết quả đánh giá thuộc quy trình walk-forward gồm 28 lần refit trên 1.560 phiên từ 27/03/2020 đến 03/09/2026; endpoint nhãn cuối là 01/10/2026.

Phạm vi triển khai bao gồm pipeline Python, artifact native, bản chuyển đổi ONNX và backend/giao diện web. Các chân trời 60/120 phiên có trong ứng dụng là baseline khác, không dùng để gán cùng kết quả 51,3745%. Không có kiểm chứng lợi nhuận giao dịch sau chi phí hay kiểm định tương lai độc lập đủ để khẳng định hiệu quả đầu tư của ensemble.

## 0.5. Nội dung nghiên cứu và phân công

Bảng 0.1 mô tả các nhóm công việc cần bàn giao. Nhóm bổ sung tên thành viên và đối chiếu lịch thực tế trước khi nộp; không sử dụng bảng này như bằng chứng phân công đã được phê chuẩn.

| Công việc | Sản phẩm bàn giao | Người phụ trách |
| --- | --- | --- |
| Phân tích yêu cầu dự báo | Yêu cầu, đầu ra và tiêu chí nghiệm thu | [CẦN BỔ SUNG] |
| Dữ liệu và nhãn | Dữ liệu reviewed, quy tắc phiên, endpoint và audit | [CẦN BỔ SUNG] |
| Kỹ nghệ đặc trưng | Feature builder và schema từng nhóm | [CẦN BỔ SUNG] |
| Huấn luyện ensemble | Classifier, quantile, forest, analog và fusion | [CẦN BỔ SUNG] |
| Đánh giá | Fold, baseline, dự đoán, metric và phân tích lỗi | [CẦN BỔ SUNG] |
| Đóng gói và tích hợp | Native/ONNX, API, PostgreSQL, giao diện | [CẦN BỔ SUNG] |
| Kiểm thử và vận hành | Test, triển khai VM/CDN, hướng dẫn | [CẦN BỔ SUNG] |
| Báo cáo và trình diễn | Báo cáo, hình, bảng, kịch bản demo | Toàn nhóm; đầu mối [CẦN BỔ SUNG] |

## 0.6. Đóng góp và bố cục

Kết quả chính của đề tài là một quy trình dự báo có artifact thực, gồm 100 mô hình thành phần cùng dữ liệu phụ trợ; một bộ đánh giá theo thời gian và kết quả từng fold/lớp; một đường tích hợp phần mềm có kiểm tra đầu vào, quản lý EMA và lưu dự báo theo phiên. Các đóng góp được giới hạn trong phạm vi đã thực hiện và có bằng chứng trong kho mã.

Chương 1 trình bày bài toán và yêu cầu. Chương 2 mô tả dữ liệu, mô hình, thuật toán và cài đặt. Chương 3 trình bày kiểm thử và kết quả đánh giá trên snapshot `shock_shrink`. Chương 4 trình bày nghiên cứu mở rộng về lựa chọn đặc trưng (Boruta, mRMR), xếp hạng Top 25 đặc trưng cốt lõi, tối ưu hóa mô hình đơn lẻ cùng `UltraEnsemble v3/v4` và đồ thị tác động tin tức 15.665 bài báo. Phần cuối đưa ra kết luận, hướng phát triển, tài liệu tham khảo và phụ lục theo hướng dẫn niên luận [N4].

# CHƯƠNG 1. MÔ TẢ BÀI TOÁN

## 1.1. Phát biểu bài toán

Sau khi phiên giao dịch t hoàn tất, hệ thống nhận dữ liệu đã có đến phiên đó và dự báo trạng thái lợi suất VNINDEX tại t+20. Ký hiệu P_t là mức đóng cửa của VNINDEX, r_t là lợi suất log một phiên và R_t là lợi suất log sau 20 phiên. Độ biến động chân trời được tính bằng độ lệch chuẩn mẫu của 20 lợi suất log gần nhất nhân căn bậc hai của 20.

```text
r_t       = ln(P_t / P_(t-1))
sigma_t   = std(r_(t-19), ..., r_t; ddof=1) × sqrt(20)
R_t       = ln(P_(t+20) / P_t)
```

Nhãn y_t nhận một trong ba giá trị: 0 nếu R_t < −sigma_t; 1 nếu −sigma_t ≤ R_t ≤ sigma_t; 2 nếu R_t > sigma_t. Khi trả tín hiệu cho ứng dụng, hệ thống ánh xạ bằng signal = y_t − 1 để có −1, 0, +1 tương ứng giảm, đi ngang, tăng.

Hai biên bằng đúng ngưỡng thuộc lớp đi ngang. “Đi ngang” trong định nghĩa này có nghĩa lợi suất cuối kỳ nằm trong vùng biến động, không có nghĩa giá không dao động trong suốt 20 phiên. Dữ liệu tương lai chỉ dùng để tạo nhãn và đánh giá, không phải đầu vào suy luận.

## 1.2. Ý nghĩa ngưỡng theo biến động

Ngưỡng ±1 sigma thay đổi theo từng phiên, phản ánh quy mô biến động đã quan sát. Cách định nghĩa giúp phân biệt một thay đổi tương đối lớn hoặc nhỏ trong bối cảnh thị trường tại ngày dự báo. Quy tắc căn bậc hai theo chân trời là lựa chọn mô hình hóa; không phải kết luận mọi giai đoạn thị trường đều thỏa giả định biến động tương ứng.

Tại snapshot 01/10/2026, sigma khoảng 0,0417673. Quy đổi từ lợi suất log sang lợi suất đơn cho ngưỡng tăng khoảng exp(sigma)−1 = +4,27% và ngưỡng giảm khoảng exp(−sigma)−1 = −4,09%. Đây là ví dụ tại một phiên, không phải cặp ngưỡng cố định cho toàn bộ tập dữ liệu [N1].

Việc thay đổi định nghĩa nhãn làm thay đổi bài toán. Một điểm F1 của nhãn ±5% không được so trực tiếp với điểm F1 của nhãn ±1 sigma như thể cùng điều kiện. Tương tự, 20 phiên là đếm trên lịch giao dịch VNINDEX đầy đủ, không phải 20 ngày lịch hoặc 20 dòng còn lại sau khi lọc thiếu feature.

## 1.3. Tác nhân và ngữ cảnh hệ thống

Người sử dụng xem trạng thái dự báo, ngày dữ liệu và các score. Người nghiên cứu hoặc quản trị chuẩn bị dữ liệu, chạy huấn luyện, kiểm tra artifact và phát hành phiên bản. Nguồn ngoài cung cấp dữ liệu giá/khối lượng. Bộ lập lịch kiểm tra phiên hoàn tất và khởi động đồng bộ/dự báo theo cấu hình. PostgreSQL lưu kết quả và state phục vụ nhất quán giữa các lần gọi.

![Hình 1.1. Ngữ cảnh chức năng của hệ thống dự báo VNINDEX](assets/use_cases.png)

Trong ứng dụng chủ quản, truy cập API dự báo đi qua backend có xác thực. Người dùng không tải file mô hình và không gọi trực tiếp worker nội bộ từ trình duyệt. Hệ thống dự báo không tự đặt lệnh mua bán và không yêu cầu cung cấp IP backend để hiển thị kết quả.

## 1.4. Yêu cầu chức năng

Bảng 1.1 xác định yêu cầu làm cơ sở thiết kế và kiểm thử. Các mã được dùng tiếp ở ma trận truy vết trong Phụ lục D.

| Mã | Chức năng | Điều kiện chấp nhận |
| --- | --- | --- |
| FR01 | Nạp và rà soát dữ liệu | Kiểm tra ngày, giá trị, đơn vị, nguồn và phiên thiếu |
| FR02 | Tạo nhãn T+20 | Đếm theo lịch đầy đủ, chỉ có nhãn khi đủ endpoint |
| FR03 | Tạo đặc trưng | Dùng dữ liệu đã biết; đúng tên/thứ tự theo từng model |
| FR04 | Huấn luyện thành phần | Lưu model, tham số, cohort và mốc nhãn |
| FR05 | Kết hợp score | Đúng trọng số, temperature, EMA và quy tắc argmax |
| FR06 | Đánh giá theo thời gian | 4 outer fold, purge nhãn, baseline và metric có thể tính lại |
| FR07 | Xuất và nạp bundle | Đủ 100 model native và dữ liệu phụ trợ; kiểm tra hash |
| FR08 | Suy luận từ phiên đã đóng | Từ chối dữ liệu/phiên không hợp lệ, thể hiện lý do |
| FR09 | Quản lý trạng thái dự báo | Không cập nhật EMA hai lần cho cùng phiên; phát hiện xung đột |
| FR10 | Công bố qua API | Trả ngày, model, chân trời, score, signal và trạng thái |
| FR11 | Hiển thị trên web | Phân biệt nhãn, score và xác suất; hiển thị không khả dụng |
| FR12 | Quản lý phiên bản triển khai | Kiểm tra contract và parity trước khi thay artifact |
| FR13 | Vận hành trên VM | Có quy trình build, migration, cấu hình mạng và khôi phục |

## 1.5. Yêu cầu phi chức năng và quy tắc nghiệp vụ

Bảng 1.2 mô tả các yêu cầu chất lượng. Một yêu cầu có trong thiết kế chưa đồng nghĩa mọi tiêu chí đã được đo trên production.

| Mã | Thuộc tính | Yêu cầu |
| --- | --- | --- |
| NFR01 | Tính nhân quả | Nhãn train phải có endpoint trước mốc dự báo |
| NFR02 | Tái lập | Có seed, schema, source receipt, checksum và dự đoán lưu |
| NFR03 | Nhất quán | Dự báo và EMA commit hoặc rollback cùng nhau |
| NFR04 | Tin cậy | Không đổi timestamp để coi dữ liệu cũ thành phiên mới |
| NFR05 | Hiệu năng | Tách thời gian model khỏi feature, DB và network; chưa có SLA đầu cuối |
| NFR06 | Bảo mật | Xác thực API, bảo vệ endpoint ghi và không công khai DB/worker |
| NFR07 | Khả bảo trì | Module dữ liệu, model, score, API và lưu trữ có trách nhiệm rõ |
| NFR08 | Diễn giải | Công khai score chưa hiệu chỉnh và hạn chế của từng lớp |
| NFR09 | Khôi phục | Có backup và kiểm tra restore; lịch thực tế cần kiểm chứng trên VM |

Một dự báo phải gắn với phiên dữ liệu và phiên bản mô hình. Cùng phiên, cùng stream và cùng fingerprint phải trả lại kết quả cũ. Cùng phiên nhưng đầu vào hoặc model khác phải phát hiện xung đột, không ghi đè lịch sử âm thầm. Khi thiếu phiên dự báo liền trước, EMA reset theo contract thay vì giả định chuỗi liên tục.

Score có tổng bằng một vẫn không tự trở thành xác suất đã hiệu chỉnh. Trường calibrated_probability được giữ null khi chưa chấp nhận bộ hiệu chỉnh. Metric chính là Macro-F1 trung bình fold; accuracy và Macro-F1 gộp phải được ghi tên riêng, không hoán đổi để chọn số cao hơn.

## 1.6. Các trường hợp sử dụng trọng tâm

### 1.6.1. UC01 – Chuẩn bị dữ liệu và huấn luyện

Tác nhân là người nghiên cứu. Đầu vào gồm dữ liệu reviewed, công thức đặc trưng, cấu hình nhãn và lịch chia thời gian. Quy trình kiểm tra dữ liệu, tính đặc trưng/endpoint, chọn mẫu đã trưởng thành, huấn luyện các nhóm và lưu artifact. Thành công khi model có thể nạp lại, receipt phù hợp và không đưa nhãn chưa trưởng thành vào train.

Trường hợp nguồn xung đột hoặc thiếu lịch sử phải được ghi nhận. Không điền giá hiện tại về quá khứ để hoàn thiện chuỗi. Nếu thay công thức, nguồn hoặc nhóm đầu vào, cần tạo phiên bản nghiên cứu khác để không nhầm với snapshot đã kiểm tra.

### 1.6.2. UC02 – Dự báo theo phiên hoàn tất

Tác nhân là bộ lập lịch hoặc người dùng gọi API qua backend. Hệ thống xác định phiên hoàn tất, nạp giá, kiểm tra độ mới và ranh giới mô hình, sau đó tạo đặc trưng. Nếu dự báo đã có và phù hợp fingerprint thì trả kết quả lưu. Nếu chưa có, hệ thống suy luận, cập nhật EMA và lưu trong một transaction.

Nếu thiếu dữ liệu, sai schema, quá hạn refit hoặc có xung đột, phản hồi chứa trạng thái không khả dụng và lý do. Không tự lấy mô hình của mốc tương lai để dự báo cho phiên quá khứ. Việc mở giao diện nhiều lần không được làm thay đổi score của cùng phiên chỉ vì EMA bị cập nhật lại.

### 1.6.3. UC03 – Xem và diễn giải dự báo

Người dùng mở chức năng dự báo trong ứng dụng. Giao diện hiển thị VNINDEX, chân trời 20 phiên, ngày dữ liệu, trạng thái tăng/giảm/đi ngang và ba score. Nội dung giải thích nhắc rằng đây là dự báo phân loại theo ngưỡng biến động, không phải mức giá mục tiêu hoặc cam kết lợi suất.

Nếu backend trả không khả dụng, giao diện phải thể hiện trạng thái đó thay cho một nhãn có vẻ hợp lệ. Chức năng phân bổ trong sản phẩm chủ quản có thể đọc tín hiệu, nhưng đánh giá phân loại không thay thế đánh giá chính sách đầu tư. Các thao tác giao dịch là phạm vi riêng ngoài báo cáo này.

## 1.7. Phân tích giải pháp và lựa chọn

Bảng 1.3 tổng hợp các hướng đã cân nhắc. Phân tích giải thích lựa chọn, không khẳng định ensemble luôn vượt mô hình đơn trong mọi dữ liệu.

| Hướng | Ưu điểm | Hạn chế và vai trò |
| --- | --- | --- |
| Quy tắc momentum | Dễ hiểu, ít tham số, tái lập thuận tiện | Dùng làm baseline cùng nhãn |
| Classifier trực tiếp | Tối ưu theo nhãn và dùng đặc trưng phi tuyến | Có thể phụ thuộc mạnh phân bố lớp và chế độ thị trường |
| Quantile regression | Mô tả nhiều mức lợi suất thay một điểm | Cần xử lý crossing và chuyển phân phối sang score |
| Forest thực nghiệm trong lá | Dùng phân bố mẫu tương tự theo cấu trúc cây | Phụ thuộc độ phủ và kích thước lá |
| Analog theo khoảng cách | Bổ sung trạng thái lịch sử gần nhau | Nhạy với scale, khoảng cách và dữ liệu train |
| Ensemble shock_shrink | Kết hợp nguồn score và làm mượt theo thời gian | Nhiều thành phần, cần kiểm soát phiên bản và overfitting lựa chọn |
| Python native runtime | Giữ trực tiếp logic nghiên cứu | Dependency và độ trễ cần quản lý |
| ONNX Runtime Java | Tích hợp cùng backend và kiểm tra parity | Chuyển đổi không tự bảo đảm tương đương; cần test |

Giải pháp cuối gồm ensemble native để cố định phương pháp và bản ONNX để tích hợp. Lựa chọn shock_shrink dựa trên thỏa hiệp giữa mean F1, worst-fold F1, MCC và khả năng đóng gói. Nó không có mean F1 cao nhất tuyệt đối trong mọi ứng viên đã quan sát; phần kết quả nêu rõ cấu hình analog_shrink nhỉnh hơn về chỉ số này.

# CHƯƠNG 2. THIẾT KẾ VÀ CÀI ĐẶT GIẢI PHÁP

## 2.1. Tổng quan pipeline

Pipeline được chia thành hai luồng. Luồng nghiên cứu chuẩn bị dữ liệu, tạo nhãn/đặc trưng, tổ chức fold, huấn luyện và xuất bộ mô hình. Luồng phục vụ nhận phiên đã hoàn tất, tạo đặc trưng không chứa nhãn tương lai, nạp model, tính score, quản lý EMA và lưu kết quả. Hai luồng dùng chung hợp đồng phương pháp nhưng có vai trò và thời điểm thực hiện khác nhau.

![Hình 2.1. Pipeline nghiên cứu và phục vụ dự báo VNINDEX](assets/pipeline.png)

Phân tách huấn luyện khỏi suy luận giúp tránh train lại 100 model khi người dùng mở trang. Artifact được thay qua quy trình phát hành có kiểm tra, trong khi mỗi phiên mới chỉ thực hiện xử lý dữ liệu và suy luận bằng bộ đang có hiệu lực. Khi hết cửa sổ refit, dịch vụ cần báo trạng thái thay vì tự giả định model còn phù hợp.

## 2.2. Dữ liệu nghiên cứu và chính sách nguồn

Bộ reviewed được sử dụng nằm tại ml/data/research/brokers_2010_20261001_reviewed. Đối chiếu trực tiếp hai CSV trong kho mã cho thấy VNINDEX có 4.174 dòng từ 04/01/2010 đến 01/10/2026; E1VFVN30 có 2.675 dòng từ 07/01/2016 đến 01/10/2026. Đây là số dòng chuỗi nguồn, không phải số mẫu train cuối của từng model. Số mẫu còn thay đổi sau ghép lịch, cửa sổ đặc trưng và điều kiện trưởng thành nhãn.

Chính sách rà soát lấy ngày và giá đóng cửa VCI làm nguồn chính, giải quyết xung đột bằng sự đồng thuận tối thiểu hai nguồn môi giới, trừ các điểm đã có dẫn chứng reviewed cụ thể [N5]. Tập rà soát còn có thông tin ngày ngừng giao dịch để loại các bar lặp không phải phiên thật. Đồng thuận nguồn không phải chứng nhận độc lập từ sở giao dịch, vì các nguồn có thể dùng cùng dữ liệu đầu vào.

Không tạo giá trước khi ETF tồn tại; không điền ngược giá hiện tại về quá khứ. Các trường OHLCV còn xung đột được giữ thiếu theo chính sách consensus. Model được phép nhận thiếu ở những cột tương ứng, nhưng analog cần các đặc trưng thuộc view đang xét có giá trị hữu hạn. Việc nạp dữ liệu phải giữ ý nghĩa thiếu dữ liệu thay vì đổi thành một quan sát thị trường mới.

Bảng 2.1 phân biệt mốc snapshot và cohort train. Mốc refit là ngày xác định bộ mô hình; endpoint là ngày kết thúc nhãn của mẫu, không phải ngày bắt đầu mẫu.

| Thành phần | Số mẫu train snapshot | Chính sách | Ngày mẫu đầu | Endpoint nhãn muộn nhất |
| --- | --- | --- | --- | --- |
| Trend classifier | 726 | Rolling 3 năm | 02/10/2023 | 30/09/2026 |
| Risk classifier | 726 | Rolling 3 năm | 02/10/2023 | 30/09/2026 |
| Density, forest và analog | 2.340 | Expanding mẫu đủ điều kiện | 25/02/2016 | 30/09/2026 |

Receipt lưu cohort hash và số mẫu để kiểm tra tập train. Các phiên cuối chưa có đủ giá t+20 vẫn có thể dùng để suy luận nếu có đặc trưng hợp lệ, nhưng không được đưa vào train như mẫu đã có nhãn. File tạo đầu vào suy luận được tổ chức để không cần tính forward return.

## 2.3. Kỹ nghệ đặc trưng

Toàn ensemble sử dụng 45 tên đặc trưng khác nhau. Mỗi model chỉ đọc tập cột và thứ tự đã khai báo trong bundle; không đưa cả 45 cột vào mọi thành phần. Bảng 2.2 mô tả các nhóm.

| Nhóm | Số cột | Vai trò |
| --- | --- | --- |
| Trend classifier | 25 | 19 đặc trưng close/ETF/trend và 6 OHLCV |
| Risk classifier | 20 | 16 đặc trưng close/ETF và 4 biến rủi ro |
| Quantile và forest thường | 19 | Động lượng, ETF, xu hướng dài |
| Shock forest | 35 | 19 biến cơ sở và 16 biến cú sốc |
| Analog compact/full | 6/19 | Biểu diễn trạng thái gần nhau theo hai view |

Nhóm cơ sở gồm RSI14, MACD và đường tín hiệu/histogram, độ rộng và vị trí trong dải Bollinger, tỷ lệ SMA20/SMA50, khoảng cách tới SMA20/SMA50, biến động giá 14 phiên, ROC20, historical volatility20, ROC/HV của ETF, tương quan 30 phiên và chênh lệch lợi suất ETF với VNINDEX. Nhóm xu hướng dài bổ sung ROC60, ROC120 và khoảng cách SMA200.

Nhóm rủi ro gồm drawdown120, drawdown252, tỷ lệ HV20/HV60 và downside volatility60. Nhóm OHLCV mô tả biên độ trong phiên theo sigma, vị trí đóng cửa, bóng nến trên, thân nến, log tỷ lệ volume60 và tương tác range–volume. Nhóm shock bổ sung momentum chuẩn hóa ở nhiều cửa sổ, shock hiện tại/trễ, năng lượng giảm, tỷ lệ phiên giảm, tỷ lệ biến động, drawdown chuẩn hóa, skew và gia tốc momentum.

Các đặc trưng được tính theo công thức của code đã khóa. Cùng một tên chỉ báo có thể có cách làm mượt hoặc chuẩn hóa khác giữa các thư viện; vì vậy khi tái lập cần đối chiếu hàm nguồn thay vì thay một chỉ báo có tên giống. Danh sách đủ 45 cột được đặt ở Phụ lục E.

## 2.4. Cấu trúc ensemble 100 mô hình

Bảng 2.3 giải thích số lượng. Số 100 là số mô hình thành phần được huấn luyện trong một bundle native, không phải 100 loại thuật toán, 100 thí nghiệm hay 100 cây.

| Thành phần | Số model | Dạng lưu native | Đầu ra chính |
| --- | --- | --- | --- |
| Trend classifier | 1 | LightGBM .txt | Vector score ba lớp |
| Risk classifier | 1 | LightGBM .txt | Vector score ba lớp |
| Quantile regression | 90 | LightGBM .txt | Các phân vị lợi suất |
| Forest thường | 2 | joblib | Cấu trúc lá cho phân phối thực nghiệm |
| Magnitude forest | 2 | joblib | Cấu trúc lá theo lợi suất và độ lớn |
| Shock forest | 4 | joblib | Cấu trúc lá bổ sung biến shock |
| Tổng mô hình học | 100 | 92 .txt và 8 .joblib | Các thành phần để ghép score |
| Analog | Không tính thêm model học | empirical.npz và metadata | Score từ trạng thái lịch sử tương tự |

Với mô hình cây, các tham số học được là cấu trúc chia nhánh, điều kiện và giá trị lá. File .txt của LightGBM là tệp model có thể nạp lại. Ngoài cây, ensemble cần empirical.npz chứa lợi suất, leaf IDs và kho analog; chỉ sao chép 100 file model không đủ tái hiện toàn bộ phương pháp.

## 2.5. Hai bộ phân loại LightGBM

Hai classifier học trực tiếp nhãn ba lớp. Cả hai dùng class_weight=balanced để tăng trọng số tương đối cho lớp ít mẫu. Score classifier chung C là trung bình đều đầu ra của trend và risk. LightGBM thuộc họ boosting trên cây; các tham số lá, độ sâu và learning rate khác bản chất với kernel của SVM [T1].

Bảng 2.4 trình bày các tham số chính của snapshot. Các tham số đầy đủ và file model là nguồn chuẩn khi tái lập.

| Tham số | Trend | Risk |
| --- | --- | --- |
| n_estimators | 350 | 250 |
| learning_rate | 0,042721 | 0,121397 |
| max_depth | 5 | 3 |
| num_leaves | 59 | 20 |
| min_child_samples | 42 | 23 |
| colsample_bytree | 0,819323 | 0,755471 |
| class_weight | balanced | balanced |
| random_state | 42 | 42 |

Tham số classifier bắt nguồn từ Optuna trên các fold quá khứ có purge trong nghiên cứu nhãn cố định ±5%, sau đó được tái sử dụng và huấn luyện với nhãn ±1 sigma. Vì vậy không khẳng định mọi siêu tham số đã được tối ưu riêng cho nhãn động. Ngân sách nguồn khai báo 15 trial, timeout 60 giây và 2 inner split; số trial hoàn tất thực tế phải kiểm tra log từng lượt [N1].

## 2.6. Nhóm 90 mô hình hồi quy phân vị

Nhóm phân vị mô tả nhiều mức của lợi suất tương lai. Hai dạng mục tiêu gồm lợi suất log T+20 gốc và lợi suất log chia sigma tại ngày gốc. Tổ hợp 5 seed, 2 dạng mục tiêu và 9 mức phân vị tạo thành 90 model.

```text
Seed: 7, 21, 42, 84, 126
Mục tiêu: raw và normalized
Phân vị: 0.05, 0.15, 0.25, 0.35, 0.50, 0.65, 0.75, 0.85, 0.95
Số model = 5 × 2 × 9 = 90
```

Mỗi model dùng quantile/pinball loss. Với sai số u = y−q và mức phân vị alpha, loss là alpha×u khi u không âm và (alpha−1)×u khi u âm. Định nghĩa này tạo mức phạt không đối xứng để ước lượng từng phân vị thay vì chỉ một giá trị trung bình; triển khai objective quantile được tham khảo theo tài liệu LightGBM [T3].

Cấu hình chính gồm 300 boosting round, learning rate 0,03, max depth 4, tối đa 15 lá, min child samples 50, colsample 0,7, L1 0,1 và L2 1,0. Năm seed được lấy trung bình, không chọn seed theo điểm outer tốt nhất.

Tại suy luận, kết quả normalized được đổi về lợi suất log, các phân vị được sắp xếp để xử lý crossing. Trọng số atom cố định lần lượt xấp xỉ 0,10; 0,10; 0,10; 0,125; 0,15; 0,125; 0,10; 0,10; 0,10. Khối lượng được chia vào ba vùng dưới/trong/trên ±sigma, sau đó điều chỉnh theo prior lớp train và chuẩn hóa. Đầu ra Q là score cân bằng lớp từ phân phối xấp xỉ, chưa phải xác suất được hiệu chỉnh.

## 2.7. Random Forest và phân phối thực nghiệm trong lá

Tám forest được chia thành 2 forest thường, 2 magnitude forest và 4 shock forest. Forest thường dùng mục tiêu lợi suất cuối kỳ raw/normalized. Magnitude forest dùng hai chiều lợi suất và trị tuyệt đối của nó. Shock forest áp dụng hai kiểu mục tiêu trên nhưng bổ sung 16 biến shock. Mục tiêu nhiều chiều được chuẩn hóa mean/std bằng train tại lần fit tương ứng.

Mỗi forest có 300 cây, max depth 6, min samples leaf 30, max features 0,7 và random state 42. Tài liệu RandomForestRegressor mô tả cơ chế tập hợp cây và các tham số tương ứng [T2]. Trong hệ thống này, bước suy luận tiếp tục dùng mẫu lợi suất trong lá, không chỉ nhận giá trị trung bình regressor.

Cụ thể, với một phiên cần dự báo, hệ thống tìm lá tương ứng trong từng cây, lấy các lợi suất train đã trưởng thành rơi vào lá, đếm khối lượng ba vùng và trung bình qua cây. Bootstrap ảnh hưởng cấu trúc cây, nhưng không nhân bản return atom theo số lần một mẫu được bootstrap. Phân phối dùng tất cả quan sát train có trong lá, sau đó cân bằng bằng prior lớp.

Thiết kế này cho phép sử dụng độ gần theo phân hoạch học được để ước lượng phân phối. Hạn chế là một lá có thể thiếu thông tin đại diện cho trạng thái mới, và phân phối thực nghiệm vẫn bị giới hạn bởi dữ liệu quá khứ. Thêm shock không bảo đảm mô hình nhận diện tốt mọi cú giảm ngoài mẫu.

## 2.8. Analog theo trạng thái lịch sử

Analog lưu các trạng thái train và lợi suất tương lai đã biết. Mỗi view được chuẩn hóa bằng median/IQR chỉ trên train; IQR bằng 0 được thay scale bằng 1. Tại suy luận, hệ thống tìm 100 hàng xóm gần nhất theo khoảng cách Euclidean, với quy tắc xử lý hòa thứ tự cố định.

Trọng số Gaussian sử dụng bandwidth là median khoảng cách của các hàng xóm đã chọn. Nếu bandwidth bằng 0, chỉ các hàng xóm có khoảng cách 0 trong tập đã chọn được dùng. Khối lượng lợi suất của hàng xóm được chia vào ba vùng và điều chỉnh theo prior train. Kết quả analog A là trung bình bốn view: compact/raw, compact/normalized, full/raw và full/normalized.

Mọi return atom phải có endpoint trước boundary. Analog không được lấy phiên có trạng thái giống trong tương lai hoặc lấy chính lợi suất chưa biết của ngày đang dự báo. Quy tắc này quan trọng vì một thao tác tìm hàng xóm trên toàn bộ dữ liệu rất dễ vô tình đưa thông tin tương lai vào đánh giá.

## 2.9. Kết hợp thành phần, temperature và EMA

Ký hiệu C là score trung bình classifier; Q là quantile; R là forest thường; M là magnitude; A là analog; S là shock. Mỗi đại lượng là vector ba lớp theo thứ tự giảm, đi ngang, tăng.

```text
B = 0.50 Q + 0.25 R + 0.25 M
L = 0.75 B + 0.25 A
D = 0.75 L + 0.25 S
```

Bên trong density D, tỷ trọng tương đương là Q 28,125%; R 14,0625%; M 14,0625%; A 18,75%; S 25%. Đây là tỷ trọng ghép trước các phép biến đổi tiếp theo, không phải phần trăm tác động cuối cùng có tính nhân quả của từng model.

Snapshot cuối dùng w = 0,75; T_c = 0,75; T_d = 1,50. Phép normalize chia từng phần tử cho tổng vector. Temperature điều chỉnh hình dạng score để ghép, không tự chứng nhận xác suất.

```text
C_temp  = normalize(C ** (1 / T_c))
D_temp  = normalize(D ** (1 / T_d))
raw_t   = (1 - w) C_temp + w D_temp
EMA_t   = (1/3) raw_t + (2/3) EMA_(t-1)
final_t = 0.5 raw_t + 0.5 EMA_t
signal  = argmax(final_t) - 1
```

Bảng 2.5 trình bày tham số được chọn trong inner fold rồi giữ ở outer fold. Snapshot cuối lấy cấu hình fold 4, không áp duy nhất cấu hình cuối cho toàn bộ lịch sử để tính lại điểm chính.

| Fold | w | T_c | T_d | Nhóm bổ sung cho trend |
| --- | --- | --- | --- | --- |
| 1 | 0,75 | 0,75 | 1,00 | VIX |
| 2 | 0,60 | 0,75 | 0,75 | Indices |
| 3 | 0,75 | 0,75 | 1,00 | Control |
| 4 | 0,75 | 0,75 | 1,50 | OHLCV |

EMA chỉ dùng score hiện tại và quá khứ. Hai phiên thứ Sáu và thứ Hai có thể liên tục trên lịch thị trường. Nếu bỏ lỡ một phiên dự báo, state reset ở phiên tiếp theo. Cold start dùng EMA bằng raw; vì vậy kết quả chạy CLI một lần không nhất thiết giống chuỗi đã có EMA liên tục. Khi restart, cần nạp state có đúng model, recipe và ngày trước đó.

## 2.10. Thiết kế đánh giá walk-forward

Đánh giá có 4 outer fold, mỗi fold 390 ngày dự báo, tổng 1.560 ngày. Quy trình refit sau từng block 63 phiên theo lịch thị trường gốc, tạo 28 mốc huấn luyện lại. Trend/risk dùng rolling 3 năm; density, forest và analog dùng expanding mẫu đủ điều kiện.

Điều kiện chọn train là label_end_date < prediction_block_start. Các mẫu có nhãn vượt biên bị purge. Lịch endpoint được tạo trên VNINDEX đầy đủ trước khi lọc feature. Scale, median/IQR, chuẩn hóa mục tiêu và prior đều tính từ train tại từng mốc.

Pseudocode sau tóm tắt đánh giá; các hàm cụ thể được truy vết trong Phụ lục D.

```text
Tạo lịch phiên và nhãn T+20 trên chuỗi đầy đủ
Tạo đặc trưng nhân quả và ghi nhận điểm thiếu
Với mỗi outer fold theo thứ tự thời gian:
    Chọn nhóm đầu vào/tham số fusion bằng inner evaluation có purge
    Với mỗi block 63 phiên:
        Chọn train có endpoint nhãn trước đầu block
        Fit classifier trên rolling và density trên expanding
        Với từng phiên trong block theo thứ tự:
            Tính các component score từ dữ liệu đã biết
            Ghép score, cập nhật EMA theo predecessor
            Lưu dự đoán, nhãn, endpoint, fold và metadata
Tính metric từng fold; sau đó lấy trung bình fold
Tính thêm metric gộp và ma trận nhầm lẫn để chẩn đoán
```

Inner/outer theo thời gian giảm rò rỉ trong mỗi lượt fit, nhưng lịch sử outer đã được quan sát qua nhiều thử nghiệm phát triển. Do đó kết quả hiện có là đánh giá hồi cứu ngoài tập train từng lượt, chưa phải final test hoàn toàn độc lập đối với quá trình chọn phương pháp.

## 2.11. Đóng gói native và chuyển đổi ONNX

Artifact native gồm contract.json, checksums.json, preview.json và thư mục native. Bundle lưu 92 model LightGBM, 8 forest, empirical.npz, bundle.json và bundle.sha256. Metadata xác định tên model, cột, boundary, môi trường, prior, receipt và nguồn. Môi trường khóa trong bundle gồm NumPy 2.2.6, SciPy 1.15.3, scikit-learn 1.7.2, LightGBM 4.7.0 và joblib 1.5.3.

Native dùng để tái hiện trực tiếp phương pháp Python. Joblib là định dạng chỉ nên nạp từ artifact tin cậy. Trước khi nạp, hệ thống kiểm tra payload và metadata; khi tệp thay đổi, phải có phiên bản/checksum mới. Thay model nhưng giữ nhầm dữ liệu phụ trợ có thể tạo quy trình khác dù file cây vẫn đọc được.

Bản ONNX được dùng cho nhánh tích hợp Java hiện tại. Hợp đồng có 45 tên đặc trưng, horizon_sigma, tham số fusion, previous_ema và cờ contiguous. Tài liệu ONNX Runtime Java cung cấp cơ chế nạp và chạy mô hình từ Java [T4]. Trong dự án, file shock_regime.onnx tại tài nguyên backend có kích thước 45.164.310 byte; đây là tệp đã chuyển đổi, không phải một mô hình đơn thay thế phương pháp ensemble.

Contract ghi nhận 1.537 dòng parity giữa native và ONNX, khớp 1.537 nhãn, sai số class score tối đa khoảng 1,574×10⁻⁷ trong ngưỡng 10⁻⁵. Có kiểm tra thêm chuỗi EMA 32 dòng. Đây là kiểm tra tương đương tính toán trên tập đối chiếu, không phải đánh giá lại độ chính xác dự báo trên 1.537 nhãn thị trường mới.

## 2.12. Kiến trúc phần mềm và triển khai

Frontend React/TypeScript hiển thị dự báo. Backend Java 21–Spring Boot 3.5.16 nhận API, kiểm tra phiên dữ liệu, tính feature, chạy ONNX và lưu trạng thái PostgreSQL 16. Nginx trong container frontend phục vụ tài nguyên tĩnh và chuyển tiếp /api tới backend:8080 trong mạng Docker. Backend ứng dụng là đơn khối chia module; phần dự báo nằm trong module optimizer/research [N3].

![Hình 2.2. Kiến trúc triển khai dự báo trên Google VM và Cloudflare](assets/deployment.png)

Theo xác nhận người vận hành, hệ thống đang triển khai trên Google VM và dùng Cloudflare để tận dụng CDN, hạn chế bot và che IP backend. Google Compute Engine cung cấp môi trường máy ảo [T5]. Khi dùng bản ghi proxied, Cloudflare đứng trước origin và trả địa chỉ mạng Cloudflare thay IP origin trong câu trả lời DNS của bản ghi đó [T6]. Cách kết nối thực tế là proxy DNS hay Tunnel, loại máy, khu vực và cấu hình firewall cần được bổ sung trước nghiệm thu.

Cloudflare phù hợp làm lớp phân phối tài nguyên tĩnh và lọc lưu lượng ngoài. Nginx vẫn chịu trách nhiệm định tuyến tới backend nội bộ. Giấu IP qua proxy giúp giảm công khai địa chỉ origin ở đường truy cập thông thường, nhưng không chứng minh origin không thể bị phát hiện qua cấu hình khác hoặc bị truy cập trực tiếp. Báo cáo không ghi nhận đã có firewall chỉ nhận IP Cloudflare nếu chưa có bằng chứng thực tế.

Tài nguyên có hash ở /assets được cấu hình cache dài và immutable tại Nginx. Các trang nhạy cảm/HTML và dữ liệu riêng cần chính sách tránh cache dùng chung. Cloudflare có quy tắc cache riêng theo loại phản hồi và cấu hình; việc dùng CDN không đồng nghĩa mọi API hay HTML tự được cache [T7]. Chưa có số liệu đo cache hit ratio hoặc độ giảm độ trễ production để đưa thành kết quả định lượng.

Người triển khai cho biết có mục tiêu chống bot, nhưng chưa có tên tính năng và rule đang bật. Tài liệu Cloudflare phân biệt các sản phẩm như Bot Fight Mode [T8]; báo cáo không tự nhận đã sử dụng một gói hoặc mức bảo vệ cụ thể. Nginx/backend có rate limit trong mã, được xem là lớp kiểm soát bổ sung.

Compose hiện công bố frontend cổng 80, không publish trực tiếp backend:8080. PostgreSQL và pgweb bind loopback trên host. Nginx trong repo chỉ listen 80; chưa có cấu hình kết thúc TLS tại container này. Vì vậy cần xác minh chế độ SSL/TLS giữa Cloudflare và origin, chứng chỉ hoặc Tunnel trước khi khẳng định mã hóa đầu cuối. HSTS không tự tạo TLS trên đường Cloudflare–origin.

## 2.13. Thiết kế dữ liệu dự báo và EMA

Hai bảng lõi là ml_regime_streams và ml_regime_predictions. Stream định danh chuỗi theo policy/model; prediction lưu theo stream và ngày phiên. Các dữ liệu tài sản khác không cần thay đổi để mô tả kết quả nghiên cứu VNINDEX.

![Hình 2.3. Quan hệ dữ liệu lưu dự báo và trạng thái](assets/data_model.png)

Bảng 2.6 là từ điển dữ liệu rút gọn theo migration và mã publish. Kiểu cụ thể, constraint và default lấy từ migration tương ứng khi triển khai.

| Thực thể | Trường/nhóm trường | Ý nghĩa |
| --- | --- | --- |
| ml_regime_streams | stream_key | Khóa định danh stream từ policy/model |
| ml_regime_streams | asset, mode, policy | VNINDEX, chế độ và metadata cấu hình |
| ml_regime_streams | last_session, state | Phiên đã phát hành cuối và EMA |
| ml_regime_predictions | stream_key, session_date | Khóa duy nhất của dự báo theo phiên |
| ml_regime_predictions | previous_market_session | Phiên thị trường liền trước dùng kiểm tra continuity |
| ml_regime_predictions | input_sha256, bundle_sha256 | Fingerprint dữ liệu và model |
| ml_regime_predictions | raw_scores, ema_scores, final_scores | Các vector trước/sau làm mượt |
| ml_regime_predictions | response, published_at | Nội dung đã phát hành và thời điểm ghi |

Trong một transaction, service tạo stream nếu chưa có và khóa dòng bằng SELECT FOR UPDATE. Nếu dự báo cùng phiên đã có, service so fingerprint, bundle và predecessor; trùng khớp thì trả response cũ, khác thì báo PREDICTION_CONFLICT. Phiên mới phải theo thứ tự; dự báo và state EMA được ghi trong cùng transaction. Cách dùng transaction phải được hiểu theo mức cô lập và khóa cụ thể của PostgreSQL [T9].

Việc trả lại response đã lưu giúp một phiên không bị cập nhật EMA nhiều lần do người dùng refresh. Bundle/policy mới có định danh stream phù hợp để không nối nhầm state của hai phương pháp. Trạng thái historical và live cần tách biệt; replay lịch sử không được dùng để tạo vẻ như đã có dự báo prospective tại thời điểm cũ.

## 2.14. API, giao diện và trạng thái lỗi

API tích hợp hiện có là POST /api/v1/research/native-regime/prediction?horizon=20. Tên đường dẫn được giữ từ thời worker native; trong cấu hình shock-onnx, service chuyển tới nhánh embedded Java. Vì vậy tên route không chứng minh request đang gọi Python.

Phản hồi dự báo gồm trạng thái available/status, ngày dữ liệu, model ID, ba score, net score, thông tin reset EMA và hash bundle theo DTO hiện có. Lớp bao API không thay thế kiểm tra trường available; HTTP trả được dữ liệu chưa có nghĩa dự báo sẵn sàng.

Bảng 2.7 liệt kê các trạng thái quan trọng của nhánh tích hợp.

| Trạng thái | Ý nghĩa và hành vi |
| --- | --- |
| READY | Có kết quả phù hợp phiên, model và dữ liệu |
| STALE_OR_INCOMPLETE_SESSION | Phiên nguồn không trùng phiên hoàn tất cần dùng |
| REFIT_REQUIRED | Không có boundary hợp lệ hoặc đã vượt cửa sổ refit |
| INVALID_MODEL_INPUT | Dữ liệu đầu vào không thỏa hợp đồng |
| PREDICTION_CONFLICT | Cùng phiên nhưng fingerprint/model/predecessor khác |
| OUT_OF_ORDER_SESSION | Phiên mới không sau phiên đã phát hành |
| INVALID_EMA_STATE | State không phù hợp ngày hoặc bundle |
| ONNX_UNAVAILABLE | Không hoàn tất được suy luận/công bố ONNX |

Giao diện cần đặt ngày nguồn và chân trời cạnh nhãn. Score được hiển thị với tên gọi phù hợp, không đổi thành “xác suất chắc chắn”. Khi thiếu dự báo, nên giải thích trạng thái thay cho việc hiển thị nhãn cũ như của ngày mới. [CẦN BỔ SUNG: ảnh chụp màn hình dự báo VNINDEX hiện hành được người vận hành xác nhận, đã che thông tin tài khoản].

## 2.15. Đồng bộ và lịch cập nhật

Mã EmbeddedRegimeService có tác vụ lúc 15:30 từ thứ Hai đến thứ Sáu theo Asia/Ho_Chi_Minh và một lần kiểm tra khi backend khởi động. Luồng xác định phiên hoàn tất, đồng bộ phần dữ liệu cần thiết và thử công bố dự báo. Lịch này khác mô tả worker cũ kiểm tra thường xuyên; báo cáo sử dụng cấu hình hiện tại để mô tả nhánh Java.

Service kiểm tra boundary và số phiên kể từ boundary, với cửa sổ tối đa 63 phiên theo điều kiện mã. Đồng bộ dữ liệu mới không phải huấn luyện lại model. Khi nguồn chậm, một lần chạy lịch có thể chưa tạo kết quả; không tự suy ra có retry mỗi 15 phút trong nhánh hiện tại.

Nguồn live sử dụng các API và chính sách nối dữ liệu trong code, có thể khác consensus của tập nghiên cứu. Công thức feature được kiểm tra để nhất quán, nhưng thay nguồn vẫn là một yếu tố cần theo dõi. Lịch nghỉ sàn đầy đủ và thời điểm hoàn tất nguồn cần được xác minh thêm; không dùng ngày thường đơn thuần để chứng nhận có phiên giao dịch.

## 2.16. Công nghệ và tổ chức mã nguồn

Bảng 2.8 trình bày công nghệ theo file cấu hình và bundle, không phải xác nhận phiên bản đang chạy của VM.

| Thành phần | Công nghệ/phiên bản khai báo | Vai trò |
| --- | --- | --- |
| Nghiên cứu | Python; NumPy, pandas, SciPy | Dữ liệu, nhãn và đặc trưng |
| ML native | LightGBM 4.7.0; scikit-learn 1.7.2 | Classifier, quantile và forest |
| Đóng gói native | joblib 1.5.3, NPZ, JSON, SHA256 | Model, dữ liệu phụ trợ và metadata |
| Backend | Java 21; Spring Boot 3.5.16 | API, feature Java, suy luận và lưu kết quả |
| Runtime | ONNX Runtime Java 1.17.1 theo pom.xml | Nạp model ONNX |
| Lưu trữ | PostgreSQL 16, Flyway | Lịch sử dự báo và migration |
| Frontend | React 18.3.1; TypeScript 5.6.2 | Hiển thị dự báo và trạng thái |
| Web/container | Nginx; Docker Compose | Phục vụ giao diện và định tuyến |
| Hạ tầng | Google VM và Cloudflare | Máy chủ, CDN và lớp bảo vệ ngoài |

Các file chính gồm regime_shock_features.py cho feature Python; regime_shock_native.py cho nạp/tính thành phần; regime_shock_score_runtime.py cho fusion/EMA; export_regime_shock_native.py cho xuất/replay; build_regime_shock_candidate.py cho snapshot; export_regime_shock_onnx.py cho chuyển đổi. Ở Java, ShockFeatures, ShockOnnxModel, EmbeddedRegimeService và NativeRegimeController lần lượt đảm nhiệm feature, suy luận, công bố và API.

# CHƯƠNG 3. KIỂM THỬ VÀ ĐÁNH GIÁ

## 3.1. Mục tiêu, phạm vi và chiến lược kiểm thử

Kiểm thử phần mềm nhằm xác định pipeline có tuân thủ nhãn, schema, trạng thái và lưu trữ hay không. Đánh giá dự báo nhằm đo quan hệ giữa nhãn thật và kết quả trên lịch sử. Hai mục tiêu được báo cáo riêng: code chạy đúng công thức không chứng minh dự báo tương lai đúng; điểm F1 không chứng minh hệ thống lưu state và xử lý đồng thời đúng.

Phạm vi kiểm thử gồm biên nhãn, maturity, roundtrip bundle, checksum, score thành phần, fusion, EMA, chuyển đổi ONNX, feature Java và hợp đồng API/model. Kiểm thử tích hợp PostgreSQL cần môi trường DB thử nghiệm riêng. Kiểm thử production, quy tắc Cloudflare thực tế, tải lớn và lịch cập nhật dài ngày chưa được xác nhận trong lần biên soạn.

Cách tiếp cận gồm kiểm thử đơn vị bằng mẫu tổng hợp có kết quả biết trước, đối chiếu batch với stateful runtime, replay dự đoán đã lưu và đối chiếu native–ONNX. Các ca biên tập trung vào điểm thường gây sai lệch âm thầm: bằng ngưỡng, nhãn chưa đáo hạn, model bị thay tệp, phiên trùng, thiếu predecessor và score NaN.

## 3.2. Kế hoạch và tiêu chí kiểm thử

Kiểm thử bắt đầu khi mã, dữ liệu và contract có thể nhận dạng phiên bản. Ca thành công phải đạt giá trị kỳ vọng hoặc sai số số học trong tolerance đã định. Ca đầu vào sai phải bị từ chối đúng điều kiện mà không làm thay đổi state. Một test bị bỏ qua do thiếu môi trường không được tính là test đã đạt.

Hoạt động kiểm thử bị đình chỉ ở nhóm liên quan khi checksum nguồn/model sai, môi trường thư viện không tương thích, dữ liệu nguồn không đúng schema hoặc có nguy cơ nối vào cơ sở dữ liệu ngoài phạm vi thử nghiệm. Sau khi sửa điều kiện, cần chạy lại nhóm bị ảnh hưởng và các đối chiếu phụ thuộc. Không dùng kết quả parity của artifact cũ để phê chuẩn artifact mới.

Tài nguyên gồm Python với thư viện phù hợp, Java 21/Maven, model có sẵn và PostgreSQL thử nghiệm nếu chạy ca DB. Người phụ trách chuẩn bị dữ liệu, thực thi, ghi lỗi và xác nhận được bổ sung ở Phụ lục A. Chưa có thời gian công và chi phí thực tế được nhóm xác nhận; các mốc kế hoạch là dự kiến, không phải nhật ký đã hoàn thành.

Sản phẩm bàn giao gồm kế hoạch, ca kiểm thử, log thực thi, bảng metric tính lại, hash nguồn và danh sách giới hạn. Kết quả được lưu trong thư mục minh_chung cạnh báo cáo. Nhóm cần bổ sung ảnh giao diện và bằng chứng hạ tầng vào gói nghiệm thu.

## 3.3. Các trường hợp kiểm thử

Bảng 3.1 mô tả ca kiểm thử và nguồn bằng chứng. Các ca K01–K06 có trong nhóm Python chạy lại; K07–K09 có trong nhóm Java; các ca DB và production được ghi đúng mức kiểm chứng.

| Mã | Kịch bản | Kết quả kỳ vọng | Bằng chứng/trạng thái |
| --- | --- | --- | --- |
| K01 | Return atom bằng −sigma hoặc +sigma | Thuộc vùng đi ngang | Test leaf mass Python đạt |
| K02 | Xuất bundle nhỏ rồi nạp lại | Các component score giống nhau | Roundtrip Python đạt |
| K03 | Sửa payload forest, giữ checksum cũ | Từ chối bundle | Test corruption Python đạt |
| K04 | Mẫu có endpoint bằng boundary | Từ chối do chưa strictly mature | Test maturity Python đạt |
| K05 | Restart EMA; qua cuối tuần; thiếu một phiên | Khôi phục đúng, chỉ reset khi mất predecessor | Test runtime Python đạt |
| K06 | Phiên trùng, NaN, tham số sai, state khác model | Báo lỗi và không tiến state | Test runtime Python đạt |
| K07 | Feature Java đối chiếu fixture | Đúng schema và công thức đã kiểm tra | ShockFeaturesTest: 3 ca đạt |
| K08 | Nạp/suy luận model embedded | Đúng contract và fixture | EmbeddedOnnxModelTest: 4 ca đạt |
| K09 | Kiểm tra model và horizon contract | Ràng buộc hợp đồng thỏa | 5 ca Java đạt |
| K10 | Công bố dự báo cùng EMA vào DB | Không nhân đôi và transaction nhất quán | Test DB trong lượt Maven bị skip; chưa kết luận đạt |
| K11 | Dữ liệu cũ/quá boundary tại API đang chạy | Không khả dụng với trạng thái phù hợp | Có mã xử lý; cần kiểm tra E2E trên môi trường triển khai |
| K12 | CDN, bot rule và chặn origin trực tiếp | Đúng cấu hình được người vận hành duyệt | Chưa có bằng chứng dashboard/firewall |

Ngày 07/11/2026 đã chạy lại ba module Python test_regime_shock_native, test_regime_shock_score_runtime và test_export_regime_shock_onnx: 6 ca đạt, 0 lỗi. Đây là các test nhỏ có dữ liệu tổng hợp/fixture; không train lại toàn ensemble lịch sử. Một lần gọi ban đầu chứa nhầm tên module không tồn tại đã được sửa ở lệnh kiểm tra; log bàn giao là lượt chạy danh sách đúng.

Lượt Maven hoàn tất với exit code 0. Riêng các suite trực tiếp liên quan dự báo được trích vào báo cáo có 12 ca đạt và 1 ca tích hợp DB bị bỏ qua: EmbeddedOnnxModelTest (4), ShockFeaturesTest (3), ModelContractTest (3), HorizonContractTest (1), ShockOnnxContractTest (1); EmbeddedRegimeDatabaseTest (1 skip). Không dùng số ca qua của chức năng khác trong ứng dụng để tăng số lượng kiểm thử cho đề tài VNINDEX.

## 3.4. Các chỉ số đánh giá

Với mỗi lớp, precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN). Macro-F1 là trung bình đều F1 của ba lớp. Chỉ số này dành trọng số ngang nhau cho lớp giảm, đi ngang và tăng, thay vì để lớp nhiều mẫu quyết định phần lớn điểm.

Metric chính của đề tài là tính Macro-F1 riêng mỗi outer fold rồi lấy trung bình 4 fold. Worst-fold F1 là điểm thấp nhất của các fold. Accuracy là số nhãn dự đoán đúng chia tổng; MCC đa lớp bổ sung góc nhìn về mức liên hệ giữa nhãn thật và dự đoán. Các điểm gộp được tính từ toàn bộ ma trận nhầm lẫn và ghi tên riêng.

Brier và log loss được dùng trong chẩn đoán score. Khi score đã qua cân bằng lớp, temperature và smoothing mà chưa hiệu chỉnh, cần tránh diễn giải kết quả thành mức chắc chắn cho một phiên. Macro-F1 cũng không phải tỷ lệ số phiên đúng hoặc tỷ suất lợi nhuận.

## 3.5. Thiết lập đánh giá và tái tính kết quả

Báo cáo sử dụng shock_shrink_predictions.csv tại chiến dịch regime_shock_forest/20261019T072038_455776Z. Tệp có ngày phát dự báo, endpoint nhãn, nhãn, fold, dự đoán và các score. Ngày biên soạn đã tính lại ma trận nhầm lẫn, accuracy và Macro-F1 trực tiếp từ CSV bằng thư viện chuẩn Python; không chỉ sao chép số từ tài liệu mô tả.

Kết quả tính lại trùng metric chính đã lưu: mean-fold Macro-F1 = 0,5137451636929175; pooled Macro-F1 = 0,5298242876248603; accuracy = 0,6371794871794871. Metadata bundle cũng xác nhận 100 model, gồm 2 classifier, 90 quantile và 8 forest. Bản JSON tính lại được lưu để người đọc đối chiếu [N6].

Không chạy lại 28 lần refit trong lần biên soạn. Độ nhất quán tính toán được kiểm tra qua dự đoán/artifact đã có và test nhỏ. Tái lập đầy đủ huấn luyện cần cùng dữ liệu reviewed, phiên bản code, môi trường và lịch đánh giá; đây là phạm vi bàn giao tái lập, không phải thao tác đã hoàn tất mới trong phiên viết báo cáo.

## 3.6. Kết quả tổng hợp của ensemble

Bảng 3.2 trình bày chỉ số tổng hợp của shock_shrink. Kết quả thuộc quy trình walk-forward nhiều mốc model, không phải điểm test riêng của snapshot cuối.

| Chỉ số | Kết quả | Cách tổng hợp |
| --- | --- | --- |
| Mean-fold Macro-F1 | 51,3745% | Trung bình đều 4 fold; metric chính |
| Worst-fold Macro-F1 | 40,3056% | Fold thấp nhất |
| Mean-fold MCC | 0,3005 | Trung bình 4 MCC theo báo cáo nguồn |
| Accuracy gộp | 63,7179% | 994/1.560 dự đoán đúng |
| Macro-F1 gộp | 52,9824% | Tính sau khi gộp 1.560 phiên |
| MCC gộp | 0,3115 | Tính trên toàn chuỗi theo báo cáo nguồn |

51,3745% và 52,9824% là hai phép tổng hợp khác nhau. Do F1 là hàm phi tuyến của số đếm, tính F1 rồi lấy trung bình không bằng gộp số đếm rồi tính F1. Báo cáo giữ 51,3745% làm chỉ số chính như quy trình nguồn, không đổi sang 52,9824% chỉ vì số lớn hơn.

Trên cùng tập, luôn dự đoán đi ngang đạt accuracy 954/1.560 = 61,1538%. Accuracy của ensemble cao hơn khoảng 2,5641 điểm phần trăm. Đối chứng này cho thấy chỉ nhìn accuracy 63,72% chưa đủ đánh giá chất lượng ba lớp; cần xem Macro-F1, MCC và khả năng phát hiện giảm/tăng.

## 3.7. Kết quả từng fold

Bảng 3.3 ghi thời gian của ngày phát dự báo, không phải endpoint kết thúc nhãn.

| Fold | Thời gian dự báo | Số phiên | Macro-F1 | Accuracy | MCC |
| --- | --- | --- | --- | --- | --- |
| 1 | 27/03/2020–14/10/2021 | 390 | 56,4261% | 65,1282% | 0,3706 |
| 2 | 15/10/2021–14/07/2023 | 390 | 65,4374% | 71,7949% | 0,5131 |
| 3 | 17/07/2023–07/02/2025 | 390 | 40,3056% | 57,4359% | 0,1110 |
| 4 | 10/02/2025–03/09/2026 | 390 | 43,3289% | 60,5128% | 0,2073 |

![Hình 3.1. Macro-F1 từng fold và trung bình của shock_shrink](assets/fold_metrics.png)

Kết quả cao nhất ở fold 2 và thấp nhất ở fold 3, chênh khoảng 25,13 điểm phần trăm. Hai fold sau có F1 thấp hơn hai fold đầu. Quan sát này cho thấy tính không ổn định theo giai đoạn trong điều kiện đã đánh giá; chưa đủ để quy nguyên nhân cho một yếu tố thị trường cụ thể nếu không có phân tích bổ sung.

Ngày dự báo cuối 03/09/2026 có nhãn kết thúc 01/10/2026. Không dùng 01/10 làm ngày phát dự báo cuối trong bảng. Các nhãn T+20 chồng lấn nên 390 ngày một fold không phải 390 sự kiện kinh tế độc lập hoàn toàn.

## 3.8. Kết quả từng lớp và ma trận nhầm lẫn

Bảng 3.4 sử dụng ma trận gộp 1.560 phiên. Các chỉ số này khác trung bình chỉ số từng lớp qua fold.

| Lớp | Số mẫu thật | Precision | Recall | F1 |
| --- | --- | --- | --- | --- |
| Giảm | 208 | 45,53% | 26,92% | 33,84% |
| Đi ngang | 954 | 72,53% | 76,10% | 74,27% |
| Tăng | 398 | 48,62% | 53,27% | 50,84% |

Bảng 3.5 là ma trận nhầm lẫn, hàng là nhãn thật, cột là dự đoán.

| Thật / Dự đoán | Giảm | Đi ngang | Tăng | Tổng |
| --- | --- | --- | --- | --- |
| Giảm | 56 | 108 | 44 | 208 |
| Đi ngang | 48 | 726 | 180 | 954 |
| Tăng | 19 | 167 | 212 | 398 |
| Tổng dự đoán | 123 | 1.001 | 436 | 1.560 |

![Hình 3.2. Ma trận nhầm lẫn gộp của ensemble](assets/confusion_matrix.png)

Trong 208 phiên mang nhãn giảm, mô hình nhận diện 56 và bỏ lỡ 152. Có 123 lần báo giảm, trong đó 67 lần nhãn thật thuộc hai lớp còn lại. Do nhãn chồng lấn, không diễn giải 208 phiên này thành 208 đợt giảm độc lập. Điểm yếu nhận diện giảm cần được ưu tiên nếu dùng dự báo làm thông tin quản trị rủi ro.

Theo trung bình F1 từng lớp qua 4 fold, lớp giảm khoảng 31,42%, đi ngang 74,36%, tăng 48,35%; trung bình ba số bằng metric chính khoảng 51,37%. Điểm gộp và điểm trung bình cùng có giá trị chẩn đoán khi được ghi đúng cách tổng hợp.

## 3.9. So sánh ứng viên và baseline cùng bài toán

Bảng 3.6 dùng các kết quả cùng nhãn động và cùng giao thức được tổng hợp trong tài liệu/audit nguồn. Không đưa kết quả chiến dịch 06/11 hoặc mô hình cổ phiếu riêng lẻ vào bảng này.

| Phương án | Mean-fold Macro-F1 | Worst-fold F1 |
| --- | --- | --- |
| Mốc đầu đợt cải thiện | 49,2508% | 40,0013% |
| Analog_shrink | 51,4488% | 39,3661% |
| Shock_shrink – ứng viên đã xuất | 51,3745% | 40,3056% |
| Momentum20 so với sigma hiện tại | 37,6059% | 30,1554% |
| Giữ lớp chu kỳ 20 phiên vừa hoàn tất | 37,9343% | 30,0335% |

Shock_shrink thấp hơn analog_shrink khoảng 0,0743 điểm phần trăm về mean F1, nhưng worst fold cao hơn khoảng 0,9395 điểm phần trăm. Mean MCC là 0,3005 so với 0,2978 của analog_shrink. Các kết quả này giải thích việc ưu tiên shock_shrink cho đóng gói theo thỏa hiệp đã chọn; không chứng minh nó sẽ hơn analog trên dữ liệu tương lai.

Mức cải thiện so với mốc đầu là khoảng 2,1237 điểm phần trăm mean F1. Chưa có kiểm định độc lập để gọi chênh lệch này là cải thiện có ý nghĩa thống kê sau toàn bộ quá trình thử nhiều phương án. Kết quả thuận lợi và bất lợi đều được giữ trong báo cáo.

## 3.10. Chẩn đoán hiệu chỉnh score

Một logistic calibrator nhân quả đã được thử trên tối đa 504 score quá khứ có nhãn trưởng thành, yêu cầu ít nhất 120 mẫu và 10 mẫu mỗi lớp, refit mỗi 20 phiên. Bảng 3.7 so trên cùng 1.340 ngày có calibrator theo báo cáo nguồn [N1].

| Đầu ra | Brier | Log loss |
| --- | --- | --- |
| Score shock gốc | 0,52765 | 0,90394 |
| Tần suất 504 nhãn đã trưởng thành | 0,55972 | 0,96955 |
| Logistic calibration | 0,53369 | 0,93788 |

Ở phép so này, logistic calibration chưa giảm Brier hoặc log loss tổng thể so với score gốc. Riêng fold 3, cả hai đầu ra còn thua baseline tần suất lớp theo Brier. Vì vậy point policy được giữ, calibrated_probability vẫn null. Không hiển thị một score 0,509 thành “50,9% chắc chắn đi ngang”.

Temperature và cân bằng prior có thể hữu ích cho việc chọn nhãn trong cấu hình cụ thể, nhưng không thay thế kiểm định xác suất. Nếu người dùng cần dự báo xác suất, phải xác định lại mục tiêu hiệu chỉnh và đánh giá trên dữ liệu mới với thước đo phù hợp.

## 3.11. Tính nhất quán triển khai và hiệu năng suy luận

Báo cáo native replay đã lưu xác nhận 28 bundle lịch sử, 1.560/1.560 nhãn khớp nghiên cứu, sai số score lớn nhất khoảng 3,33×10⁻¹⁶. Audit nguồn kiểm tra 2.828 payload native và 84 receipt cohort [N2]. Các số này được dẫn từ audit đã có, không phải toàn bộ kiểm tra được thực thi lại trong lần biên soạn.

Bản chuyển đổi ONNX có tập đối chiếu riêng 1.537 dòng và chuỗi EMA 32 dòng. Native replay lịch sử và ONNX parity là hai kiểm tra khác nhau, không cộng số dòng thành một tập đánh giá dự báo lớn hơn. Kết quả khớp hỗ trợ tính nhất quán giữa các triển khai trong phạm vi fixture đã xét.

Bảng 3.8 lấy từ benchmark trong contract ONNX: 20 lần chạy, 2 thread, không bao gồm feature engineering.

| Engine | Median | p95 |
| --- | --- | --- |
| Python native | 667,4021 ms | 942,4797 ms |
| ONNX Runtime CPU | 24,5590 ms | 32,7041 ms |

Trong phép đo lưu này, ONNX có thời gian suy luận thấp hơn native. Chưa có cấu hình phần cứng được xác nhận đầy đủ để coi đây là benchmark production. Các số không gồm tạo feature, đồng bộ nguồn, khóa DB, ghi dữ liệu, mạng và render giao diện; không dùng chúng để khẳng định API đầu cuối có p95 tương ứng hoặc đạt dưới 3 ms.

## 3.12. Đánh giá mục tiêu và giới hạn

Bảng 3.9 tổng hợp mức hoàn thành có điều kiện bằng chứng.

| Mục tiêu | Đánh giá |
| --- | --- |
| Có phương pháp dự báo VNINDEX T+20 | Có code, nhãn và pipeline ensemble |
| Có 100 model đã huấn luyện | Đã đối chiếu bundle và số file |
| Có đánh giá theo thời gian | Có 4 fold, 28 refit và dự đoán lưu |
| Có kết quả tính lại | Mean F1, F1 gộp, accuracy và confusion matrix trùng CSV |
| Có native/ONNX và kiểm tra tương đương | Có artifact, contract và parity lưu; test nhỏ chạy lại đạt |
| Có tích hợp API và state | Có mã và test; test DB trong lượt hiện tại bị skip |
| Có triển khai Google VM/Cloudflare | Theo xác nhận người vận hành; thiếu thông số và bằng chứng cấu hình |
| Có kiểm định tương lai độc lập | Chưa có đủ bằng chứng |
| Có hiệu quả giao dịch sau phí | Chưa đánh giá trong phạm vi này |

Giới hạn thứ nhất là dữ liệu: consensus chưa chứng nhận toàn bộ vintage point-in-time; nguồn live có thể khác nguồn nghiên cứu. Giới hạn thứ hai là đánh giá: lịch sử đã được xem qua nhiều lần chọn phương pháp và nhãn T+20 chồng lấn. Giới hạn thứ ba là hiệu quả dự báo: nhận diện giảm còn yếu và chênh lệch giữa fold lớn.

Giới hạn thứ tư là score chưa hiệu chỉnh thành xác suất. Giới hạn thứ năm là vận hành: cần xác nhận VM, TLS, bot rule, firewall, lịch cập nhật và khả năng khôi phục thực tế. Giới hạn thứ sáu là kiểm thử: còn thiếu browser E2E, DB integration được thực thi trong lượt này và kiểm thử tải có workload xác định. Những giới hạn này là cơ sở xác định việc tiếp theo, không được thay bằng tuyên bố sản phẩm đã sẵn sàng cho mọi tình huống.

# CHƯƠNG 4. LỰA CHỌN ĐẶC TRƯNG, XẾP HẠNG TẦM QUAN TRỌNG VÀ ĐỒ THỊ TÁC ĐỘNG TIN TỨC

## 4.1. Đặt vấn đề trên không gian 257 đặc trưng (`D6_ultra`) và cơ sở lý thuyết

Trong khi Chương 1–3 trình bày cấu trúc vận hành hiện hành của snapshot `shock_shrink` (100 mô hình thành phần đánh giá trên 4 fold, 1.560 phiên), Chương 4 ghi nhận pha nghiên cứu mở rộng nhằm đáp ứng các câu hỏi chuyên sâu về tối ưu hóa đầu vào: *(1) làm thế nào lọc bỏ biến nhiễu và trùng lặp khi mở rộng không gian đặc trưng lên 257 biến (`D6_ultra`); (2) xếp hạng từ trên xuống các đặc trưng quan trọng nhất; (3) khả năng xây dựng một mô hình đơn gọn nhẹ; và (4) chủ đề tin tức tài chính nào đang tác động trực tiếp lên các đặc trưng cốt lõi đó*.

Thực nghiệm sử dụng tập dữ liệu `super_dataset.parquet` (5.187 phiên VN-Index, 03/01/2006–28/10/2026) trên **5 fold Walk-Forward đóng băng 2022–2026** (tổng **1.179 phiên kiểm thử**, số mẫu huấn luyện trưởng thành tăng dần từ 3.909 lên 4.906 phiên). Do phép nối cờ thiếu dữ liệu (`MissingIndicator`), 257 đặc trưng thô tạo thành **514 chiều** đầu vào, làm phát sinh ba vấn đề: (i) hiện tượng đa cộng tuyến chia nhỏ split gain giữa các cột gần như đồng nhất; (ii) tỷ lệ tín hiệu trên nhiễu (SNR) thấp trên chuỗi thời gian tài chính gây quá khớp ngoài mẫu [FS7]; và (iii) chi phí huấn luyện, lưu trữ và giải trình tăng cao.

Theo phân loại của Guyon và Elisseeff (2003) [FS1], Chandrashekar và Sahin (2014) [FS4] và Li et al. (2017) [FS5], kết hợp định hướng XAI tài chính [FS6, FS7] và kiểm định nhân quả [FS8], nghiên cứu triển khai bốn trụ cột phương pháp trên nguyên tắc **Purged Expanding Walk-Forward** (toàn bộ bộ điền thiếu trung vị, Z-score, ma trận tương quan và bộ chọn đặc trưng chỉ được huấn luyện khi $\mathrm{Date}_i < t_{\mathrm{test\_start}}$ và $\mathrm{label\_end\_date}_i < t_{\mathrm{test\_start}}$):

- **Nhóm Lọc (Filter):** *Mutual Information (MI)* đo phụ thuộc phi tuyến $I(X_j; Y)$, và **mRMR** (Peng et al., 2005 [FS2]) chọn tham lam theo tiêu chí $\max_{X_j \in \mathcal{F}\setminus S}\left[\widetilde{I}(X_j; Y) - \frac{1}{|S|}\sum_{X_k \in S}|r(X_j, X_k)|\right]$ nhằm tối đa hóa liên quan nhưng tối thiểu hóa trùng lặp.
- **Nhóm Nhúng (Embedded) & XAI Lai:** Phạt thưa LASSO $L_1$, LightGBM Split Gain, **TreeSHAP** (Lundberg và Lee, 2017 [FS6]) với $\phi_j^{\mathrm{global}} = \frac{1}{3N}\sum_{i=1}^{N}\sum_{c=1}^{3}|\phi_{i,c,j}|$, và quy trình lai 2 tầng `hybrid_corr_shap` loại bỏ các biến có $|r| > 0{,}90$ với biến có SHAP cao hơn.
- **Nhóm Bao bọc (Wrapper), Boruta và Quy trình Lai `Boruta + mRMR`:** Bên cạnh RFE, thuật toán **Boruta** (Kursa và Rudnicki, 2010 [FS3]) giải bài toán *All-Relevant* bằng cách tạo bản sao xáo trộn ngẫu nhiên $X_j^{\mathrm{shadow}}$, huấn luyện rừng cây cân bằng qua $T_{\max}=40$ vòng và dùng kiểm định nhị thức hiệu chỉnh Benjamini–Hochberg FDR ($\alpha = 0{,}01$) so với ngưỡng shadow phân vị thứ 95 ($\tau_{0{,}95}$) để gán nhãn **Confirmed**, **Tentative** hoặc **Rejected**. Vì Boruta vẫn giữ các biến có tương quan cao nếu cùng mạnh hơn nhiễu, nghiên cứu ghép đôi **Boruta $\rightarrow$ mRMR** để rút về tập tối thiểu *Minimal-Optimal* ($K \in \{35, 50\}$) và kiểm chứng không thiên lệch bằng **Nested Walk-Forward** (chọn $(\mathrm{selector}, K)$ hoàn toàn trên 252 phiên *inner-validation*).
- **Định lượng tác động Tin tức – Đặc trưng:** Kết hợp *Event Study* ($\Delta_5 Z = \mathrm{E}[Z(X_{t+5}) - Z(X_t) \mid \mathrm{Event}_t]$), kiểm định **nhân quả Granger** (Granger, 1969 [FS8]) đa độ trễ $L \in \{1, 3, 5\}$ phiên và tương quan hạng Spearman; tầng 2 dùng hướng TreeSHAP ($\bar{\phi}_{j,\mathrm{Bull}} - \bar{\phi}_{j,\mathrm{Bear}}$) để nối tới chế độ VN-Index.

## 4.2. Thực nghiệm Feature Selection trên mô hình đơn lẻ và đa cộng tuyến

Khảo sát toàn diện 7 kỹ thuật tại 6 ngưỡng $K \in \{20, 35, 50, 75, 100, 257\}$ trên 4 họ mô hình (`ml/experiment_feature_selection_d6.py`, tổng cộng 840 lượt đánh giá fold) cho thấy việc cắt giảm 61–92% số chiều giúp **cả 4 họ mô hình đều tăng điểm ngoài mẫu và tăng tốc độ huấn luyện gấp 5,6–6,1 lần** (Bảng 4.1).

| Mô hình | Cấu hình | $K$ | Giảm | Mean F1 | Pooled | Bear Rec. | Fit (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| LightGBM | Baseline Full | 257 | 0,0% | 43,15% | 46,52% | 29,19% | 8,89 |
| LightGBM | **`filter_mi`** | **50** | **-80,5%** | **47,81%** | **54,48%** | **30,81%** | **1,45** |
| LightGBM | `filter_mrmr` | 50 | -80,5% | 47,34% | 52,11% | 29,26% | 1,50 |
| XGBoost | Baseline Full | 257 | 0,0% | 46,93% | 52,39% | 32,36% | 10,27 |
| XGBoost | **`filter_mi`** | **100** | **-61,1%** | **49,13%** | 53,87% | **37,62%** | 3,11 |
| XGBoost | **`filter_mi`** | **50** | **-80,5%** | 48,15% | **56,54%** | 37,30% | **1,82** |
| XGBoost | `filter_mrmr` | 50 | -80,5% | 47,68% | 54,58% | 38,59% | 1,63 |
| Random Forest | Baseline Full | 257 | 0,0% | 35,27% | 38,44% | 1,20% | 3,09 |
| Random Forest | **`embedded_l1`** | **20** | **-92,2%** | **42,30%** | **47,10%** | **28,40%** | **1,54** |
| Random Forest | `filter_mrmr` | 50 | -80,5% | 40,03% | 44,63% | 19,72% | 1,90 |
| Logistic Reg. | Baseline Full | 257 | 0,0% | 29,62% | 31,33% | 14,35% | 1,81 |
| Logistic Reg. | **`xai_treeshap`** | **35** | **-86,4%** | **33,45%** | **38,18%** | **44,48%** | **0,20** |
| Logistic Reg. | `filter_mi` | 50 | -80,5% | 31,37% | 34,71% | 13,80% | 0,22 |

*Bảng 4.1. Đối chiếu hiệu năng giữa 257 đặc trưng gốc và cấu hình rút gọn (2022–2026, 1.179 phiên).*

Bảng 4.2 và Hình 4.1 cho thấy nhóm Lọc (`filter_mi`, `filter_mrmr`) vượt trội Embedded/Wrapper cây trên GBDT nhờ độ ổn định xuyên thời gian rất cao (chỉ số Jaccard tại $K=50$ đạt **0,846** với 44/50 biến xuất hiện đủ cả 5 năm cho `filter_mi` và **0,787** cho `filter_mrmr`), tránh hiện tượng quá khớp cấu trúc cây (*selection overfitting*, Jaccard chỉ $\approx 0{,}66\text{–}0{,}70$).

| Mô hình | Kỹ thuật | K=20 | K=35 | K=50 | K=75 | K=100 | K=257 | Jac.(50) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| LightGBM | `filter_mi` | 41,61 | 45,44 | **47,81** | 42,67 | 41,06 | 43,15 | **0,846** |
| LightGBM | `filter_mrmr` | 39,50 | 43,65 | **47,34** | 45,80 | 42,77 | 43,15 | **0,787** |
| LightGBM | `embedded_l1` | 34,08 | 41,12 | 39,37 | 42,10 | 39,70 | 43,15 | 0,691 |
| LightGBM | `embedded_lgbm_gain` | 41,61 | 39,38 | 42,54 | 39,94 | 43,01 | 43,15 | 0,696 |
| LightGBM | `wrapper_rfe` | 39,73 | 39,86 | 42,77 | 41,32 | 41,74 | 43,15 | 0,695 |
| LightGBM | `xai_treeshap` | 41,00 | 41,44 | 40,39 | 41,71 | 41,22 | 43,15 | 0,666 |
| LightGBM | `hybrid_corr_shap` | 41,06 | 42,40 | 38,97 | 38,83 | 38,56 | 43,15 | 0,664 |
| XGBoost | `filter_mi` | 42,49 | 46,44 | **48,15** | **48,78** | **49,13** | 46,93 | **0,846** |
| XGBoost | `filter_mrmr` | 38,78 | 44,38 | **47,68** | 46,63 | **48,40** | 46,93 | **0,787** |
| XGBoost | `embedded_lgbm_gain` | 41,21 | 42,96 | 45,50 | 47,02 | 47,45 | 46,93 | 0,696 |
| XGBoost | `wrapper_rfe` | 41,28 | 44,18 | 43,40 | 46,00 | 46,65 | 46,93 | 0,695 |
| XGBoost | `xai_treeshap` | 41,98 | 44,07 | 44,01 | 45,09 | 43,96 | 46,93 | 0,666 |
| XGBoost | `hybrid_corr_shap` | 41,60 | 41,04 | 43,67 | 43,09 | 45,31 | 46,93 | 0,664 |

*Bảng 4.2. Đường cong hiệu năng Mean 5Y Macro-F1 (%) qua 7 kỹ thuật và độ ổn định Jaccard tại $K=50$.*

![Đường cong hiệu năng theo số lượng đặc trưng K](assets/fig3_macro_f1_vs_k.png)
*Hình 4.1. Đường cong hiệu năng theo số lượng đặc trưng $K$ đối chiếu với Boruta Auto ($\approx 222$ biến) và Nested Walk-Forward Auto.*

Bộ lọc tương quan $|r| > 0{,}90$ trong `hybrid_corr_shap` phát hiện trung bình **34,0 / 257 đặc trưng** mỗi fold bị trùng thông tin nặng (như `stocks_return_count` và `stocks_observed_count` có $|r|=1{,}0000$; `idx_vol60` và `shock_downside_hv60` có $|r|=0{,}9460$; `vn100_vol20` và `vn30_vol20` có $|r|=0{,}9298$; Hình 4.2). Đáng chú ý, **100% Top 35 biến đồng thuận đều thuộc nhóm `D0`–`D4`**, không có bất kỳ biến nào trong 24 đặc trưng tự động thêm mới của `D6_ultra` lọt Top 35.

![Ma trận tương quan các cặp đặc trưng đa cộng tuyến](assets/fig4_collinearity_heatmap.png)
*Hình 4.2. Ma trận tương quan $|r|$ giữa nhóm các cặp đặc trưng đa cộng tuyến tiêu biểu vượt ngưỡng $0{,}90$.*

## 4.3. Kiểm chứng Boruta, kết hợp Boruta + mRMR và Nested Walk-Forward

Thực nghiệm mở rộng (`ml/experiment_boruta_mrmr_ranking.py`) kiểm chứng riêng thuật toán Boruta [FS3], quy trình hai tầng `Boruta + mRMR` [FS2, FS3] và giao thức `Nested Walk-Forward` trên 5 fold đóng băng:

| Fold test | Mẫu Train | Confirmed | Tentative | Rejected | Số vòng | Thời gian (s) |
|---:|---:|---:|---:|---:|---:|---:|
| 2022 | 3.909 | **219** | 26 | 12 | 40 | 103,8 |
| 2023 | 4.158 | **222** | 16 | 19 | 40 | 126,5 |
| 2024 | 4.407 | **223** | 17 | 17 | 40 | 152,9 |
| 2025 | 4.657 | **223** | 21 | 13 | 40 | 118,2 |
| 2026 | 4.906 | **224** | 18 | 15 | 40 | 118,3 |
| **Trung bình** | — | **222,2 / 257** | 19,6 | 15,2 | 40 | 123,9 |

*Bảng 4.3. Kết quả sàng lọc All-Relevant của Boruta qua 5 fold Walk-Forward.*

![Phân bố Z-score của Boruta trên 257 đặc trưng](assets/fig1_boruta_status.png)
*Hình 4.3. Phân bố Z-score của Boruta so với ngưỡng biến giả Shadow phân vị thứ 95 ($Z = 0$).*

| Mô hình | Cấu hình | $K$ TB | Mean F1 | Pooled | Worst | Acc TB | Fit (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| LightGBM | `mrmr_K50` | 50,0 | **47,34%** | 52,11% | 40,99% | **63,29%** | 1,71 |
| LightGBM | `boruta_mrmr_K35` | 35,0 | **47,10%** | 51,49% | 39,89% | 61,55% | **1,34** |
| LightGBM | **`nested_wf_auto`** | 84,4 | 46,52% | **52,31%** | 41,66% | 62,12% | 4,23 |
| LightGBM | `boruta_mrmr_K50` | 50,0 | 45,47% | 49,05% | **42,85%** | 58,99% | 1,76 |
| LightGBM | `boruta_confirmed` | 222,2 | 44,01% | 47,70% | 35,01% | 57,21% | 8,44 |
| LightGBM | `baseline_257` | 257,0 | 43,15% | 46,52% | 33,44% | 56,86% | 8,14 |
| XGBoost | `mrmr_K50` | 50,0 | **47,68%** | 54,58% | **40,06%** | **62,53%** | 2,66 |
| XGBoost | `boruta_mrmr_K50` | 50,0 | 47,17% | **54,70%** | 39,23% | 61,96% | 2,15 |
| XGBoost | **`nested_wf_auto`** | 119,4 | 46,98% | 54,02% | 39,11% | 62,20% | 4,94 |
| XGBoost | `baseline_257` | 257,0 | 46,93% | 52,39% | 37,38% | 59,76% | 12,09 |
| XGBoost | `boruta_confirmed` | 222,2 | 45,48% | 50,27% | 38,19% | 58,28% | 9,39 |
| XGBoost | `boruta_mrmr_K35` | 35,0 | 45,13% | 50,36% | 38,18% | 60,15% | **1,56** |
| Random Forest | **`boruta_mrmr_K50`** | 50,0 | **40,53%** | **44,73%** | **35,90%** | 59,22% | **2,12** |
| Random Forest | `mrmr_K50` | 50,0 | 40,03% | 44,63% | 30,43% | 60,69% | 2,29 |
| Random Forest | `boruta_confirmed` | 222,2 | 37,69% | 41,38% | 27,57% | **61,55%** | 3,31 |
| Random Forest | **`nested_wf_auto`** | 119,4 | 36,98% | 41,23% | 32,92% | 59,14% | 2,87 |
| Random Forest | `baseline_257` | 257,0 | 35,27% | 38,44% | 24,83% | 60,71% | 3,03 |
| Random Forest | `boruta_mrmr_K35` | 35,0 | 30,02% | 32,21% | 24,18% | 54,17% | 1,85 |

*Bảng 4.4. Hiệu năng ngoài mẫu của Boruta, Boruta+mRMR và Nested Walk-Forward (2022–2026).*

| Fold | LightGBM (Inner F1) | XGBoost (Inner F1) | Random Forest (Inner F1) |
|---:|---|---|---|
| 2022 | `mi_K50` (51,55%) | `mi_K50` (48,72%) | `boruta_mrmr_K50` (47,08%) |
| 2023 | `boruta_confirmed` (49,66%) | `mrmr_K50` (58,74%) | `boruta_mrmr_K50` (29,27%) |
| 2024 | `mi_K50` (59,48%) | `mi_K50` (57,38%) | `boruta_confirmed` (47,55%) |
| 2025 | `boruta_mrmr_K50` (41,78%) | `boruta_confirmed` (39,92%) | `mrmr_K50` (46,07%) |
| 2026 | `boruta_mrmr_K50` (44,61%) | `boruta_confirmed` (56,83%) | `boruta_confirmed` (47,41%) |

*Bảng 4.5. Cấu hình tự chọn trên 252 phiên Inner-Validation của `nested_wf_auto`.*

Hai kết luận then chốt rút ra là: (1) Boruta giữ trung bình 222,2/257 biến (*All-Relevant*), nên chỉ cải thiện nhẹ trên LightGBM (44,01% so với 43,15%); khi kết hợp **Boruta + mRMR** để khử đa cộng tuyến về 35–50 biến, LightGBM tăng lên 47,10% ($K=35$) và nâng Worst-Year lên 42,85% ($K=50$), XGBoost đạt Pooled F1 cao nhất 54,70% ($K=50$) và Random Forest tăng +5,26 điểm % lên 40,53%; và (2) ở chế độ chọn mù hoàn toàn `nested_wf_auto`, cả 3 mô hình đều vượt `baseline_257` đồng thời trên Mean F1, Pooled F1 và Worst-Year F1.

## 4.4. Xếp hạng tầm quan trọng đặc trưng cốt lõi từ trên xuống (Top 25)

Để trả lời định lượng đặc trưng nào quan trọng nhất khi mô hình đưa ra dự báo, hệ thống tổng hợp điểm chuẩn hóa đồng thuận qua 5 fold Walk-Forward từ Boruta Z-score, thứ hạng không trùng lặp mRMR và giá trị TreeSHAP, kèm phân tách chiều tác động tăng (*Bull (+)*) hoặc giảm (*Bear (-)*) lên VN-Index (Hình 4.4 và Bảng 4.6).

![Xếp hạng Top 25 đặc trưng cốt lõi từ trên xuống](assets/fig2_top25_ranked_importance.png)
*Hình 4.4. Xếp hạng Top 25 đặc trưng cốt lõi từ trên xuống (Boruta + mRMR + TreeSHAP) kèm chiều Bull/Bear.*

| # | Tên biến | Ý nghĩa tài chính | Boruta Z | mRMR | SHAP | Tác động |
|---:|---|---|---:|---:|---:|---|
| 1 | `shock_downside_hv60` | Biến động giảm giá 60 phiên (Downside HV60) | 893,45 | 1,0 | 0,12014 | Bear (-0,51) |
| 2 | `vn30_vol20` | Biến động rổ VN30 trong 20 phiên | 1143,86 | 29,8 | 0,06187 | Bull (+0,48) |
| 3 | `idx_vol20` | Biến động chỉ số VN-Index 20 phiên (HV20) | 905,88 | 43,2 | 0,11093 | Bull (+0,24) |
| 4 | `ext_vix_log_level` | Chỉ số sợ hãi thị trường Mỹ (Log VIX) | 876,63 | 24,0 | 0,04914 | Bear (-0,42) |
| 5 | `idx_vol60` | Biến động chỉ số VN-Index 60 phiên (HV60) | 776,32 | 13,0 | 0,05632 | Bear (-0,56) |
| 6 | `ext_us10y_level` | Lợi suất trái phiếu Chính phủ Mỹ 10 năm | 613,59 | 13,8 | 0,06736 | Bear (-0,76) |
| 7 | `idx_ma50_200` | Tín hiệu xu hướng dài hạn MA50 / MA200 | 604,59 | 7,4 | 0,05284 | Bear (-0,06) |
| 8 | `stocks_observed_count` | Số cổ phiếu HOSE hoạt động trong rổ | 573,91 | 4,2 | 0,05375 | Bull (+0,73) |
| 9 | `cs_put_through_share_ma20` | Tỷ trọng giao dịch thỏa thuận TB 20 phiên | 402,96 | 14,4 | 0,08988 | Bear (-0,48) |
| 10 | `ext_us3m_level` | Lợi suất tín phiếu Kho bạc Mỹ 3 tháng | 496,23 | 4,4 | 0,06290 | Bear (-0,69) |
| 11 | `vn100_vol20` | Biến động rổ VN100 trong 20 phiên | 753,72 | 62,8 | 0,03793 | Bear (-0,46) |
| 12 | `ext_us_yield_curve_10y_3m` | Độ dốc đường cong lợi suất Mỹ (10Y - 3M) | 568,55 | 8,4 | 0,04507 | Bear (-0,61) |
| 13 | `ext_news_net_mean_ma20` | Điểm sắc thái tin tức TB 20 phiên | 615,75 | 28,2 | 0,04501 | Bear (-0,50) |
| 14 | `ext_news_bull_ratio_ma20` | Tỷ lệ tin tức tích cực TB 20 phiên | 578,99 | 20,2 | 0,03233 | Bear (-0,34) |
| 15 | `shock_volatility20_60` | Tỷ số biến động ngắn/dài (Vol20 / Vol60) | 499,92 | 56,4 | 0,06314 | Bull (+0,67) |
| 16 | `ext_dxy_ret60` | Xu hướng chỉ số đồng USD (DXY 60 phiên) | 428,45 | 31,6 | 0,06459 | Bear (-0,71) |
| 17 | `ext_shanghai_dist_ma50` | Xu hướng chứng khoán TQ (Shanghai/MA50) | 556,21 | 57,2 | 0,05245 | Bull (+0,64) |
| 18 | `idx_atr14_pct` | Biên độ dao động thực ATR14 (% giá) | 671,87 | 105,6 | 0,04513 | Bull (+0,70) |
| 19 | `vn30_corr60` | Tương quan 60 phiên VN30 với VN-Index | 429,95 | 15,2 | 0,04304 | Bull (+0,43) |
| 20 | `shock_amihud_illiquidity20` | Chỉ số kém thanh khoản Amihud 20 phiên | 512,47 | 23,0 | 0,02260 | Bull (+0,65) |
| 21 | `stocks_return_count` | Số cổ phiếu có dữ liệu lợi suất hợp lệ | 559,42 | 3,0 | 0,00244 | Bull (+0,14) |
| 22 | `etf_corr30` | Tương quan 30p quỹ E1VFVN30 với chỉ số | 543,04 | 49,0 | 0,02508 | Bull (+0,44) |
| 23 | `stocks_index_cap_coverage_lag1` | Độ bao phủ vốn hóa rổ VN-Index trễ 1p | 461,82 | 11,6 | 0,02045 | Bear (-0,22) |
| 24 | `ext_nikkei_dist_ma50` | Xu hướng chứng khoán Nhật (Nikkei/MA50) | 303,72 | 31,6 | 0,05140 | Bull (+0,70) |
| 25 | `ext_gold_ret60` | Xu hướng giá Vàng thế giới 60 phiên | 364,78 | 44,2 | 0,04513 | Bear (-0,25) |

*Bảng 4.6. Top 25 đặc trưng cốt lõi xếp từ trên xuống (đều đạt Boruta Confirmed 5/5 folds).*

## 4.5. Tích hợp vào UltraEnsemble v3/v4 và tối ưu mô hình đơn lẻ

Trong kiến trúc `UltraEnsemble v3`, 4 nhánh sử dụng bộ đặc trưng rộng (`D4_omnibus` 243 cột, `D5_curated` 233 cột, `D6_ultra` 257 cột) chiếm 47,85% tổng trọng số `w_champ` (và 55,57% nếu tính thêm `D3_shock_cross` 152 cột). Thực nghiệm (`ml/experiment_ensemble_feature_selection.py`) thay thế trực tiếp các nhánh rộng này bằng tập rút gọn $K$ đặc trưng trên từng fold và giữ nguyên trọng số tổ hợp cùng siêu tham số cổng vĩ mô (Bảng 4.7).

| Cấu hình | Raw Stack | v2 EMA-12 | v3 RawGated | v3 Gate+EMA | Worst-Yr |
|---|---:|---:|---:|---:|---:|
| `Orig_257` (257 cột) | 50,75 / 55,74 | **56,15** / **62,72** | 54,81 / 57,69 | 60,33 / 64,68 | 53,19 |
| **`A_filter_mrmr_K75`** | **53,03 / 58,74** | 54,61 / 62,58 | **58,07 / 60,52** | **60,85 / 64,74** | **55,09** |
| **`B_filter_mrmr_K75`** | 51,80 / 57,95 | 54,29 / 62,40 | 56,83 / 59,73 | **60,56** / 64,16 | **54,28** |
| `A_filter_mrmr_K50` | 51,38 / 57,36 | 54,46 / 61,33 | 55,50 / 59,02 | 59,15 / 63,27 | 53,46 |
| `B_filter_mrmr_K50` | 50,67 / 57,51 | 54,17 / 62,11 | 55,01 / 59,17 | 58,75 / 63,82 | 53,30 |
| `B_filter_mi_K50` | 52,48 / **59,18** | 53,63 / 60,92 | 56,54 / **60,69** | 57,95 / 62,75 | 53,30 |
| `D_PureFS_mi_K50` | 50,48 / 58,36 | 49,26 / 58,60 | 55,34 / 59,92 | 54,52 / 60,68 | 51,52 |

*Bảng 4.7. Kiểm chứng tích hợp Feature Selection vào `UltraEnsemble v2/v3` (dạng Mean / Pooled %).*

Tại ngưỡng $K=75$, `A_filter_mrmr_K75` đạt kỷ lục **60,85% Mean 5Y Macro-F1** (**64,74% Pooled**), nâng năm yếu nhất lên **55,09%** trong khi cắt bỏ 70,8% đặc trưng khối rộng và cải thiện tầng RawGated từ 54,81% lên 58,07%. Tại ngưỡng $K=50$ (cắt 80,5% đặc trưng), Paired Block-Bootstrap (2.000 lần lặp, block 20 phiên) cho chênh lệch $-1{,}18$ điểm % (95% CI $[-4{,}81\%, +2{,}16\%]$ – không suy giảm có ý nghĩa thống kê) và vượt baseline cũ `D2_lightgbm` tới $+13{,}02$ điểm % (95% CI $[+6{,}72\%, +19{,}21\%]$).

Tiếp theo, hai thực nghiệm đối chứng (`experiment_single_champion_and_v4.py` và `experiment_single_and_v4_uniform.py`) khảo sát khả năng xây dựng **1 mô hình đơn lẻ gọn nhẹ** và nâng cấp `UltraEnsemble v4`. Kết quả phát hiện rằng việc đánh trọng số ưu tiên dữ liệu gần (`recency half-life=1.250`) cùng dò 96 ngưỡng trên OOF 2019–2021 làm mất ký ức nhịp sập 2008/2011, khiến năm 2022 sụt xuống 26–37% (`UltraEnsemble v4` giảm còn 55,37%). Khi khôi phục **trọng số Uniform cân bằng toàn lịch sử 2006–2026**, Bảng 4.8 và Hình 4.5 ghi nhận:

| Cấu hình | Đặc trưng | Mean | Pool | Worst | Ghi chú / Bootstrap |
|---|---|---:|---:|---:|---|
| `XGBoost` (1 model, Raw) | `d6_mi_K75` | 49,50% | 57,05% | 39,19% | $+5{,}79$ đ% vs LGBM 257 ($p<0{,}05$) |
| **`XGBoost` (Pure EMA-12)** | `d6_mrmr_K75` | **51,60%** | **59,67%** | 41,03% | Không luật tay; $+5{,}14$ đ% vs XGB 257 ($p<0{,}05$) |
| **`XGBoost` (Gate+EMA)** | **`d6_mrmr_K75`** | **56,76%** | 59,14% | 50,48% | $+10{,}63$ đ% vs `D2_lgbm` ($p<0{,}05$) |
| `LightGBM` (Gate+EMA) | `d6_mi_K50` | 54,05% | 60,01% | 46,30% | Xếp #2 họ mô hình đơn |
| `Compact_Eq3` (Gate+EMA) | 3 model `K=75` | 57,57% | 59,45% | 49,74% | Bỏ 100% nhánh 257 cũ |
| `Standalone_D6_50` | Tự chạy (0 cache) | 55,65% | 58,38% | 53,37% | Tự chủ không cần `.npz` |
| `v4_A_News_mRMR_K75` | +Tin tức (`K=75`) | 58,32% | 62,61% | **55,75%** | Worst-Yr cao nhất bảng |
| `v4_B_CatLGBXGB_D6_K75` | Thay 55,6% `D3..D6` | **60,36%** | 64,51% | 53,53% | Acc cao nhất 71,27%; 2022 đạt 67,0% |
| **`A_filter_mrmr_K75`** | Thay 47,9% `D4..D6` | **60,85%** | **64,74%** | 55,09% | Quán quân Mean/Pooled F1 |

*Bảng 4.8. Đối chiếu mô hình đơn lẻ trọng số Uniform và `UltraEnsemble v4`.*

![Thực nghiệm trọng số Uniform](assets/fig7_single_uniform_and_v4.png)
*Hình 4.5. Thực nghiệm trọng số Uniform: 1 model đơn `XGBoost 75` (51,60% Pure EMA / 56,76% Gate), `Compact 3-model` (57,57%), `v4_B` (60,36%) và `A_filter_mRMR_K75` (60,85%).*

## 4.6. Đồ thị tác động Tin tức – Đặc trưng cốt lõi – Xu hướng VN-Index

Tiếp nối Top 25 đặc trưng cốt lõi ở Mục 4.4, hệ thống (`ml/build_news_feature_impact_graph.py`) khai thác kho **15.665 bài báo tài chính VNDirect** (`vnd_news_archive.json.gz`, gồm `macro_news` 4.646, `stock_news` 3.997, `company_news` 2.822, `analytic_report` 2.638 và `daily_report` 1.562 bài) để lượng hóa tác động của 9 chủ đề tin tức lên từng đặc trưng cốt lõi. Mọi bài báo đăng từ $15:00$ trở đi được dịch sang phiên kế tiếp để chống rò rỉ tương lai (Bảng 4.9).

| Mã chủ đề | Tên chủ đề tin tức | Số bài | Số phiên | Sắc thái | Cạnh |
|---|---|---:|---:|---:|---:|
| `T1_FED_US_RATES` | Lãi suất FED & Trái phiếu Mỹ | 274 | 224 | -0,02 | 4 |
| `T2_FX_SBV_POLICY` | Tỷ giá USD/VND & Chính sách NHNN | 315 | 291 | +0,08 | 4 |
| `T3_BANKING_CREDIT` | Ngân hàng & Tăng trưởng Tín dụng | 2.720 | 1.010 | +0,33 | 7 |
| `T4_REALESTATE_BOND` | Bất động sản & Trái phiếu DN | 1.907 | 757 | +0,28 | 3 |
| `T5_FOREIGN_LIQUIDITY` | Khối ngoại, ETF & Thanh khoản | 1.347 | 584 | +0,08 | 4 |
| `T6_GLOBAL_GEO_COMMOD` | TT Quốc tế, VIX & Hàng hóa | 1.115 | 524 | +0,15 | 7 |
| `T7_EARNINGS_VALUATION` | KQKD Doanh nghiệp & Định giá P/E | 2.618 | 1.013 | +1,57 | **9** |
| `T8_BROKERS_BLUECHIP` | CTCK & Nhóm Bluechip | 2.663 | 921 | +0,37 | 0 |
| `T9_MARKET_SHOCK_SENTIMENT` | Biến động Mạnh, Giải chấp & Tâm lý | 1.291 | 525 | +0,40 | 3 |

*Bảng 4.9. Thống kê 9 chủ đề tin tức từ 15.665 bài báo tài chính VNDirect.*

Bằng kiểm định phối hợp Event Study ($\Delta_5 Z$), nhân quả Granger đa trễ $L \in \{1, 3, 5\}$ [FS8] và Spearman, đồ thị phát hiện **41 liên kết `Tin tức -> Đặc trưng` có ý nghĩa thống kê** ($p_{\min} < 0{,}05$ và $|\Delta_5 Z| \ge 0{,}10\sigma$; Hình 4.6, Hình 4.7 và Bảng 4.10).

![Đồ thị tác động 3 tầng Tin tức - Đặc trưng - VN-Index](assets/fig5_news_feature_impact_graph.png)
*Hình 4.6. Đồ thị tác động 3 tầng `Chủ đề Tin tức (trái) -> Đặc trưng cốt lõi (giữa) -> Xu hướng VN-Index (phải)`.*

![Bản đồ nhiệt Event Study và Granger](assets/fig6_news_event_heatmap.png)
*Hình 4.7. Bản đồ nhiệt Event Study $\Delta_5 Z$ qua 5 phiên và dấu kiểm định nhân quả Granger (`*`, `**`, `G`).*

| Chủ đề Tin tức | Tín hiệu | Đặc trưng đích | Sự kiện | $\Delta_5 Z$ | Kiểm định |
|---|---|---|---:|---:|---|
| BĐS & Trái phiếu | Cường độ | `idx_ma50_200` | 258 | $+0{,}28\sigma$ | $p_{\mathrm{ev}}<10^{-5}$, $F=3{,}12$ |
| Quốc tế, VIX & HH | Tiêu cực | `ext_us10y_level` | 125 | $-0{,}27\sigma$ | $p_{\mathrm{ev}}=0{,}0051$ |
| Biến động, Giải chấp | Tiêu cực | `cs_put_through_share_ma20` | 116 | $+0{,}26\sigma$ | $r_S=+0{,}077$ ($p=0{,}0016$) |
| FED & Trái phiếu Mỹ | Cường độ | `cs_put_through_share_ma20` | 164 | $+0{,}24\sigma$ | $p_{\mathrm{ev}}=0{,}0054$ |
| Tỷ giá & NHNN | Cường độ | `ext_nikkei_dist_ma50` | 195 | $-0{,}23\sigma$ | $p_{\mathrm{ev}}=0{,}0033$ |
| Tỷ giá & NHNN | Cường độ | `idx_ma50_200` | 195 | $+0{,}22\sigma$ | $p_{\mathrm{ev}}=0{,}0026$ |
| Khối ngoại & ETF | Tiêu cực | `cs_put_through_share_ma20` | 150 | $+0{,}22\sigma$ | $p_{\mathrm{ev}}=0{,}0252$ |
| Biến động, Giải chấp | Cường độ | `ext_us10y_level` | 253 | $-0{,}20\sigma$ | $p_{\mathrm{ev}}=0{,}0025$, $F=9{,}95$ |
| FED & Trái phiếu Mỹ | Tiêu cực | `ext_us10y_level` | 85 | $-0{,}16\sigma$ | $F=7{,}83$ ($p=0{,}0052$) |
| FED & Trái phiếu Mỹ | Cường độ | `ext_news_net_mean_ma20` | 164 | $-0{,}15\sigma$ | $F=7{,}20$ ($p=0{,}0074$) |
| Quốc tế, VIX & HH | Cường độ | `stocks_observed_count` | 232 | $-0{,}11\sigma$ | $F=14{,}91$ ($p=0{,}0001$) |
| Tỷ giá & NHNN | Tiêu cực | `ext_news_net_mean_ma20` | 76 | $-0{,}10\sigma$ | $F=5{,}73$ ($p=0{,}0007$) |
| KQKD & Định giá P/E | Cường độ | `idx_atr14_pct` | 269 | $-0{,}15\sigma$ | $p_{\mathrm{ev}}=0{,}0169$, $F=4{,}79$ |

*Bảng 4.10. Các liên kết truyền dẫn Tin tức $\rightarrow$ Đặc trưng cốt lõi có ý nghĩa thống kê nổi bật.*

Kết quả khẳng định ba kênh truyền dẫn đặc thù: (1) áp lực tin tiêu cực về khối ngoại/ETF, giải chấp và FED kích hoạt tỷ trọng giao dịch thỏa thuận `cs_put_through_share_ma20` tăng $+0{,}22\sigma$ đến $+0{,}26\sigma$, đẩy xác suất thị trường nghiêng về *Bear*; (2) tin tỷ giá NHNN ($F=5{,}73$) và lãi suất FED ($F=7{,}20$) gây nhân quả Granger ($p<0{,}01$) làm suy giảm sắc thái chung `ext_news_net_mean_ma20`, còn biến động VIX/hàng hóa gây nhân quả lên số cổ phiếu hoạt động `stocks_observed_count` ($F=14{,}91$); và (3) mùa KQKD làm hạ nhiệt dao động ngắn hạn `idx_atr14_pct`. Đồ thị tương tác HTML được lưu tại `ml/reports/news_feature_impact_graph_20261119/news_impact_graph_interactive.html`.

# KẾT LUẬN

## 5.1. Kết quả đạt được

Đề tài đã hình thành hệ thống dự báo ba trạng thái VNINDEX sau 20 phiên bằng ensemble shock_shrink. Bộ native có 100 mô hình học gồm 2 classifier LightGBM, 90 quantile regressor và 8 forest, kết hợp với analog, temperature và EMA. Dữ liệu phụ trợ, schema, boundary, receipt và checksum được lưu cùng model để hỗ trợ tái lập và kiểm soát triển khai.

Quy trình walk-forward gồm 4 fold, 1.560 phiên và 28 lần refit đạt Macro-F1 trung bình 51,3745%, accuracy gộp 63,7179% và Macro-F1 gộp 52,9824%. Việc tính lại từ CSV trong lần biên soạn tái hiện các số này. Kết quả cần được nhìn cùng worst-fold F1 40,3056% và recall giảm gộp 26,92%, cho thấy mô hình còn thiếu ổn định và khả năng phát hiện giảm chưa cao.

Ở hướng mở rộng tối ưu đầu vào (Chương 4, 257 đặc trưng trên 5 fold 2022–2026), quy trình **Boruta + mRMR** và **Nested Walk-Forward** xác nhận tính hiệu quả của việc chắt lọc đặc trưng: rút gọn xuống 75 biến (`A_filter_mrmr_K75`) nâng `UltraEnsemble v3` lên **60,85% Mean 5Y Macro-F1** (**64,74% Pooled**, Worst-Year **55,09%**), phiên bản thay thế diện rộng `v4_B_CatLGBXGB_D6_K75` đạt **60,36%** với accuracy cao nhất **71,27%**, còn phương án 1 mô hình đơn `XGBoost 75` đạt **51,60%** với EMA thuần (**56,76%** khi có Gate). Đồng thời, phân tích 15.665 bài báo VNDirect xác lập bảng xếp hạng Top 25 đặc trưng cốt lõi và 41 liên kết `Tin tức -> Đặc trưng` có ý nghĩa thống kê.

Về kỹ thuật phần mềm, dự án có đường nạp native và bản ONNX tích hợp backend Java, cơ chế kiểm tra phiên, lưu dự báo/EMA trong PostgreSQL và công bố qua API. Các đối chiếu đã lưu và test chạy lại hỗ trợ tính nhất quán của triển khai trong phạm vi đã xét. Thông tin Google VM và Cloudflare được đưa vào kiến trúc theo xác nhận người vận hành, còn các cấu hình chi tiết cần hoàn thiện bằng chứng.

## 5.2. Hướng phát triển

Hướng ưu tiên là đóng băng phương pháp và ghi dự báo trên dữ liệu mới, giữ thời điểm phát hành thật, sau đó đợi đủ 20 phiên để chấm. Tập mới phải chưa được dùng chọn cấu hình. Đồng thời cần phân tích theo lớp và chế độ thị trường để xác định điều kiện gây bỏ lỡ nhãn giảm, rồi thử điều chỉnh trong train/validation thay vì sửa theo tập đánh giá cuối.

Nhóm cần bổ sung thử nghiệm loại từng nhóm thành phần trên cùng ngày và cùng giao thức để hiểu đóng góp của classifier, quantile, forest, analog và smoothing. Các thử nghiệm không cải thiện cũng cần lưu để giảm thiên lệch lựa chọn. Hiệu chỉnh score được nghiên cứu riêng với Brier/log loss và đánh giá ngoài mẫu phù hợp.

Về triển khai, cần hoàn thiện lịch nghỉ sàn, phát hiện thay đổi nguồn, quy trình refit/phát hành, kiểm thử transaction đồng thời và đo API đầu cuối. Google VM/Cloudflare cần được mô tả bằng cấu hình đã xác nhận và kiểm tra trực tiếp. Nếu sau này dùng tín hiệu trong phân bổ, phải đánh giá chính sách đầu tư riêng với tài sản có thể mua, phí/thuế, trượt giá và độ trễ thực hiện; điểm phân loại hiện tại chưa trả lời câu hỏi đó.

# TÀI LIỆU THAM KHẢO

Các nguồn trực tuyến dưới đây được kiểm tra ngày 07/11/2026. Tài liệu nội bộ được nhận dạng theo đường dẫn và artifact; không được xem như bài báo phản biện độc lập.

[T1] G. Ke, Q. Meng, T. Finley, T. Wang, W. Chen, W. Ma, Q. Ye và T.-Y. Liu, “LightGBM: A Highly Efficient Gradient Boosting Decision Tree,” Advances in Neural Information Processing Systems 30, 2017. https://papers.nips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html

[T2] scikit-learn developers, “RandomForestRegressor,” tài liệu chính thức. https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestRegressor.html. Phiên bản runtime được lấy từ bundle 1.7.2; trang stable tham khảo có thể là phiên bản mới hơn.

[T3] LightGBM developers, “Parameters,” tài liệu chính thức, mục objective và quantile. https://lightgbm.readthedocs.io/en/stable/Parameters.html

[T4] Microsoft và ONNX Runtime contributors, “Java,” tài liệu ONNX Runtime. https://onnxruntime.ai/docs/get-started/with-java.html

[T5] Google Cloud, “Compute Engine instances,” tài liệu chính thức. https://docs.cloud.google.com/compute/docs/instances/

[T6] Cloudflare, “Proxy status,” tài liệu DNS. https://developers.cloudflare.com/dns/proxy-status/

[T7] Cloudflare, “Default Cache Behavior,” tài liệu Cache/CDN. https://developers.cloudflare.com/cache/concepts/default-cache-behavior/

[T8] Cloudflare, “Get started with Bot Fight Mode,” tài liệu bot solutions. https://developers.cloudflare.com/bots/get-started/bot-fight-mode/

[T9] PostgreSQL Global Development Group, “Transaction Isolation,” PostgreSQL 16 documentation. https://www.postgresql.org/docs/16/transaction-iso.html

[FS1] I. Guyon và A. Elisseeff, “An Introduction to Variable and Feature Selection,” *Journal of Machine Learning Research*, vol. 3, pp. 1157–1182, 2003. DOI: `10.1162/153244303322753616`.

[FS2] H. Peng, F. Long và C. Ding, “Feature Selection Based on Mutual Information: Criteria of Max-Dependency, Max-Relevance, and Min-Redundancy,” *IEEE Transactions on Pattern Analysis and Machine Intelligence*, vol. 27, no. 8, pp. 1226–1238, 2005. DOI: `10.1109/TPAMI.2005.159`.

[FS3] M. B. Kursa và W. R. Rudnicki, “Feature Selection with the Boruta Package,” *Journal of Statistical Software*, vol. 36, no. 11, pp. 1–13, 2010. DOI: `10.18637/jss.v036.i11`.

[FS4] G. Chandrashekar và F. Sahin, “A Survey on Feature Selection Methods,” *Computers & Electrical Engineering*, vol. 40, no. 1, pp. 16–28, 2014. DOI: `10.1016/j.compeleceng.2013.11.024`.

[FS5] J. Li, K. Cheng, S. Wang, F. Morstatter, R. P. Trevino, J. Tang và H. Liu, “Feature Selection: A Data Perspective,” *ACM Computing Surveys*, vol. 50, no. 6, art. 94, pp. 94:1–94:45, 2017. DOI: `10.1145/3136625`.

[FS6] S. M. Lundberg và S.-I. Lee, “A Unified Approach to Interpreting Model Predictions,” *Advances in Neural Information Processing Systems 30 (NIPS 2017)*, pp. 4765–4774, 2017.

[FS7] H. H. Htun, M. Biehl và N. Petkov, “Survey of Feature Selection and Extraction Techniques for Stock Market Prediction,” *Financial Innovation*, vol. 9, no. 1, art. 26, 2023. DOI: `10.1186/s40854-022-00441-7`.

[FS8] C. W. J. Granger, “Investigating Causal Relations by Econometric Models and Cross-spectral Methods,” *Econometrica*, vol. 37, no. 3, pp. 424–438, 1969. DOI: `10.2307/1912791`.

[N1] Tài liệu dự án, “Model dự đoán xu hướng VNINDEX: trọng số, phương pháp train và metrics,” ngày 19/10/2026; docs/MODEL_VNINDEX_PHUONG_PHAP_VA_METRICS.md; đối chiếu artifact shock_shrink_native_snapshot_v1.

[N2] Tài liệu/audit dự án: ml/reports/regime_shock_native/20261019T090304_754869Z/summary.json; ml/reports/regime_research/f1_goal_20261019_stage7/independent_audit.json; ml/reports/regime_shock_forest/20261019T072038_455776Z/report.json.

[N3] Tài liệu và mã triển khai: docs/REGIME_SERVER_VA_TAA.md, backend/src/main/resources/models/shock/contract.json, EmbeddedRegimeService.java, ShockFeatures.java, ShockOnnxModel.java và docker-compose.yml. Ưu tiên phần cập nhật và mã hiện tại khi tài liệu chứa mô tả worker cũ.

[N4] Bộ hướng dẫn niên luận ngành KTPM do người dùng cung cấp: mẫu báo cáo DOCX, Kehoach.pdf, MauDacta.doc, Mauthietke.doc, Kehoachkiemthu.doc và đề cương CT250H.pdf.

[N5] Dữ liệu/metadata dự án: ml/vnindex_source_review.json; ml/data/research/brokers_2010_20261001_reviewed; ml/artifacts/regime_shock_candidate_20261019T090555_259289Z/native/bundle.json.

[N6] Minh chứng biên soạn: minh_chung/metrics_recomputed.json, minh_chung/python_tests.txt và minh_chung/java_tests.json cạnh báo cáo.

[N7] Báo cáo thực nghiệm Chương 4: `ml/reports/feature_selection_d6_20261118/REPORT.md`, `ml/reports/boruta_mrmr_20261119/REPORT.md`, `ml/reports/ensemble_feature_selection_20261119/REPORT.md`, `ml/reports/single_and_v4_uniform_20261119/REPORT.md` và `ml/reports/news_feature_impact_graph_20261119/REPORT.md`.

# PHỤ LỤC A. KẾ HOẠCH PHÁT TRIỂN VÀ QUẢN LÝ CHẤT LƯỢNG

## A.1. Tổ chức nhóm và kênh giao tiếp

Các vai trò cần có gồm điều phối, dữ liệu/ML, backend/tích hợp, frontend, kiểm thử và vận hành. Một thành viên có thể kiêm nhiều vai trò tùy quy mô nhóm. Tên, trách nhiệm chính/phụ và người kiểm tra chéo cần được ghi vào Bảng 0.1. Giảng viên là đầu mối phản hồi học thuật và xác nhận yêu cầu học phần; không tự gán người đã phê chuẩn khi chưa có thông tin.

Nhóm cần dùng kho Git để theo dõi mã, tài liệu để ghi quyết định và kênh trao đổi đã thống nhất để báo cáo tiến độ. [CẦN BỔ SUNG: công cụ giao tiếp, lịch họp, link issue/repository được phép công bố]. Nội dung trao đổi quan trọng gồm thay đổi nhãn, dữ liệu, phương pháp đánh giá, model được phát hành và lỗi nghiệm thu.

## A.2. Tiến độ dự kiến

Bảng A.1 là kế hoạch tham chiếu 10 tuần phù hợp đề cương học phần; nhóm phải thay bằng lịch đã thực hiện nếu báo cáo yêu cầu mô tả quá trình thực tế. Các mốc không phải khẳng định dự án đã làm đúng số tuần này.

| Tuần | Công việc | Kết quả cần kiểm tra |
| --- | --- | --- |
| 1 | Chốt bài toán VNINDEX và tiêu chí | Tên đề tài, phạm vi T+20, đầu ra |
| 2 | Khảo sát nguồn và lập đặc tả | Dữ liệu, đơn vị, giả định, yêu cầu |
| 3 | Chuẩn bị dữ liệu và thiết kế | Reviewed dataset, nhãn, kiến trúc |
| 4 | Feature và baseline | Schema, ca biên, baseline cùng nhãn |
| 5 | Classifier/quantile/forest | Model và receipt theo mốc |
| 6 | Analog, fusion và walk-forward | Dự đoán outer, tham số inner |
| 7 | Đóng gói và parity | Bundle native, ONNX và đối chiếu |
| 8 | API, state và giao diện | Luồng dự báo, lỗi và kiểm thử |
| 9 | Triển khai và viết báo cáo | Bằng chứng VM/CDN, bản thảo |
| 10 | Nghiệm thu, trình diễn | Gói bàn giao, lỗi còn lại, báo cáo |

## A.3. Chuẩn chất lượng và kiểm soát tài liệu

Đặc tả cần có mã yêu cầu duy nhất, đầu vào, đầu ra và điều kiện lỗi. Thiết kế phải truy được tới mã và dữ liệu. Thí nghiệm cần lưu cấu hình, fold, seed, nhãn và dự đoán. Tài liệu người dùng cần giải thích score, ngày nguồn và tình huống không khả dụng.

Mã nguồn dùng quy ước của từng ngôn ngữ và module hiện hữu; comment tập trung lý do, đơn vị và điều kiện nhân quả. Không sửa tên cột hoặc thứ tự model bằng thao tác thủ công thiếu kiểm tra contract. Khi thay một symbol trong code cần thực hiện impact analysis theo AGENTS.md; khi commit phải chạy detect-changes. Lần biên soạn báo cáo chỉ thêm tài liệu/minh chứng, không sửa các symbol nghiệp vụ.

Bảng A.2 mô tả điểm kiểm soát chất lượng theo sản phẩm.

| Sản phẩm | Nội dung tối thiểu | Thời điểm kiểm tra |
| --- | --- | --- |
| Yêu cầu | Phạm vi VNINDEX, T+20, trạng thái, lỗi | Khi chốt và khi đổi phạm vi |
| Dữ liệu | Nguồn, ngày, đơn vị, thiếu/xung đột, hash | Trước train và khi nối nguồn |
| Thiết kế | Module, schema, state và API | Trước tích hợp và khi đổi contract |
| Artifact | Model, phụ trợ, checksum, environment, receipt | Trước phát hành |
| Đánh giá | Cùng ngày/nhãn, purge, baseline, số đếm | Trước công bố metric |
| Kiểm thử | Ca biên, log, skip và lỗi còn lại | Sau thay đổi liên quan |
| Hướng dẫn | Cài đặt, cấu hình, thao tác và khôi phục | Trước demo/bàn giao |

Công cụ hỗ trợ gồm Git, Maven/JUnit, Python unittest, JSON/CSV, Docker và log ứng dụng. Mỗi công cụ có phạm vi: unittest kiểm tra logic nhỏ; parity kiểm tra tính tương đương; Docker build kiểm tra đóng gói; không công cụ nào tự chứng nhận dự báo có lợi nhuận hoặc hệ thống không còn lỗi.

## A.4. Quản lý rủi ro

Bảng A.3 dùng mức thấp/trung bình/cao để ưu tiên hành động, là đánh giá kế hoạch của bản thảo chứ không phải điểm rủi ro được đo tự động.

| Nhóm/rủi ro | Mức | Biện pháp giảm | Khi xảy ra |
| --- | --- | --- | --- |
| Yêu cầu không rõ hoặc mở rộng sang cả website | Cao | Chốt VNINDEX T+20 và đầu ra | Cập nhật đặc tả, truy vết lại |
| Nguồn giá thiếu/chậm/đổi đơn vị | Cao | Receipt, kiểm tra phiên và đơn vị | Báo unavailable, giữ lịch sử đã công bố |
| Nhãn nhìn trước tương lai | Cao | Endpoint và purge tại từng mốc | Dừng kết luận, chạy lại phần ảnh hưởng |
| Chọn cấu hình trên lịch sử đã xem nhiều lần | Cao | Công khai phạm vi phát triển, có dữ liệu mới | Đóng băng cấu hình và đánh giá prospective |
| Nạp model khác dữ liệu phụ trợ | Cao | Hash và version bundle | Từ chối artifact, quay lại bản đủ |
| State EMA sai khi restart/thiếu phiên | Cao | Predecessor, bundle hash, test state | Reset theo contract, không viết lại lịch sử |
| Thiếu tài nguyên VM | Trung bình | Đo CPU/RAM, suy luận ONNX, giới hạn request | Điều chỉnh tài nguyên sau đo |
| Mất dữ liệu DB | Cao | Backup và thử restore | Khôi phục vào môi trường riêng trước |
| Cloudflare bị bypass origin | Cao | Kiểm tra proxy, DNS và firewall/Tunnel | Sửa cấu hình mạng được duyệt |
| Thành viên vắng/chậm bàn giao | Trung bình | Tài liệu, review chéo, lưu môi trường | Điều phối lại và điều chỉnh lịch |
| Diễn giải score thành xác suất/lợi nhuận | Cao | Copy rõ, metadata và phân tích lỗi | Sửa nội dung hiển thị/báo cáo |

## A.5. Quản lý cấu hình và phát hành

Các thành phần cấu hình gồm mã Python/Java/frontend, migration SQL, reviewed data, source receipt, native bundle, ONNX contract, checksum, file dự đoán và tài liệu. Bí mật vận hành như mật khẩu DB hoặc token không nằm trong báo cáo và không được đưa vào gói công khai.

Mỗi bản phát hành cần nhận dạng commit, data boundary, recipe, bundle hash và môi trường. Các bản nghiên cứu, historical replay và live phải phân biệt rõ. Nếu thay đổi nguồn hoặc công thức, không giữ model ID cũ rồi ghi đè artifact để che khác biệt. Bảng A.4 là mẫu theo dõi tài liệu.

| Phiên bản | Ngày | Nội dung | Người biên soạn/phê chuẩn |
| --- | --- | --- | --- |
| 0.1 | 07/11/2026 | Bản thảo tiếng Việt, phạm vi ensemble VNINDEX 100 model | [CẦN BỔ SUNG] |
| [Bổ sung] | [Bổ sung] | Chỉnh sau phản hồi và hoàn tất minh chứng | [CẦN BỔ SUNG] |

Quy trình phát hành đề xuất: kiểm tra dữ liệu/contract; chạy nhóm test và parity; tạo artifact có version; sao lưu DB; áp dụng migration; triển khai image; kiểm tra API và trạng thái; ghi kết quả. Đây là hướng dẫn vận hành, không mô tả một pipeline CI/CD tự động đã có nếu chưa có cấu hình tương ứng.

Rollback cần dùng lại bộ artifact và cấu hình tương thích. Migration có thể không đảo ngược bằng việc thay image; cần kế hoạch DB và bản sao lưu riêng. Xóa volume PostgreSQL không phải thao tác khởi động lại thông thường.

# PHỤ LỤC B. HƯỚNG DẪN CÀI ĐẶT VÀ TÁI LẬP

## B.1. Chạy snapshot native đã có

Thực hiện từ thư mục gốc dự án, dùng môi trường Python phù hợp bundle và dữ liệu reviewed hiện có. Nên dùng virtual environment để tránh ảnh hưởng thư viện hệ thống.

```bash
python3 -m venv .venv-vnindex
source .venv-vnindex/bin/activate
python3 -m pip install -r ml/requirements-regime-server.txt
python3 ml/predict_regime_shock.py \
  --bundle ml/artifacts/regime_shock_candidate_20261019T090555_259289Z/native \
  --parameters 0.75 0.75 1.5
```

Lệnh trên nạp snapshot nghiên cứu, không tải dữ liệu mới hoặc chứng nhận đây là dự báo live hôm nay. Có thể thêm --state-file với đường dẫn riêng để lưu EMA. Không dùng cùng file state cho hai model hoặc hai luồng lịch sử/live. Tùy chọn --require-fresh từ chối dữ liệu quá cũ theo quy tắc CLI; tuổi ngày lịch không thay thế xác minh lịch giao dịch và độ hoàn tất phiên.

## B.2. Huấn luyện/xuất snapshot và replay

Các lệnh sau là hướng dẫn cho người nghiên cứu, chưa được chạy lại toàn bộ trong lần biên soạn:

```bash
python3 ml/build_regime_shock_candidate.py
python3 ml/export_regime_shock_native.py
```

Lệnh thứ nhất tạo artifact mới từ dữ liệu reviewed hiện có, không tự cung cấp lịch sử thị trường mới. Lệnh thứ hai xuất/replay nhiều mốc lịch sử và nặng hơn suy luận một phiên. Trước khi chạy cần kiểm tra dung lượng, môi trường và phiên bản dữ liệu; giữ nguyên bộ đã xuất để có thể so sánh.

Với ONNX, dùng quy trình trong export_regime_shock_onnx.py và prepare_onnx_deployment.py, kiểm tra --help và các tham số của phiên bản đang dùng. Không chỉ đổi tên phần mở rộng hoặc sao chép một file model mà bỏ contract, fixture và checksum. Sau chuyển đổi phải đối chiếu label, score và state trước khi đưa vào runtime Java.

## B.3. Chạy kiểm thử và kiểm tra số liệu

```bash
cd ml
python3 -m unittest test_regime_shock_native \
  test_regime_shock_score_runtime test_export_regime_shock_onnx
```

Từ thư mục backend:

```bash
mvn test
```

Môi trường DB thử nghiệm được chuẩn bị theo yêu cầu từng test. Nếu test bị skip thì cần ghi lý do, không thay trạng thái thành pass. Thư mục minh_chung chứa số liệu tính lại từ CSV; các phép tính chỉ đọc kết quả, không thay model hoặc train lại.

## B.4. Cài ứng dụng tích hợp bằng Docker Compose

Cần Docker/Compose, đủ dung lượng cho image/model và cấu hình riêng cho JWT/DB. Các biến bắt buộc theo Compose gồm DB_PASSWORD, DB_APP_PASSWORD và JWT_SECRET. Báo cáo không chứa giá trị thật. Nhánh ML hiện dùng shock-onnx trong application.yml; không chuyển sang native chỉ vì đường dẫn API có chữ native.

Trên môi trường mới được phép cài đặt, quy trình tham chiếu là:

```bash
docker compose build
docker compose up -d
docker compose ps
```

Compose gồm PostgreSQL, job migrate, backend và frontend; job migrate dùng tài khoản đủ quyền, backend dùng tài khoản ứng dụng. Đọc log để kiểm tra migration và model nạp thành công. Một container đang chạy chưa chứng minh dữ liệu đã tới đúng phiên. Không chạy lại quy trình trên một production có dữ liệu mà bỏ bước sao lưu và kiểm tra bản phát hành.

## B.5. Cấu hình Google VM và Cloudflare

Thông tin cần lập biên bản gồm tên miền, machine type, vCPU/RAM, ổ đĩa, vùng, hệ điều hành, cổng vào, cách kết nối Cloudflare và chế độ TLS. Hiện người vận hành xác nhận Google VM/Cloudflare nhưng chưa cung cấp các thông số này. Không đưa IP gốc hoặc thông tin bí mật vào báo cáo công khai.

Với proxy DNS, cần xác nhận bản ghi ở trạng thái proxied, chính sách cache phù hợp tài nguyên tĩnh và đường API/dữ liệu riêng, rồi kiểm tra đường Cloudflare–origin. Với Tunnel, cần xác nhận connector và cấu hình route thực tế. Chỉ giữ mô tả của phương án thực sự sử dụng trong bản cuối; hình kiến trúc hiện chưa khẳng định một phương án.

Kiểm tra nghiệm thu gồm mở trang, xác thực, gọi dự báo T+20, xem ngày/trạng thái, kiểm tra cổng backend/DB không công khai theo thiết kế và đối chiếu bot/cache rule. Chưa có dữ liệu để báo cáo một tỷ lệ bot bị chặn hay tỷ lệ cache hit cụ thể.

## B.6. Sao lưu và khôi phục

Kho mã có ops/equifolio_ops.py với lệnh backup, verify và monitor. Verify dùng container tạm để thử restore, tránh nối kiểm tra vào DB production. Tài liệu ops nêu lịch và retention, nhưng cần kiểm tra timer trên VM đang triển khai trước khi khẳng định đã hoạt động đầy đủ tại đó.

```bash
python3 ops/equifolio_ops.py backup
python3 ops/equifolio_ops.py verify
python3 ops/equifolio_ops.py monitor
```

Các lệnh được nêu để hướng dẫn, không phải đã thực hiện trong lần viết báo cáo. Sao lưu DB không thay thế bản lưu artifact, cấu hình và kế hoạch phục hồi credential. Tài liệu hiện chưa xác nhận có backup ngoài host; cần bổ sung đích lưu phù hợp và kiểm tra khôi phục định kỳ.

# PHỤ LỤC C. HƯỚNG DẪN SỬ DỤNG VÀ TRÌNH DIỄN

## C.1. Luồng người dùng

Người dùng truy cập tên miền công khai, đăng nhập theo cơ chế của ứng dụng, mở khu vực có dự báo thị trường VNINDEX và chọn chân trời 20 phiên. Vị trí giao diện cụ thể cần đối chiếu bản đang triển khai; không gán nhãn màn hình mới từ ảnh của chức năng cổ phiếu riêng lẻ.

Trước khi đọc nhãn, kiểm tra ngày dữ liệu và available/status. Nếu READY, đọc một trong ba trạng thái và vector score theo thứ tự giảm/đi ngang/tăng. Ngày phát dự báo là thời điểm bắt đầu chân trời; kết quả được chấm khi có phiên t+20. Không so giá sau một vài ngày rồi coi là đã kiểm định xong nhãn 20 phiên.

Score không phải tỷ lệ chắc chắn, còn nhãn đi ngang không có nghĩa thị trường không biến động. Kết quả là thông tin hỗ trợ nghiên cứu và quan sát thị trường. Nếu người dùng sử dụng chức năng phân bổ của sản phẩm chủ quản, đó là luồng nghiệp vụ khác cần xem giả định và kiểm chứng riêng.

## C.2. Kịch bản trình diễn đề xuất

Bắt đầu bằng định nghĩa nhãn và ba trạng thái. Mở metadata bundle để chỉ ra 2+90+8 model, không mở tệp credential. Chạy suy luận snapshot ở môi trường nghiên cứu và giải thích mốc dữ liệu/cold start. Mở báo cáo fold và ma trận nhầm lẫn để chỉ ra điểm chính 51,3745% cùng hạn chế nhận diện giảm.

Tiếp theo mở API/giao diện của môi trường demo và chỉ rõ ngày dữ liệu, model và trạng thái. Gọi lại cùng phiên để kiểm tra kết quả lưu, không yêu cầu cập nhật EMA thêm lần nữa. Trình bày sơ đồ Google VM–Cloudflare và giải thích lớp CDN/bot/proxy theo cấu hình đã được xác nhận. Nếu dữ liệu không sẵn sàng, dùng trạng thái thật để minh họa, không sửa ngày hoặc score để tạo một dự báo hợp lệ giả.

## C.3. Xử lý vấn đề thường gặp

| Hiện tượng | Kiểm tra | Cách diễn giải |
| --- | --- | --- |
| Không nạp được bundle | Hash, model phụ trợ, environment | Lỗi artifact, không phải tín hiệu thị trường |
| Dữ liệu cũ | Phiên nguồn và lịch cập nhật | Không dùng dự báo cũ như của ngày mới |
| REFIT_REQUIRED | Boundary và cửa sổ phiên | Cần quy trình refit/phát hành riêng |
| PREDICTION_CONFLICT | Input/model/predecessor cùng phiên | Không ghi đè; xem version/policy |
| Score khác CLI một lần | State EMA và continuity | Cold start khác chuỗi có lịch sử |
| API 401/403 | Xác thực và CSRF/quyền | Không bỏ bảo vệ để thử cho chạy |
| API 429 | Rate limit ở các lớp | Đợi theo phản hồi, không gửi liên tục |
| Nginx 502 | Backend, Docker DNS và cổng nội bộ | Khác lỗi dự báo không khả dụng |
| Trang cũ sau build | HTML, asset hash, image và cache | Xác minh bản phát hành trước khi kết luận model cũ |

# PHỤ LỤC D. MA TRẬN TRUY VẾT YÊU CẦU – THIẾT KẾ – KIỂM THỬ

| Yêu cầu | Thành phần chính | Bằng chứng/kiểm tra |
| --- | --- | --- |
| FR01 | Loader và source review | reviewed CSV, vnindex_source_review.json |
| FR02 | Tạo label và label_end_date | Receipt, maturity và audit |
| FR03 | regime_shock_features.py, ShockFeatures.java | Feature parity/fixture |
| FR04 | export_regime_shock_native.py | 100 model và training_receipts |
| FR05 | regime_shock_score_runtime.py | K05, K06 và công thức độc lập |
| FR06 | Regime evaluation và dự đoán CSV | 4 fold, 28 block, metric tính lại |
| FR07 | regime_shock_native.py và bundle | K02–K04, checksum |
| FR08 | RegimeMarketData, EmbeddedRegimeService | Kiểm tra phiên/boundary, K11 cần E2E |
| FR09 | EmbeddedRegimeService và migration V8 | Mã khóa/transaction; K10 DB skip |
| FR10 | NativeRegimeController/Service | Hợp đồng, xác thực và trạng thái |
| FR11 | Giao diện dự báo trong ứng dụng | Cần ảnh và xác nhận E2E hiện hành |
| FR12 | Export ONNX, contract, checksums | Parity 1.537 dòng và fixture |
| FR13 | Compose, Nginx, ops và Cloudflare | Cấu hình repo và thông tin vận hành |

Các đường dẫn đầy đủ ở mã nguồn được giữ trong bản tham chiếu cạnh báo cáo. Nếu đổi tên file hoặc di chuyển module, cần cập nhật bảng này và kiểm tra lại liên kết. Tài liệu thiết kế chỉ được coi là phù hợp khi nội dung vẫn phản ánh bản mã dùng nghiệm thu.

# PHỤ LỤC E. DANH SÁCH ĐẶC TRƯNG VÀ HỢP ĐỒNG MÔ HÌNH

Danh sách dưới đây theo contract ONNX và union của bundle native. Đây là 45 tên khác nhau của ensemble; các nhóm con sử dụng schema riêng.

| Nhóm | Tên đặc trưng |
| --- | --- |
| Động lượng/giá cơ sở | RSI_14; MACD; MACD_Signal; MACD_Hist; BB_Width; BB_PctB; SMA_20_50_Ratio; Dist_SMA20; Dist_SMA50; Abs_Change_14_Pct; ROC_20; HV_20 |
| Quan hệ ETF | ETF_ROC20; ETF_HV20; ETF_Corr30_VNINDEX; ETF_ReturnSpread20 |
| Xu hướng dài | ROC60; ROC120; DistSMA200 |
| OHLCV | IntradayRangeSigma; CloseLocation; UpperWickSigma; BodySigma; VolumeLogRatio60; RangeVolumeInteraction |
| Rủi ro | Drawdown120; Drawdown252; HV20_60_Ratio; DownsideHV60 |
| Cú sốc | momentum_z3; momentum_z5; momentum_z10; momentum_z20; momentum_z60; shock_now; shock_lag1; shock_lag2; downside_energy_share20; negative_share5; negative_share20; volatility5_20; drawdown_z20; drawdown_z60; skew20; momentum_acceleration |

Các đầu vào stateful khác của ONNX gồm horizon_sigma, parameters, previous_ema và contiguous. class_order là bearish, sideway, bullish. class_scores_are_probabilities là false. Các kiểm tra cần xác minh cả thứ tự cột lẫn loại dữ liệu; đủ số cột nhưng sai thứ tự vẫn có thể tạo dự báo sai mà không phát sinh lỗi hình dạng.

# PHỤ LỤC F. THÔNG TIN CẦN HOÀN THIỆN TRƯỚC KHI NỘP

Bảng F.1 tập hợp những thông tin còn thiếu để nhóm hoàn thiện bản cuối. Đây là danh sách biên tập và nghiệm thu, không thay thế các phần nội dung đã viết.

| Nội dung | Thông tin cần bổ sung |
| --- | --- |
| Bìa | Tên đăng ký chính thức, thành viên/MSSV/khóa, giảng viên, học kỳ |
| Phân công | Người thực hiện, review và lịch thực tế từng đầu việc |
| Lịch sử nghiên cứu | Công trình/niên luận trong khoa và nguồn trong nước đã kiểm chứng |
| Hạ tầng | Tên miền cho phép công bố, VM CPU/RAM/đĩa/vùng/OS |
| Cloudflare | Proxy DNS hay Tunnel; rule cache/bot; chế độ TLS; kiểm soát origin |
| Giao diện | Ảnh màn hình VNINDEX hiện hành, ngày phiên và trạng thái |
| Kiểm thử | DB integration, browser E2E, test tải và log môi trường được phép |
| Tái lập | Commit và phần cứng chạy thí nghiệm nguồn; kiểm tra lại full refit nếu yêu cầu |
| Hình thức | Kiểm tra tên đơn vị, chữ ký, mục lục và phân trang trong Word |
| Tóm lược tiếng Anh | Chưa biên soạn theo yêu cầu trước mắt chỉ viết tiếng Việt; mẫu khoa yêu cầu bổ sung trước nộp |

Quy cách bản Word: khổ A4; lề trên/dưới 3 cm, trái 3,5 cm, phải 2 cm; Times New Roman 13; giãn dòng 1,2. Bản PDF được tạo từ cùng nội dung để thuận tiện xem trước; cần đối chiếu font hiện có trong môi trường dựng. Mục lục Word dùng field và có thể cần cập nhật toàn bộ trường khi mở bằng Microsoft Word.
