# Kết quả triển khai và train model cổ phiếu/ETF

Ngày: 2026-10-23. **Trạng thái: đã có pipeline chạy được và model nghiên cứu; CHƯA ĐẠT tiêu chí đưa vào ứng dụng.** Không thay model VNINDEX, không tạo giao dịch, không thay frontend/backend production.

Cập nhật lượt tiếp theo: xem [tiến độ v2 và dự báo giấy](TIEN_DO_MODEL_CO_PHIEU_ETF_V2_2026-10-23.md). Đã đối chiếu thêm nguồn và phát hành dự báo giấy; model thị trường giữ nguyên. Kết luận chưa duyệt ML vẫn được giữ.

## Đã thực hiện

- Tách pipeline nghiên cứu độc lập: tải dữ liệu, snapshot/checksum, kiểm toán, đặc trưng/nhãn, chia thời gian có purge, train, so đối chứng, xuất ONNX, kiểm tra Java, preview offline.
- Tải 30 cổ phiếu + 3 ETF + VNINDEX từ KBS, giai đoạn 2021-01-04 đến 2026-10-22. Giữ phản hồi JSON gốc và thời điểm tải.
- Vietcap trả HTTP 403 cho các request trong lần tải này. Không tự coi KBS là nguồn đã được đối chiếu; có bước chọn KBS tường minh sang snapshot mới.
- Không dùng ma trận cũ có backfill, không ghi đè dữ liệu raw cũ, không tự điều chỉnh sự kiện doanh nghiệp.
- Có 39.439 dòng đặc trưng trong panel nghiên cứu. Thiếu giá/volume và cửa sổ nhãn không hoàn chỉnh không được thay bằng số liệu giả.
- Lượt 1: hồi quy Ridge, LightGBM, CatBoost; thử học chung và tách nhóm cổ phiếu/ETF.
- Lượt 2: bổ sung LightGBM xếp hạng theo ngày, quy đổi điểm sang đơn vị lợi suất vượt chuẩn bằng bước hiệu chỉnh theo thời gian bên trong train. Tổng 15 cấu hình/phương án trong lượt này, lựa chọn qua 3 giai đoạn validation rồi kiểm tra 5 giai đoạn development phía sau.
- Có kiểm tra seed 7, 42, 99. Các kết quả nhánh ranker được chọn trùng nhau trong thiết lập deterministic này; không coi đây là bằng chứng mạnh về độ bền khi thay đổi đặc trưng/cửa sổ.

## Dữ liệu vẫn chưa đạt chuẩn triển khai

- Chưa xác minh đầy đủ cách nguồn điều chỉnh cổ tức/chia tách.
- Chưa có hai nguồn broker đồng thuận cho bộ cổ phiếu mới.
- Rổ là các mã hiện có trong app, không phải rổ VN30 theo từng thời điểm lịch sử; không bao gồm mã hủy niêm yết.
- ETF có phiên thiếu/không giao dịch. Cửa sổ đặc trưng yêu cầu dữ liệu đầy đủ khiến một số giai đoạn không có mẫu ETF để chấm. Không thể lấy điểm chung để tuyên bố model ETF đã tốt.
- Các đoạn lịch sử đã được nghiên cứu trước đây, nên kết quả được gắn DEVELOPMENT, không phải holdout độc lập mới.

## Kết quả ứng viên tốt nhất của lượt 2

Ứng viên: LightGBM ranker, 200 cây, 7 lá, học tách cổ phiếu/ETF. Chọn bằng validation, không chọn seed theo điểm development.

Tương quan thứ hạng dự báo với lợi suất tương lai, chấm theo ngày. Ngày model cho cùng điểm các mã được tính là kỹ năng bằng 0, không bỏ qua ngày khó:

| Giai đoạn development | Rank IC toàn rổ |
|---|---:|
| Nửa cuối 2024 | 0,0191 |
| Nửa đầu 2025 | 0,0747 |
| Nửa cuối 2025 | 0,1118 |
| Nửa đầu 2026 | -0,0324 |
| Nửa cuối 2026 đến phần đủ nhãn | 0,0299 |

- 4/5 giai đoạn có IC dương, nhưng tín hiệu yếu và thay đổi giữa các giai đoạn.
- Nhóm cổ phiếu riêng có IC âm ở nửa đầu 2026; nửa cuối 2026 trong đánh giá walk-forward có điểm không phân biệt các mã, IC bằng 0. Không gọi đây là khả năng xếp hạng ổn định.
- ETF riêng có các giai đoạn không đủ mẫu và các giai đoạn yếu; chưa đủ bằng chứng chất lượng.
- Bộ chia vốn có trần mặc định 35%/mã, nâng trần tối thiểu lên 1/n nếu tập chọn quá nhỏ để bảo đảm bài toán khả thi. Đây là chính sách nghiên cứu, chưa ánh xạ thành khẩu vị người dùng trong app.

## Kiểm tra chia vốn và chi phí

Có phép sàng lọc danh mục dùng lô 100, ngân sách giả định 100 triệu, rủi ro 5, trần tỷ trọng, giá mở cửa phiên kế tiếp và tái cân bằng mỗi 20 phiên. Có đối chiếu chia đều, động lượng, tối ưu lợi suất/hiệp phương sai lịch sử và giữ nguyên danh mục.

**Đây chưa phải backtest giao dịch được chứng nhận:** phí mua 0,2%, bán 0,3% là giả định sàng lọc; chưa xác nhận tác động thị trường và cơ chế tiền/chứng khoán khả dụng. Có hai block thiếu định giá/phiên giao dịch bị loại nguyên block và đánh dấu lỗi, vì vậy không thể diễn giải đường NAV như một lịch giao dịch đầy đủ liên tục.

Khoảng tin cậy 95% của chênh lệch lợi suất từng kỳ model so đối chứng, bootstrap theo khối:

| So với | Khoảng ở chi phí cơ sở |
|---|---:|
| Chia đều | -0,086 đến +3,287 điểm phần trăm/kỳ |
| Tối ưu lịch sử | -3,749 đến +2,660 điểm phần trăm/kỳ |

Cả hai khoảng đều chứa 0. Chi phí tăng 1,5 và 2 lần vẫn không cho bằng chứng lợi thế rõ ràng. Phép kiểm tra nhạy chi phí diễn ra sau train, được ghi là phân tích development; không phải test độc lập.

**Kết luận: CHƯA ĐẠT.** Không chuyển mục tiêu sang “ít rủi ro hơn” để hợp thức hóa ứng viên sau khi nhìn thấy kết quả.

## Kiểm tra kỹ thuật

- 12 test hành vi qua: không nhìn trước tương lai, vào lệnh phiên kế tiếp, nhãn đủ 20 phiên, purge theo thời điểm kết thúc nhãn, không backfill, không tạo lịch sử trước niêm yết, dữ liệu trùng/checksum lỗi bị chặn, giới hạn tỷ trọng và ngày dự báo phẳng không bị bỏ qua.
- Image `equifolio-equity-research` đã build và chạy lại đủ 12 test bằng UID người dùng, mount source chỉ đọc.
- Hai model ONNX tách nhóm đã xuất thành công.
- So Python và ONNX Runtime; sau đó chạy Java với đúng JAR `onnxruntime-1.17.1` lấy từ backend hiện tại: 300 mẫu/nhóm, tổng 600 mẫu.
- Sai số tuyệt đối lớn nhất: cổ phiếu khoảng 6,2e-10, ETF khoảng 1,02e-8, trong dung sai đã đặt.
- Preview offline tạo điểm cho 33 mã, dùng dữ liệu đặc trưng 2026-10-22. Gắn nhãn OFFLINE, không phải khuyến nghị giao dịch và không giả vờ đã phát hành dự báo vào ngày dữ liệu.

## File và kết quả để xem lại

- Pipeline và hướng dẫn: `ml/README_EQUITY.md`.
- Snapshot KBS: `ml/data/research/equity_20261023_kbs_v1/manifest.json`.
- Lượt train: `ml/reports/equity_v1/20261023_run1/`, `ml/reports/equity_v1/20261023_run2/`.
- Báo cáo sau sửa mẫu số IC và kiểm tra chi phí: `ml/reports/equity_v1/20261023_review/review.json`.
- Model nghiên cứu đóng băng + bằng chứng Java: `ml/artifacts/equity_20261023_candidate_v1/`.
- Preview: `ml/reports/equity_v1/20261023_offline_preview/preview.json`.
- Thư mục report/data/artifact theo quy tắc ignore hiện có. File đang có trên workspace nhưng phần lớn không được Git theo dõi; lưu snapshot/model/report cùng nhau khi chuyển máy.

## Công việc còn lại trước khi có thể đưa vào app

1. Bổ sung nguồn đối chiếu truy cập được, xác nhận quyền điều chỉnh giá và xử lý các phiên ETF không có giao dịch.
2. Cải thiện độ ổn định của xếp hạng cổ phiếu và đánh giá ETF riêng. Giới hạn tìm kiếm theo protocol, giữ toàn bộ lịch sử thử nghiệm.
3. Hoàn thiện mô phỏng thực thi và giới hạn phù hợp khẩu vị; kiểm tra trên các tập con mã người dùng thực sự chọn.
4. Khóa ứng viên, phát hành/lưu dự báo tiến về tương lai rồi chờ đủ nhãn 20 phiên để chấm tập mới chưa dùng để chọn model.
5. Chỉ khi vượt đối chứng và các cổng dữ liệu/thực thi mới tích hợp vào tab Tối ưu danh mục và đề xuất kích hoạt. Không tự kích hoạt sau job train.
