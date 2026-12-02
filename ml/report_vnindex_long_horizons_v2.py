"""Generate a readable report only after independent v2 audit has passed."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'reports/long_horizon_v2_20261111'


def main():
    audit=json.loads((OUT/'verification.json').read_text());assert audit['status']=='PASS'
    plan=json.loads((OUT/'plan.json').read_text())
    reports={h:json.loads((OUT/f'T{h}'/'summary.json').read_text()) for h in [60,120]}
    lines=['# Cải thiện T60/T120 v2 — 11/11/2026','','T20 gốc được giữ nguyên. Lần phát triển này dùng lại các ý tưởng của pipeline cũ: nhiều họ model, cửa sổ gần đây, cập nhật bộ học theo thời gian, chọn nhánh rồi gộp điểm. Không sao chép trọng số hay quy tắc R1–R3 của T20.','','## Kết quả cùng ngày test, cùng nhãn','','| Kỳ hạn | Mean cũ | Mean v2 | Pooled cũ | Pooled v2 | Baseline pooled v2 |','|---|---:|---:|---:|---:|---:|']
    for h,s in reports.items():
        lines.append(f'| T{h} | {s["previous_mean_macro_f1"]:.2%} | {s["mean_macro_f1"]:.2%} | {s["previous_pooled_macro_f1"]:.2%} | {s["pooled_macro_f1"]:.2%} | {s["baseline_pooled_macro_f1"]:.2%} |')
    lines += ['','Baseline v2 luôn dự đoán lớp phổ biến nhất của phần Train đã trưởng thành tại từng lần refit. Mean là trung bình Macro-F1 năm 2022–2026, pooled tính lại từ các dự đoán ghép. Macro-F1 luôn tính đủ ba lớp, lớp không có mẫu dùng zero_division=0.','','**Đây là kết quả phát triển hồi cứu trên lịch sử đã được xem.** Các thay đổi được thiết kế sau khi xem lỗi v1, kể cả lỗi T120/2024. Chọn trọng số theo thời gian giúp tránh dùng nhãn chưa biết trong từng fold, nhưng không biến các năm này thành tập kiểm chứng tiến cứu mới. Cần đánh giá thêm trên các phiên sau mốc dữ liệu hiện có khi đủ H phiên để xác định nhãn.','','## Từng năm','','| Kỳ hạn | Năm | Số test | F1 cũ | F1 v2 | Phân bố nhãn giảm/ngang/tăng | Nhánh được chọn bằng lịch sử |','|---|---:|---:|---:|---:|---|---|']
    for h,s in reports.items():
        for r in s['annual_results']:
            names=', '.join(r['selection']['selected_members'])
            lines.append(f'| T{h} | {r["year"]} | {r["test_rows"]} | {r["previous_macro_f1"]:.2%} | {r["macro_f1"]:.2%} | {r["class_counts"]} | {names} |')
    lines += ['','## Kiểm tra giả thuyết biến bao phủ','','Phân tích TreeSHAP nhánh D2 T120/2024 v1 cho thấy biến stocks_index_cap_coverage_lag1 đóng góp trung bình khoảng +1,55 vào margin lớp giảm. Đây là dấu hiệu model phụ thuộc dữ liệu bao phủ; không chứng minh một mình biến đó gây toàn bộ lỗi. V2 giữ ứng viên D2 nguyên bản và ứng viên bỏ bảy biến bao phủ/tập con để đối chứng với cùng tham số, lịch refit và điều kiện train.','','| Kỳ hạn | D2 nguyên bản pooled F1 | D2 bỏ nhóm bao phủ pooled F1 |','|---|---:|---:|']
    for h in reports:
        a=json.loads((OUT/f'T{h}'/'feature_ablation.json').read_text())
        lines.append(f'| T{h} | {a["raw_D2_macro_f1"]:.2%} | {a["stable_D2_macro_f1"]:.2%} |')
    lines += ['','Bảy biến được bỏ trong các nhóm stable: '+', '.join(plan['dropped_from_stable_groups'])+'. Đây là ablation của cả nhóm, không tách tác động từng biến.','','## Cách train và chọn cấu hình','','- Giữ nguyên bảng dữ liệu 5.187 phiên, mốc cuối 28/10/2026, nhãn ±std20×sqrt(H) và các ngày test của v1. T60/T120 vẫn là hai bài toán có nhãn riêng.','- 22 ứng viên: LightGBM cân bằng/không cân bằng lớp, LightGBM cửa sổ bốn năm, XGBoost, Random Forest, Logistic Regression, hồi quy z-return và KNN; thêm prior của Train làm đối chứng.','- D0/D1, D2/D5 stable và nhóm H được đưa vào các ứng viên khác nhau. Nhóm H thêm 24 chỉ báo từ giá quá khứ với cửa sổ 60/120/240 phiên; không có dữ liệu tương lai.','- Tạo dự đoán ngoài mẫu từ 2019. Mỗi năm chia khối 120 phiên để refit. Train có Date < boundary và label_end_date < boundary; bỏ 59 phiên khởi động.','- Tại đầu năm test, chỉ dùng dự đoán của ba năm trước với nhãn đã kết thúc trước ngày test đầu tiên để chọn nhánh. Các mô hình bên trong đã tạo dự đoán trước khi có nhãn của chính phiên đó.','- Mục tiêu validation = 0,65 × Mean Macro-F1 các năm + 0,35 × pooled Macro-F1. Sàng lọc từng model, rồi tối đa ba bước thêm nhánh từ tám ứng viên tốt nhất. Trọng số không âm, tổng 1.','- EMA span {1,6,12,30}, trọng số lớp giảm {0,5;1;1,5}, đi ngang {0,75;1;1,5}, tăng 1; chọn trên validation, không chọn theo điểm năm đang test.','- Imputer và scaler chỉ fit Train từng ứng viên; các nhánh mới không thêm missing indicators. Có seed ngẫu nhiên cố định nhưng không dùng nhiều seed trùng dự đoán như nguồn đa dạng giả.','- Cấu hình cuối chọn bằng OOF lịch sử 2024–2026 đã đủ nhãn đến mốc cuối; fit lại các nhánh được chọn. Điểm refit không được dùng làm F1 ngoài mẫu.','','## Bản fit cuối và số vòng học','']
    for h in reports:
        p=json.loads((OUT/f'T{h}'/'final_parameters.json').read_text())
        lines += [f'### T{h}','','| Nhánh | Trọng số | Mẫu train | Nhãn train kết thúc muộn nhất |','|---|---:|---:|---|']
        for m,w in zip(p['selected'],p['weights']):
            lines.append(f'| {m["config"]["name"]} | {w:.4f} | {m["train_rows"]} | {m["last_train_label_end"]} |')
        lines += ['',f'EMA span: {p["configuration"]["ema_span"]}; blend: {p["configuration"]["ema_blend"]}; tilt: {p["configuration"]["tilt"]}.','']
    lines += ['LightGBM/XGBoost dùng 160 vòng boosting; Random Forest 180 cây. Logistic Regression có max_iter=600, Ridge dùng alpha=1000. Các số này không phải epoch của mạng nơ-ron. Tham số chi tiết gồm mặc định thư viện nằm trong T*/final_parameters.json; toàn bộ cấu hình ứng viên ở plan.json và code snapshot.','','## Kiểm chứng và file','','Kiểm tra độc lập đã đối chiếu mọi cửa sổ train/maturity của các ứng viên, ngày và nhãn test giống v1, điểm gộp theo sklearn, EMA theo pandas và loại trừ cột mục tiêu khỏi đầu vào. T20 được kiểm tra checksum không đổi. Xem verification.json.','','- [Script train](../../train_vnindex_long_horizons_v2.py).','- [Script kiểm tra độc lập](../../verify_vnindex_long_horizons_v2.py).','- [Script xuất ONNX và gói riêng](../../export_vnindex_long_horizons_v2.py).','- T*/oos_predictions.csv: nhãn và dự đoán cũ/mới cùng từng ngày.','- T*/selection_<năm>.json: bảng xếp hạng validation, trọng số và từng bước chọn nhánh.','- T*/block_*.npz và .json: dự đoán ứng viên và receipt train từng khối.','- T*/final_spec.joblib, final_parameters.json: bản fit cuối và tham số.','- T*/model.onnx, onnx_verification.json: graph cuối và kiểm tra xuất sau khi chạy exporter.','- plan.json, environment.json, source_snapshot/: kế hoạch, hash, môi trường và nguồn.','- cache_migration_json_only.json: sửa cách ghi NaN tham số thành null; kiểm tra AST xác nhận chỉ sửa ghi JSON, giữ nguyên từng byte của các mảng dự đoán đã tính.','- [Hướng dẫn gói server mới](../../deployment/vnindex_multihorizon_v2_20261111/README.md).','','T20 benchmark lịch sử Mean 60,33% / pooled 64,68% khác recipe ONNX T20 hiện có; lần này không train lại hay xác nhận lại số đó. Không ghép số benchmark cũ thành bằng chứng rằng cả ba graph đạt F1 6x.']
    (OUT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    table=['# T20 giữ nguyên — kết quả T60/T120 cải thiện v2','','| Kỳ hạn | Mean Macro-F1 | Pooled Macro-F1 | Trạng thái |','|---|---:|---:|---|','| T20 benchmark lịch sử | 60,33% | 64,68% | Giữ nguyên T20; chưa xác nhận lại các số này cho đúng graph ONNX |']
    for h,s in reports.items():
        table.append(f'| T{h} v2 | {s["mean_macro_f1"]:.2%} | {s["pooled_macro_f1"]:.2%} | Phát triển hồi cứu, {s["test_rows"]} ngày test |')
    table += ['','T60/T120 dùng cùng ngày và nhãn với v1 để so sánh; T20 khác cấu hình nên không dùng bảng để tách riêng tác động của kỳ hạn.','','[Báo cáo so sánh cũ/mới và tham số](reports/long_horizon_v2_20261111/REPORT.md).','','[Gói server mới, đủ ba ONNX riêng](deployment/vnindex_multihorizon_v2_20261111.zip).','','[Hướng dẫn gói mới](deployment/vnindex_multihorizon_v2_20261111/README.md).']
    (ROOT/'BANG_T20_T60_T120_V2.md').write_text('\n'.join(table)+'\n',encoding='utf-8')
    print('Wrote v2 report and three-horizon table')


if __name__=='__main__':
    main()
