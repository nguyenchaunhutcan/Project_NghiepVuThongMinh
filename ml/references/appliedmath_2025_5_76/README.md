# Kiểm tra bài MDPI người dùng gửi — 26/10/2026

Nguồn: https://www.mdpi.com/2673-9909/5/3/76
DOI: 10.3390/appliedmath5030076. Stock Market Prediction Using Machine Learning and Deep Learning Techniques: A Review (2025). Đã tải PDF từ CDN nhà xuất bản, lưu paper.pdf và bản trích text paper.txt.

Đây là review nhiều nghiên cứu, không phải một benchmark thống nhất hoặc một recipe duy nhất đạt 7x% trên mọi thị trường.

## Những con số 7x% được nhắc tới

- 72%: mục RNN, tài liệu [86], Di Persio & Honchar (2017). ĐÃ ĐỌC PDF GỐC: https://www.naun.org/main/NAUN/mcs/2017/a042002-041.pdf và lưu google_rnn_2017.pdf.
- 74,6%: mục fundamental analysis, tài liệu [12], Dutta et al. (2012), dự báo hiệu suất cổ phiếu Ấn Độ theo lợi suất một năm so benchmark như Nifty, sử dụng các tỷ số tài chính. Trong lần này mới xác minh review mô tả như vậy, chưa đọc tài liệu gốc nên chưa kết luận nhãn/split cụ thể.
- 76%: mục SVM, tài liệu [40], review mô tả là accuracy phân tích sentiment. Không tự xem đây là accuracy tăng/giảm giá sau 20 phiên; chưa đọc tài liệu gốc.

## Recipe 72% trong nghiên cứu gốc

GOOGL, dữ liệu ngày 2012–2016. Đầu vào cửa sổ 30 ngày OHLCV, normalization về [-1,1], nhãn nhị phân từ giá đóng cửa cuối cửa sổ so giá tương lai. Chia train/test 90/10 theo lịch sử, shuffle bên trong hai phần sau chia. Họ so RNN/LSTM/GRU, 2 lớp recurrent xếp chồng, đầu ra softmax, tanh, Adam, train 100 epochs; có thử dropout. Bài ghi khoảng 72% cho chân trời 5 ngày, khoảng 71% cho 10 ngày, khoảng 66% cho ngày tiếp theo. Không phải accuracy 72% cho nhiều mã Việt Nam sau 20 phiên.

Các chỗ cần cẩn trọng khi tái hiện: mục preprocessing có mâu thuẫn chữ 30 days / 30 minutes; số units từng lớp, batch size và seed không được xác định đầy đủ trong phần mô tả đã đọc. Không tự bịa các thông số đó thành recipe gốc. Bài mô tả chia thời gian nhưng không chỉ rõ purge nhãn vượt ranh giới hoặc validation độc lập để chọn epoch/horizon. Đây là điểm cần kiểm tra thêm, chưa đủ căn cứ kết luận họ có rò rỉ dữ liệu. Accuracy 72% là kết quả tác giả báo cáo, chưa được tái lập trong repo này.

## Đối chiếu với repo

Bản RBF xấp xỉ: 54,61% cho 20 phiên, cùng 22.481 mẫu hồi cứu 30 cổ phiếu Việt Nam; CatBoost 53,93%. Không so trực tiếp những số đó với 72% vì khác mã, thị trường, chân trời và bộ kiểm định. Repo đã có thử LSTM/GRU theo một bài IJSR khác; không được gọi các vòng đó là đã tái hiện đúng bài Google 2017.

Hướng thí nghiệm rút ra (CHƯA CHẠY): sequence OHLCV 30 phiên + LSTM/GRU; giữ all-history từ 2006 như người dùng yêu cầu; so T+5, T+10, T+20 riêng. T+20 vẫn là mục tiêu sản phẩm hiện tại, không đổi nó thành T+5 chỉ để lấy accuracy cao. Mỗi horizon chọn bằng validation, purge theo label_end, normalization fit chỉ trên train hoặc mỗi cửa sổ quá khứ; báo accuracy/balanced/AUC và majority baseline trên cùng mẫu. Ghi rõ mọi tham số phải tự chọn do bài gốc thiếu. Không hứa đạt 70% trên dữ liệu Việt Nam.

## Đã lưu kết quả vòng trước

Báo cáo/predictions/protocol: ml/reports/admin_kernels_20261026/.
CatBoost ONNX: ml/reports/admin_full_history_20261026/candidate.onnx.
Bản RBF được refit toàn bộ nhãn trưởng thành và lưu riêng tại ml/artifacts/admin_rbf_full_history_20261026/model.joblib cùng contract, checksum và kiểm tra load lại. Không thay model backend. Joblib chỉ tải từ artifact tin cậy do repo tạo.
