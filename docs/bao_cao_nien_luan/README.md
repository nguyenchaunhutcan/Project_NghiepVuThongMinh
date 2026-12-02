# Báo cáo niên luận – dự báo xu hướng VNINDEX

Phạm vi đã xác nhận: ensemble `shock_shrink` gồm **100 mô hình thành phần**, dự báo **VNINDEX sau 20 phiên**. Không phải báo cáo toàn bộ nền tảng quản lý tài sản; không dùng kết quả chiến dịch D0/D1/D2 ngày 06/11 thay thế ensemble này.

- [Bản Word để sửa](BAO_CAO_NIEN_LUAN_VI.docx)
- [Bản PDF để đọc](BAO_CAO_NIEN_LUAN_VI.pdf)
- [Nội dung Markdown](BAO_CAO_NIEN_LUAN_VI.md)
- [Nguồn LaTeX](BAO_CAO_NIEN_LUAN_VI.tex)

Bố cục theo mẫu khoa: lời cảm ơn, tóm lược, mục lục/danh mục, giới thiệu, ba chương, kết luận, tài liệu tham khảo và phụ lục kế hoạch phát triển/đảm bảo chất lượng, cài đặt, sử dụng, truy vết và đặc trưng.

Word: A4; Times New Roman 13; giãn dòng 1,2; lề trên/dưới 3 cm, trái 3,5 cm, phải 2 cm. Hai trang bìa. Mở bằng Word và cập nhật mục lục bằng **Ctrl+A → F9** (hoặc bấm phải mục lục → Update Field). Số trang Word có thể khác PDF do bộ máy dàn trang/font. PDF dùng **Tinos**, font tương thích Times, vì môi trường dựng không có Times New Roman gốc.

Kết quả chính đã tính lại từ file dự đoán:

| Chỉ số | Kết quả |
| --- | ---: |
| Mean-fold Macro-F1 | 51,3745% |
| Macro-F1 gộp | 52,9824% |
| Accuracy | 63,7179% |
| Số phiên đánh giá | 1.560 |
| Outer folds / refits | 4 / 28 |
| Model thành phần | 2 classifier + 90 quantile + 8 forest |

`minh_chung/metrics_recomputed.json` lưu số đếm, chỉ số từng fold và số model. `python_tests.txt` ghi 6 ca đạt sau khi sửa danh sách module gọi test; lần gọi ban đầu chứa nhầm một tên module không tồn tại. `java_tests.json` trích các suite dự báo trong lượt Maven: 12 ca đạt, 1 ca DB skip. Các audit/replay lịch sử và ONNX parity được dẫn rõ từ artifact có sẵn; không train lại full ensemble trong công việc soạn báo cáo.

Cần bổ sung thông tin bìa, phân công thực tế, nguồn nghiên cứu liên quan trong khoa, ảnh giao diện dự báo hiện hành và cấu hình Google VM/Cloudflare. Mô tả VM/CDN dựa trên thông tin người vận hành; chưa kiểm tra trực tiếp dashboard Cloudflare hoặc VM. Phần tóm lược tiếng Anh để sau theo yêu cầu trước mắt chỉ soạn tiếng Việt; mẫu khoa yêu cầu bổ sung trước khi nộp.

Bản thảo không chứa giá trị credential, IP origin hoặc nội dung khóa dịch vụ. Các hình pipeline/kiến trúc được vẽ để giải thích phương pháp, không phải ảnh cấu hình production. Không sửa mã ứng dụng, model hay dữ liệu người dùng; không commit, deploy hoặc thay cấu hình hạ tầng.

Dựng lại PDF từ thư mục này:

```bash
xelatex -interaction=nonstopmode -halt-on-error BAO_CAO_NIEN_LUAN_VI.tex
xelatex -interaction=nonstopmode -halt-on-error BAO_CAO_NIEN_LUAN_VI.tex
```
