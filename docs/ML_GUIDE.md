# Hướng dẫn phần học máy

## Phạm vi

Mã nguồn có các pipeline VNINDEX, cổ phiếu, nhiều kỳ hạn và nhiều phương án
ensemble. Báo cáo ở mỗi thư mục mô tả bộ dữ liệu, phiên bản và protocol riêng;
không gộp các điểm số khác protocol thành một bảng so sánh trực tiếp.

| Nội dung | Điểm bắt đầu |
| --- | --- |
| Sáu model đơn D0–D6 | `ml/train_vnindex_single_models_full.py` |
| Xây dựng super dataset | `ml/build_vnindex_super_dataset.py` |
| Ensemble | `ml/train_vnindex_super_ensemble.py` |
| Boruta / xếp hạng feature | `ml/experiment_boruta_mrmr_ranking.py` |
| Feature selection D6 | `ml/experiment_feature_selection_d6.py` |
| Tác động tin tức | `ml/build_news_feature_impact_graph.py` |
| Cách train/test kế thừa | [Tài liệu chi tiết](../ml/HUONG_DAN_CHAY_TRAIN_VA_TEST.md) |
| Đưa ONNX vào web | [Hướng dẫn ONNX](../ml/HUONG_DAN_THAY_MODEL_ONNX_VAO_WEB.md) |
| Giải thích nhãn, mô hình và kết quả | [Mô hình dự báo VN-Index](../ml/HUONG_DAN_MO_HINH_VNINDEX.md) |
| Phương pháp và kết quả chọn đặc trưng | [Lựa chọn đặc trưng cho VN-Index](ml/FEATURE_SELECTION.md) |

## Môi trường

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r ml/requirements.txt
python -m pip install torch pyarrow
```

`requirements.txt` là danh sách nền tảng của source gốc. Các script nghiên cứu có
thể cần thêm phụ thuộc theo phần import; dùng `--help` trước và lưu `pip freeze`
cùng từng lần chạy. Không khẳng định đây là một lockfile tái lập hoàn toàn.

## Ví dụ benchmark model đơn

Chạy từ thư mục gốc:

```bash
python ml/train_vnindex_single_models_full.py --help
```

Đọc các tham số về dataset, groups và folds trước khi chạy. Tệp cấu hình nhóm
feature và lịch chia fold phải khớp snapshot dữ liệu. Có thể lấy lại bundle
từ phiên bản ghi trong [NOTICE](../NOTICE.md) hoặc dựng lại bằng pipeline tương
ứng. Giữ nguyên lịch chia fold khi tái lập kết quả.

## Ghi nhận kết quả thí nghiệm

- Ghi thời điểm thu thập, phạm vi ngày, số mẫu và tập feature.
- Phân biệt train, validation, test ngoài mẫu và refit cuối.
- Chọn trọng số ensemble trên validation; không dùng test để chọn cấu hình.
- Lưu cả Macro-F1, Accuracy, kết quả từng fold và baseline so sánh.
- Đánh dấu dữ liệu thiếu, thời gian công bố chưa xác minh và giới hạn backtest.
- Giữ model đã triển khai riêng với model đang nghiên cứu.

Thư mục `reports` và `artifacts` giữ phần kết quả và ONNX đã công bố trong source,
nhưng loại bundle huấn luyện trung gian lớn (`.txt`, `.joblib`, `.npz`, `.pt`).
Do đó một số đường dẫn bundle ghi trong báo cáo cũ thuộc kho nguồn lưu trữ.
