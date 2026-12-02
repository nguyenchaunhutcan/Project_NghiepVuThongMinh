# Kế hoạch model cổ phiếu và ETF

Ngày lập: 2026-10-23. Đã triển khai pipeline và chạy hai lượt nghiên cứu; ứng viên CHƯA ĐẠT, chưa thay model production. Xem kết quả trong `KET_QUA_MODEL_CO_PHIEU_ETF_2026-10-23.md`.

## 1. Mục đích sản phẩm

- Tín hiệu thị trường xác định ngân sách dành cho nhóm cổ phiếu/ETF cổ phiếu.
- Tối ưu danh mục đánh giá các mã người dùng chọn và đề xuất chia ngân sách đó.
- Model tạo dự báo từng mã; bộ phân bổ kết hợp dự báo, rủi ro, tương quan, thanh khoản và khẩu vị khảo sát.
- Không đồng nhất điểm dự báo với xác suất. Không dùng trực tiếp model VNINDEX hiện tại để dự báo từng mã.
- Người dùng xem kế hoạch rồi xác nhận riêng. Train và kiểm thử không tạo giao dịch thật.

## 2. Phạm vi phiên bản đầu

- Kỳ hạn chính: 20 phiên giao dịch. Chỉ mở thêm 60/120 phiên sau khi từng kỳ hạn vượt qua đánh giá độc lập.
- Rổ nghiên cứu ban đầu: các mã trong bộ 30 cổ phiếu hiện có và 3 ETF E1VFVN30, FUEVFVND, FUEVN100, sau kiểm tra dữ liệu.
- Đây là rổ cố định của ứng dụng, không mặc nhiên là thành phần VN30 lịch sử. Nếu không có lịch sử thành phần chỉ số và mã hủy niêm yết, báo cáo phải ghi giới hạn thiên lệch sống sót.
- Chỉ hỗ trợ mã vượt kiểm tra lịch sử, độ mới, thanh khoản. Mã không đủ dữ liệu hiển thị chưa có đánh giá; không gán dự báo giả.
- Huấn luyện model học chung nhiều mã, xuất dự báo riêng cho từng mã. So sánh với phương án tách nhóm cổ phiếu/ETF; không mặc định ETF có đặc tính giống cổ phiếu đơn lẻ.

## 3. Hiện trạng đã kiểm tra

- `HistoricalOptimizer.java` hiện dùng lợi suất trung bình và hiệp phương sai từ giá lịch sử, chưa sử dụng model dự báo từng mã.
- Các CSV thô mẫu FPT, HPG có 1.305 dòng, 2021-10-01 đến 2026-10-01; VNINDEX có 1.430 dòng, 2021-01-04 đến 2026-10-01.
- E1VFVN30 có 724 dòng; FUEVFVND và FUEVN100 có 789 dòng mỗi mã. Phải kiểm tra ngày thiếu và phiên không giao dịch trước khi dùng.
- Bảng market_prices trong DB hiện chủ yếu có giá từ 2024-05 đến 2026-10, không thay thế ngay cho bộ OHLCV thô dài hơn.
- `fetch_market_data.py` tạo ma trận bằng `ffill().bfill()`. Không dùng ma trận này trực tiếp để train/kiểm thử; đọc dữ liệu thô và xây quy trình xử lý thiếu riêng.
- File thô mẫu có phiên khối lượng bằng 0. Không mặc định luôn mua/bán được tại giá ghi nhận.
- `holdout_exposure.json` và các báo cáo cũ có ghi nhận giai đoạn VNINDEX đã được xem. Không gọi lại các giai đoạn đã dùng để lựa chọn chiến lược thị trường là kiểm thử cuối hoàn toàn độc lập của toàn hệ thống mới.
- Đây là kiểm kê ban đầu, chưa xác nhận dữ liệu đã điều chỉnh cổ tức/chia tách hay toàn bộ dữ liệu đủ chất lượng.

## 4. Dữ liệu và nhãn

1. Đóng băng snapshot có nguồn, thời điểm tải, checksum và báo cáo phủ dữ liệu từng mã.
2. Kiểm tra lịch giao dịch, trùng ngày, OHLC, đơn vị giá/khối lượng, thiếu phiên, giá đứng yên, thanh khoản, cổ tức/chia tách và mức độ điều chỉnh giá giữa các nguồn.
3. Không backfill từ tương lai. Không tạo OHLCV giả. Mã chưa niêm yết/không giao dịch không được coi là có thể mua bán.
4. Đặc trưng gồm lợi suất quá khứ, động lượng, biến động, sụt giảm, quan hệ với thị trường và thanh khoản. Mỗi đặc trưng chỉ được dùng thông tin đã biết tại thời điểm dự báo.
5. Bản đầu dùng OHLCV và thị trường. Chưa thêm tin tức/báo cáo tài chính khi chưa có dấu thời gian công bố đáng tin cậy.
6. Nhãn chính: lợi suất 20 phiên vượt chuẩn thị trường, với ngày vào lệnh sớm nhất là phiên kế tiếp sau khi có đủ dữ liệu đóng cửa. Chốt giá vào/ra và cách xử lý ngày không giao dịch trước khi chạy tìm kiếm model.
7. Cách điều chỉnh quyền và chuẩn so sánh phải nhất quán. Nếu chỉ có lợi suất giá thì ghi đúng như vậy, không gọi thành tổng lợi suất gồm cổ tức.
8. Đầu ra triển vọng chính là điểm/lợi suất vượt chuẩn. Chỉ hiển thị phần trăm tăng giá tuyệt đối nếu có mô hình thành phần dự báo và đánh giá riêng; không cộng bừa lợi suất thị trường lịch sử vào điểm xếp hạng.

## 5. Các model ứng viên

- Mốc đơn giản: dự báo không có lợi thế, động lượng và hồi quy Ridge.
- Ứng viên chính: LightGBM và CatBoost hồi quy lợi suất vượt chuẩn; thử bài toán xếp hạng theo ngày nếu hồi quy không cho xếp hạng ổn định.
- Không chọn trước model chiến thắng. Không mặc định ensemble/deep learning tốt hơn; chỉ thử tiếp khi kết quả ngoài mẫu và thời gian tính toán chứng minh có ích.
- Dùng bộ đặc trưng số để giữ đường xuất ONNX khả thi. Với CatBoost, ONNX chỉ hỗ trợ đặc trưng số; khả năng xuất của từng objective phải được kiểm tra sớm.
- Giới hạn tìm kiếm khởi đầu: tối đa 30 cấu hình mỗi họ model trên tập phát triển. Ghi log toàn bộ thử nghiệm. Khóa cấu hình cuối rồi kiểm tra độ nhạy qua nhiều seed; không chọn seed nhờ điểm kiểm thử cuối.

## 6. Đánh giá không nhìn trước tương lai

- Chia theo ngày trên toàn bộ các mã: cùng ngày thuộc cùng một phần dữ liệu. Không chia ngẫu nhiên từng dòng cổ phiếu.
- Walk-forward nhiều giai đoạn, huấn luyện quá khứ và kiểm tra đoạn phía sau. Loại nhãn train có cửa sổ tương lai chạm vào validation/test; khoảng cách tính theo phiên và thời điểm nhãn, không theo số dòng của panel nhiều mã.
- Fit biến đổi dữ liệu, chọn đặc trưng, điều chỉnh dự báo và chọn tham số phân bổ chỉ trong train/validation tương ứng.
- Tập cuối được khóa trước khi chọn model; không dùng để chọn chỉ báo, phí hay giới hạn tỷ trọng. Nếu đã xem và quay lại sửa, đoạn đó trở thành dữ liệu phát triển.
- Kiểm kê lịch sử tiếp xúc dữ liệu và các chiến lược cũ trước khi tuyên bố tập cuối độc lập. Khi chưa có tập cuối sạch đủ nhãn, báo cáo kết quả phát triển và chạy dự báo tiến về tương lai; không thay nhãn thành kiểm thử cuối.
- Kết quả 20 phiên chỉ được chấm sau khi đủ thời gian biết kết quả. Chạy mô phỏng vài ngày không chứng minh chất lượng dự báo 20 phiên.

## 7. Thế nào là model đủ tốt

Đăng ký ngưỡng và cách tính trước tìm kiếm model. Có hai nhóm kiểm tra:

### Dự báo từng mã

- Khả năng xếp hạng triển vọng theo ngày: tương quan thứ hạng với kết quả tương lai, chênh lệch lợi suất nhóm điểm cao/thấp.
- Sai số và độ lệch dự báo; kiểm tra nhóm điểm cao có thực sự tốt hơn nhóm điểm thấp trên dữ liệu ngoài mẫu.
- Báo cáo riêng từng fold, cổ phiếu/ETF, nhóm thanh khoản và các giai đoạn thị trường; không chỉ đưa một điểm trung bình.
- Nếu bổ sung xác suất tăng, phải đánh giá hiệu chỉnh xác suất riêng trước khi hiển thị dạng phần trăm tin cậy.

### Chất lượng danh mục sau chi phí

- Đối chiếu: chia đều, theo động lượng, tối ưu lịch sử hiện tại, danh mục không thay đổi; thêm chuẩn ETF phù hợp để tham khảo.
- So sánh cùng rổ có thể giao dịch, cùng ngân sách cổ phiếu, cùng lịch tái cân bằng và cùng chi phí. Tách giá trị model từng mã khỏi ảnh hưởng của model thị trường.
- Tính phí, thuế, chênh lệch giá/trượt giá, lô giao dịch, tiền dư, hạn chế thanh khoản và thời điểm tiền/chứng khoán khả dụng. Chốt giả định và nguồn chi phí trước backtest.
- Báo cáo lợi nhuận sau phí, mức sụt giảm lớn nhất, lợi nhuận theo rủi ro, vòng quay và độ tập trung.
- Cổng nghiệm thu đề xuất: tín hiệu xếp hạng dương và chiến lược có lợi thế sau phí trên ít nhất 2/3 số fold; trên tập cuối sạch, cận dưới khoảng tin cậy 95% của lợi thế sau phí so với chia đều và tối ưu lịch sử phải lớn hơn 0, theo phép bootstrap khối được chốt trước. Nếu mẫu không đủ để kết luận thì ghi chưa đủ bằng chứng.
- Khoảng tin cậy giữ nguyên cấu trúc thời gian và quan hệ cùng ngày giữa các mã; không xem mỗi mã/mỗi nhãn 20 phiên chồng nhau là mẫu độc lập.
- Mức sụt giảm và độ tập trung phải trong giới hạn được chốt theo khẩu vị. Chưa chốt giới hạn thì chưa được coi là qua cổng triển khai.
- Nếu một mục tiêu chỉ là cải thiện rủi ro, phải đăng ký trước; không đổi từ mục tiêu lợi nhuận sang mục tiêu rủi ro sau khi nhìn thấy kết quả xấu.
- Chưa vượt đối chứng hoặc chỉ tốt nhờ một mã/một giai đoạn: giữ phương án đối chứng, chưa triển khai model mới.

## 8. Từ dự báo đến tỷ trọng

- Không biến điểm thô thành phần trăm vốn bằng phép chia tổng điểm.
- Kết hợp dự báo đã đánh giá với hiệp phương sai/rủi ro, khẩu vị khảo sát, chi phí điều chuyển và giới hạn thanh khoản.
- Có giới hạn tỷ trọng mỗi mã và nhóm ngành khi đủ dữ liệu ngành. Kiểm tra tính khả thi khi người dùng chỉ chọn ít mã, tránh tổng trần nhỏ hơn 100%.
- Chốt chính sách khi mọi mã có triển vọng kém: giữ phân bổ nền hay đề nghị giảm ngân sách cổ phiếu. Không âm thầm chuyển tiền giữa nhóm tài sản ngoài chế độ người dùng đã chọn.
- Xem ETF và cổ phiếu trùng thành phần là giới hạn cần giải thích. Chưa có dữ liệu thành phần ETF theo thời điểm thì không tuyên bố đã kiểm soát toàn bộ rủi ro tập trung bên trong ETF.
- Với tập con mã người dùng chọn, đánh giá riêng độ ổn định và ràng buộc phân bổ; chất lượng trên toàn rổ không bảo đảm chất lượng mọi tập con.

## 9. Đóng gói và tích hợp

- Xuất model ONNX kèm hợp đồng đặc trưng, thứ tự cột, quy tắc xử lý thiếu, kỳ hạn, phạm vi mã, ngày hết dữ liệu train, phiên bản và checksum.
- So dự báo Python và Java trên dữ liệu cố định và trường hợp biên; yêu cầu sai số trong dung sai đã công bố, thứ hạng/hướng điều chỉnh nhất quán. Không chỉ kiểm tra nạp file thành công.
- Dự báo tiến về tương lai, lưu thời điểm phát hành và ngày dữ liệu để chấm lại sau khi đủ nhãn. Không ghi đè dự báo cũ bằng kết quả tính lại có thêm dữ liệu.
- UI cho biết triển vọng từng mã, tỷ trọng đề xuất, số tiền dự kiến, nguồn/thời điểm dữ liệu và lý do chính. Không dùng điểm thô giả làm xác suất.
- Bản cũ còn hoạt động để quay lại khi dữ liệu/model lỗi. Không tự kích hoạt model mới khi job train kết thúc.

## 10. Trình tự và sản phẩm bàn giao

1. Kiểm toán dữ liệu và snapshot: báo cáo mã đủ/thiếu dữ liệu, quyền điều chỉnh giá, phạm vi và nguồn.
2. Chốt protocol: nhãn, phiên vào/ra lệnh, mốc chia thời gian, dữ liệu đã xem, chi phí, ngưỡng chất lượng và ngân sách thử nghiệm.
3. Chạy đối chứng và các ứng viên: log tham số, dự báo ngoài mẫu, bảng so sánh và kiểm tra rò rỉ dữ liệu.
4. Khóa ứng viên: chấm tập cuối sạch nếu đủ điều kiện, báo cáo cả kết quả không đạt và giới hạn.
5. Đóng gói ONNX + kiểm tra Java + dự báo tiến về tương lai, sau đó mới đề xuất kích hoạt trong ứng dụng.

Chưa cam kết accuracy, lợi nhuận hay thời hạn train trước bước 1–2. Ưu tiên chất lượng được kiểm chứng và kết quả có thể tái lập.

## Tài liệu kỹ thuật đã đối chiếu

- scikit-learn TimeSeriesSplit: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html
- CatBoost ONNX: https://catboost.ai/docs/en/concepts/apply-onnx-ml
