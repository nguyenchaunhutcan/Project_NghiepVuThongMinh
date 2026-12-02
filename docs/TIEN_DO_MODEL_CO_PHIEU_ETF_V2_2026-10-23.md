# Tiếp tục model từng cổ phiếu và ETF — 23/10/2026

**Trạng thái: đã chạy thêm nghiên cứu, nâng kiểm tra dữ liệu và tạo dự báo giấy; chưa duyệt ML để phân bổ vốn thật. Model xu hướng thị trường không thay đổi.**

## Bảo vệ model thị trường

Đã ghi checksum trước/sau cho 44 file trong tài nguyên model, mã optimizer Java và cấu hình liên quan. Kết quả: không file nào đổi. ID container backend, image và thời điểm khởi động cũng giữ nguyên; không restart/redeploy backend hay frontend trong lượt này.

Bằng chứng: `ml/reports/equity_v2/20261023_run2/market_guard.json`. Mọi script, snapshot và model mới đều ở namespace equity; không ghi vào tài nguyên shock/regime đang dùng.

## Kiểm tra nguồn bổ sung

- Lấy bằng chứng từ VNDIRECT và DNSE, giữ nguyên phản hồi gốc.
- VNDIRECT đối chiếu được đủ 33 mã, 47.622 điểm cùng ngày với KBS. 44.907 điểm lệch không quá 0,3%; hai điểm lệch trên 1% được ghi rõ.
- Hai điểm trên là BCM 2021-07-21 và VNM 2025-05-13. DNSE gần KBS hơn ở hai điểm này; không thay giá bằng trung bình hay chọn giá theo điểm model.
- DNSE có ngày trả hai nến khác nhau cho cùng phiên. Giữ cả hai nến làm bằng chứng và loại ngày mơ hồ khỏi phép đối chiếu thứ cấp; không loại ngày đó khỏi lịch chính.
- Sau xử lý trùng tường minh, DNSE có 47.588 điểm đối chiếu, 45.333 điểm trong 0,3%, 105 điểm lệch trên 1%.
- Gộp bằng chứng: 46.084/47.622 giá KBS có ít nhất một nguồn thứ cấp đồng thuận trong 0,3%; 1.538 điểm vẫn cần review theo ngưỡng này. Không gọi bộ dữ liệu là đã được chứng nhận hoàn toàn.
- Đồng thuận broker không tự chứng minh phương pháp điều chỉnh cổ tức/chia tách hay tính độc lập của nguồn cấp dữ liệu.

Không sửa canonical KBS hay dữ liệu của model thị trường. Mọi quyết định giá được lưu ở `ml/data/research/equity_20261023_resolution_v2/decisions.csv`.

## Pipeline v2

- Giá gần nhất chỉ được dùng làm thông tin quá khứ để tạo đặc trưng, giới hạn năm phiên; tuyệt đối không trở thành giá khớp lệnh.
- ETF không còn bị mất toàn bộ cửa sổ 200 phiên chỉ do thiếu một nến. Có chỉ báo độ phủ và kiểm tra phiên hiện tại thực sự giao dịch.
- Bổ sung thứ hạng đặc trưng theo từng ngày, sức mạnh tương đối, beta/tương quan, nhiều cửa sổ học và hồi quy robust.
- Lưu điểm thứ hạng nguyên bản, không ép cả nhóm thành điểm bằng nhau chỉ vì bước quy đổi sang lợi suất không tìm được hệ số dương.
- Mô phỏng theo từng ngày, giữ sổ tiền mặt và cổ phiếu, tiền bán chờ về, lô 100, giá mở cửa phiên sau, phí và trượt giá giả định.
- Phiên không giao dịch không bị bỏ nguyên đoạn backtest: không giao dịch mã đó và định giá bằng thông tin đã biết từ hôm trước. Có log định giá cũ.
- Mô phỏng vẫn là nghiên cứu: độ trễ hai phiên, chi phí và cơ chế khớp cần xác minh với quy định/đặc tính thực thi trước khi coi là chứng nhận giao dịch. Giá điều chỉnh của nguồn chưa phải giá khớp lịch sử đã xác minh.
- Tất cả nhãn dùng để chọn model/chính sách phải hoàn tất trước cuối validation; không để nhãn cuối validation kéo vào đầu giai đoạn đánh giá phía sau.

Một lượt ban đầu được hủy khi kiểm tra phát hiện cần chặn cửa sổ nhãn validation; có `ABORTED.txt`. Kết quả dưới đây lấy từ run2, không dùng lượt đã hủy.

## Kết quả

Đã chạy thêm 12 cấu hình LightGBM xếp hạng/hồi quy robust và 8 cấu hình Ridge học thích nghi mỗi 20 phiên. Các lượt đều là nghiên cứu trên lịch sử đã được xem, không phải holdout mới.

| Giai đoạn | IC v2 | IC cập nhật mỗi 20 phiên |
|---|---:|---:|
| Nửa cuối 2024 | 0,0269 | 0,0409 |
| Nửa đầu 2025 | 0,0763 | 0,0164 |
| Nửa cuối 2025 | 0,1191 | -0,0242 |
| Nửa đầu 2026 | -0,0085 | -0,0652 |
| Nửa cuối 2026 đủ nhãn | 0,0670 | 0,0904 |

- V2 chọn hồi quy Huber, 7 lá, cửa sổ 504 phiên; validation IC trung bình vẫn âm, khoảng -0,0661.
- Nhánh thích nghi chọn Ridge, cửa sổ 252 phiên, alpha 10, học thứ hạng; validation IC trung bình khoảng +0,0409.
- Kết quả qua các giai đoạn chưa ổn định. Không tuyên bố model mới tốt hơn chỉ vì một fold đẹp.
- Chọn phần điều chỉnh ML bằng validation sau phí trong các mức 0%, 25%, 50%, 75%: **cả hai nhánh đều chọn 0%**. Đây là giữ bộ phân bổ nền, không phải bằng chứng “ML thắng”.
- Đã chạy cả rổ, tập ví dụ FPT/HPG/TCB/MBB/VNM/E1VFVN30, nhóm ETF riêng và các mức chi phí cao hơn. Không lấy kết quả một tập con thuận lợi để thay tiêu chí nghiệm thu chung.
- MAE nằm trong JSON gốc v2 không được diễn giải như sai số lợi suất: model trả điểm thứ hạng/điểm chuẩn hóa, khác đơn vị với lợi suất. Nhánh thích nghi loại chỉ số khác đơn vị này khỏi báo cáo.

**Kết luận vẫn là chưa đạt để kích hoạt ML phân bổ vốn.** Không ép dùng ML, không đổi mục tiêu nghiệm thu sau khi nhìn thấy kết quả.

## Dự báo giấy đã được ghi nhận

- Snapshot mới chứa phiên đóng cửa 2026-10-23, tải sau 16:00 giờ Việt Nam.
- Chọn cấu hình Ridge bằng validation đã khóa, fit trên các nhãn hoàn tất đến phiên đóng cửa, xuất ONNX riêng.
- Tạo bản ghi lúc **23:52:17 ngày 23/10/2026 giờ Việt Nam**, trước phiên vào lệnh giả định trong tương lai.
- 33 mã có điểm dự báo; đây là điểm thứ hạng, không phải xác suất tăng hay phần trăm lãi kỳ vọng.
- Artifact: `ml/artifacts/equity_paper_20261023_v3/forecast.json`, `ranking.onnx`, fixture và bằng chứng Java.
- Bộ chấm dùng phiên giao dịch thực tế đầu tiên sau ngày đặc trưng làm điểm vào, rồi giá mở cửa sau 20 khoảng phiên làm điểm ra. Cần 21 giá mở cửa tương lai để có 20 khoảng lợi suất.
- Lúc khởi tạo có 0 giá mở cửa tương lai. Bộ chấm trả `WAITING_FOR_MATURED_LABELS`; không có kết quả chính xác/lợi nhuận được bịa ra.
- Một đợt dự báo đủ nhãn vẫn chưa chứng minh lợi thế ổn định. Cần nhiều ngày phát hành, nguồn giá được review và đánh giá danh mục trước khi xét duyệt.
- Có CLI thu thập, phát hành và chấm. **Chưa tạo cron/job chạy hằng ngày**, chưa xuất bản dự báo này lên UI và không tạo lệnh mua bán.

## Kiểm tra và khả năng chạy lại

- 25 test equity qua: gồm 12 bài trước, 8 bài cho đặc trưng/sổ mô phỏng mới và 5 bài chống phát hành/chấm dự báo giấy sai thời điểm.
- Java chạy model giấy với đúng ONNX Runtime 1.17.1 của backend, kiểm tra đủ 33 mã; sai số lớn nhất khoảng 1,02e-8.
- Toàn bộ mã, config, snapshot/checksum, báo cáo, model ONNX, thời điểm phát hành và kết quả chờ chấm được giữ riêng.
- Dùng image `equifolio-equity-research` hiện có, mount source và chạy các CLI trong `ml/README_EQUITY.md`.

## Còn cần để đạt yêu cầu chất lượng

1. Review các điểm giá chưa đồng thuận và phương pháp điều chỉnh quyền; phân biệt giá dùng để học với giá thực thi/lô lịch sử.
2. Tích lũy dự báo giấy và nhãn tương lai đủ thời gian. Không thể thay việc chờ dữ liệu này bằng train lại cùng lịch sử nhiều lần.
3. Chứng minh mức điều chỉnh ML lớn hơn 0 có ích ngoài mẫu sau phí và giới hạn rủi ro, ổn định trên tập mã người dùng chọn.
4. Chỉ sau khi đạt mới nối model cổ phiếu/ETF vào tab Tối ưu danh mục; không cần thay model xu hướng thị trường để thực hiện bước đó.

## Cập nhật web ngày 24/10/2026

Theo yêu cầu mới, đã đưa luồng chọn mã và bản điểm giấy lên giao diện trước khi tiếp tục train. Điểm chưa tham gia tỷ trọng: phương án dùng bộ tối ưu lịch sử hiện có, không tạo giao dịch. Chi tiết tại `docs/WEB_TOI_UU_CO_PHIEU_ETF_2026-10-24.md`. Trạng thái chưa đạt để phân bổ bằng ML và model thị trường đều giữ nguyên.

## Tiếp tục ngày 24/10/2026

Đã chạy thêm 12 cấu hình ở hai nhánh V3 và tách cổ phiếu/ETF, cùng kiểm tra ảnh hưởng của quy mô vốn. Cả hai nhánh chưa vượt đối chứng theo tiêu chí đã khóa; chưa thay model hoặc bản điểm web. Xem `docs/TIEN_DO_MODEL_CO_PHIEU_ETF_V3_2026-10-24.md` để đọc kết quả và giới hạn so sánh.
