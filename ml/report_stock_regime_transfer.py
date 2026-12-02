"""Read-only verification and Vietnamese report for the regime transfer run."""
import argparse,csv,hashlib,json
from pathlib import Path


def write_report(folder,destination,guard):
    folder=Path(folder);root=Path(__file__).resolve().parent.parent
    data=json.loads((folder/'report.json').read_text());locked=json.loads((folder/'locked_before_evaluation.json').read_text());protocol=json.loads((folder/'protocol.json').read_text());panel=json.loads((folder/'panel_summary.json').read_text())
    checks=json.loads((folder/'checksums.json').read_text())
    for name,digest in checks.items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=digest:raise ValueError('Changed artifact '+name)
    for source,digest in protocol['source_hashes'].items():
        path=Path(source)
        if str(path).startswith('/workspace/'):
            path=root/path.relative_to('/workspace')
        elif not path.is_absolute():path=root/'ml'/path
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('Changed registered source '+source)
    counts={};identity={};boundaries=0
    for phase in ['validation','evaluation']:
        identity[phase]=None
        for file in sorted(folder.glob(phase+'_*_predictions.csv')):
            with file.open() as f:rows=list(csv.DictReader(f))
            ids=[(r['date'],r['ticker'],r['label'],r['label_end']) for r in rows]
            if identity[phase] is None:identity[phase]=ids
            elif ids!=identity[phase]:raise ValueError('Different ablation cohort '+str(file))
            counts[file.name]=len(rows)
        for file in folder.glob(phase+'_*_boundaries.json'):
            for item in json.loads(file.read_text()):
                if item['max_train_label_end']>=item['boundary']:raise ValueError('Training endpoint leakage')
                boundaries+=1
    protected=json.loads(Path(guard).read_text())
    for name,digest in protected.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest:raise ValueError('Protected market-model changed '+name)
    labels={'B1_base_classifier':'B1: classifier40 feature','B2_regime_classifier':'B2: classifier71 feature','D1_leaf_distribution':'D1: phân phối lá rừng raw+normalized','D2_quantiles':'D2: quantile normalized','E1_equal_ensemble':'E1: kết hợp thành phần đạt gate','E2_ema_ensemble':'E2: kết hợp và EMA','B0_global':'Đoán lớp phổ biến toàn tập train','B0_ticker':'Đoán lớp phổ biến riêng từng mã trong train','B0_momentum':'Quy tắc momentum theo sigma'}
    champ=data['locked_champion'];m=data['evaluation'][champ]['overall']
    text=f'''# Kết quả chuyển phương pháp VN-Index sang từng mã — 26/10/2026

Đã thực hiện vòng đầu của kế hoạch: kiểm tra recipe hiện hành, audit dữ liệu, chuyển feature và nhãn, train classifier/forest-density/quantile theo quý, khóa lựa chọn từ validation rồi chấm hồi cứu. Không sửa bundle thị trường, code optimizer hoặc cron; không deploy model mới.

## Kết luận có thể rút ra

Model được khóa trước đánh giá: **{labels[champ]}**. Kết quả ba lớp: accuracy **{m['accuracy']*100:.2f}%**, balanced accuracy **{m['balanced_accuracy']*100:.2f}%**, macro-F1 **{m['macro_f1']:.4f}**, MCC **{m['mcc']:.4f}**. Đọc cùng recall ba lớp và đối chứng phía dưới, không so trực tiếp với accuracy nhị phân của lần trước.

Trạng thái production_eligible=false: dữ liệu điều chỉnh/corporate actions chưa được xác nhận đầy đủ, lịch sử đánh giá đã xem nhiều lần, chưa có dự báo tiến về phía trước đã đáo hạn, chưa kiểm định giao dịch có phí. Chỉ số cao hơn trên một thước đo không tự cho phép thay model web.

## 1. Dữ liệu

- Đủ {panel['tickers']} mã VN30 hiện tại; index VNINDEX/VN30 là bối cảnh, không phải nhãn thêm để tăng số cổ phiếu.
- {panel['rows']:,} mẫu có nhãn chung. Ngày feature từ {panel['first'][:10]} đến {panel['last'][:10]}; dữ liệu nguồn đóng phiên cuối23/10/2026. Chưa đưa ngày chưa có dữ liệu vào train.
- Lớp giảm/đi ngang/tăng: {panel['classes']}. Thời gian niêm yết và độ phủ từng mã trong coverage.csv.
- OHLCV một nguồn DNSE, raw32 công cụ kiểm tra SHA256 với crosscheck archive. Không ghép với khối lượng nguồn khác. Phần lớn mã cũ có từ2012, không tuyên bố OHLCV cổ phiếu từ2006.
- Cách ly OHLC/volume không hợp lệ, nhảy giá ngày hơn20%, ngày trùng. Các ngày bị cách ly lưu quarantined_sessions.csv; không sửa giá, forward-fill hoặc xóa ngày calendar để nén chân trời.
- Mọi bản dùng cùng mẫu đã có đủ feature71 và đường giá tương lai hợp lệ. Vì vậy B1 cũng chịu cùng bộ lọc của B2; không quy chênh lệch cho feature khi mẫu khác nhau. Tập này nhỏ hơn67.830 mẫu của vòng trước do cần lịch sử dài hơn cho MACD/feature mới; không so accuracy hai vòng như cùng dữ liệu.
- Chưa có lãi suất/tài chính trong lần này: chưa đủ lịch sử có thời điểm công bố đã xác minh. Không tạo các cột giả từ dữ liệu hiện tại.

## 2. Nhãn giống phương pháp volatility của VN-Index

```text
r20 = log(Close(t+20) / Close(t))
sigma = std(20 log-return quá khứ, ddof=1, chỉ tới t) × sqrt(20)
giảm nếu r20 < -sigma
tăng nếu r20 > sigma
đi ngang nếu -sigma <= r20 <= sigma
```

Sigma0/không hữu hạn bị loại, không thay bằng sigma tương lai. Equality thuộc đi ngang. Mốc t+20 và label_end trên calendar thị trường đầy đủ, không trên chuỗi sau lọc.

“Đi ngang” là chuyển động nhỏ hơn ngưỡng biến động của chính mã, không phải abstention/“không biết”. Tất cả dự báo đi ngang được chấm; không loại để tăng điểm. Với3 lớp, balanced accuracy của luôn đoán một lớp là1/3 nếu cả3 lớp hiện diện, không phải50%.

## 3. Feature và sự khác biệt với bundle gốc

B1:40 feature cũ (32 giá/bối cảnh/cờ và8 volume). B2/D1/D2:71 feature, thêm31:16 directional/shock,6 nến/volume,5 MACD/Bollinger,4 drawdown/downside/flag. feature_mapping.json ghi tên và mapping.

Không bê nguyên trọng số/ETF feature/trọng số fusion của VN-Index sang mã. Bối cảnh market/relative sẵn có được giữ, không coi thay ETF bằng mã riêng là cùng feature. MACD dùng EMA cửa sổ120; signal dùng EMA trên40 MACD gần nhất: adaptation có version, không khẳng định parity feature Java. Drawdown dài thiếu dùng0 và cờ biết dữ liệu; không phải điền giá0. Các feature cần thiết còn thiếu làm mẫu không hợp lệ cho mọi nhánh.

Vòng này pooled30 mã, không ticker-ID và không30 model riêng. Cửa sổ cố định3 năm để tách tác dụng feature/phân phối; chưa thử5 năm. RF48 cây, sâu6, min leaf80, max_features0,5, khác RF300 cây của recipe gốc nhằm giới hạn vòng đầu; đây là chuyển phương pháp, chưa tái hiện nguyên toàn bộ bundle.

## 4. Validation và khóa lựa chọn

Validation2019–2022, nhãn phải đáo hạn tới31/12/2022. Mỗi quý train chỉ dùng label_end trước ngày đầu quý. Chọn theo macro-F1, sau đó balanced accuracy và MCC. Không chọn lại bằng điểm2023–2026.

| Bản | Accuracy | Balanced | Macro-F1 | MCC | Recall giảm / ngang / tăng |
|---|---:|---:|---:|---:|---|
'''
    def row(name,result):
        v=result['overall'];rec=' / '.join(f'{x*100:.1f}%' for x in v['recall'])
        return f"| {labels[name]} | {v['accuracy']*100:.2f}% | {v['balanced_accuracy']*100:.2f}% | {v['macro_f1']:.4f} | {v['mcc']:.4f} | {rec} |\n"
    for name,result in data['validation'].items():text+=row(name,result)
    text+='\nĐiều kiện mở ensemble: D1/D2 phải hơn classifier tốt hơn trong B1/B2 ít nhất0,005 macro-F1, balanced không thấp hơn, thắng F1 ít nhất3/4 năm, recall giảm/tăng không tụt quá0,02.\n'
    if data['passing_density_components']:
        text+='Thành phần đạt: '+', '.join(labels[n] for n in data['passing_density_components'])+'. E1 bằng trung bình B2 và các density đã đạt; E2 thêm0,5 điểm hiện tại +0,5EMA5. EMA riêng từng mã, reset đứt phiên và đầu giai đoạn; không chọn hệ số theo test.\n'
    else:text+='Không density nào đạt gate: đã dừng mở rộng ensemble/EMA đúng kế hoạch. Không có kết quả E1/E2 thật để báo. Analog và magnitude specialist chưa mở; không coi việc tạo helper EMA là đã train ensemble.\n'
    text+='''
## 5. Đánh giá hồi cứu 2023–2026

Giai đoạn này đã xem trong các thí nghiệm trước, không phải holdout chưa từng nhìn. Bảng theo thứ tự định trước, không lấy dòng cao nhất để đổi lựa chọn đã khóa.

| Bản | Accuracy | Balanced | Macro-F1 | MCC | Recall giảm / ngang / tăng |
|---|---:|---:|---:|---:|---|
'''
    for name,result in data['evaluation'].items():text+=row(name,result)
    for name,result in data['baselines'].items():text+=row(name,result)
    text+='''
Accuracy: đúng trên toàn mẫu. Balanced: trung bình recall3 lớp, phản ánh việc không bỏ quên lớp ít mẫu. Macro-F1: trung bình F1 từng lớp, xét cả nhận ra và báo nhầm. MCC: mức liên hệ giữa nhãn dự báo và thật, mốc0 gần không có liên hệ. Recall: phần ca thật của lớp đó được nhận ra. Không coi điểm balanced sau reweight-prior là xác suất.

D1 học future log-return raw và normalized, lấy tất cả quan sát train đã trưởng thành ở lá, mỗi cây trọng số như nhau. RF bootstrap chỉ đổi cách chia lá, không đếm lặp mẫu bootstrap trong phân phối. Hai phân phối trộn đều rồi chia theo prior3 lớp train và chuẩn hóa thành decision scores. Đây là phần cốt lõi chuyển từ empirical-forest VN-Index.

D2 train5 quantile0,1/0,25/0,5/0,75/0,9 của z_return bằng LightGBM; lưu quantile gốc, tỷ lệ crossing, và sắp tăng khi tạo khoảng/atoms. Trọng số atoms cố định [0,175;0,2;0,25;0,2;0,175], không tối ưu bằng test. Mapping khối theo ngưỡng±1 và prior không biến score thành xác suất đã hiệu chỉnh.

## 6. Lợi suất/quantile: chỉ số phụ

Không lấy “đi ngang” ra khỏi mẫu. B1/B2 chỉ phân loại, không tự suy ra mức sinh lời hoặc xác suất từ điểm. D1 có mean log-return của phân phối, D2 dùng median: chấm dấu trên toàn mẫu có nhãn, bao gồm cả ca đi ngang. Các chỉ số không cùng mục tiêu với3 lớp nên cần đọc riêng.

'''
    for name in ['D1_leaf_distribution','D2_quantiles']:
        extra=data['evaluation'][name]['overall'];p=extra['return_prediction']
        text+=f"- {labels[name]}: đúng dấu {p['sign_accuracy']*100:.2f}%, luôn đoán tăng {p['constant_always_up_accuracy']*100:.2f}%, MAE log-return {p['mean_absolute_log_error']:.4f}, đủ {p['rows']:,} mẫu. Không phải backtest giao dịch.\n"
        if 'quantiles' in extra:
            q=extra['quantiles'];text+=f"- D2 khoảng q10–q90 phủ {q['q10_q90_coverage']*100:.2f}% so mức danh nghĩa80%; crossing {q['crossing_fraction']*100:.2f}%; độ rộng trung vị {q['median_width_in_z']:.3f} đơn vị sigma. Chưa gọi là khoảng tin cậy đã calibrate.\n\n| Quantile | Pinball gốc ↓ | Pinball sau sắp xếp ↓ | Quantile hằng từ train ↓ |\n|---|---:|---:|---:|\n"
            for alpha in q['raw_pinball']:text+=f"| {alpha} | {q['raw_pinball'][alpha]:.4f} | {q['ordered_pinball'][alpha]:.4f} | {q['past_constant_pinball'][alpha]:.4f} |\n"
    text+='\n## 7. Model khóa theo năm\n\n| Năm | Mẫu | Accuracy | Balanced | Macro-F1 | Recall giảm / ngang / tăng |\n|---|---:|---:|---:|---:|---|\n'
    for year,result in data['evaluation'][champ]['by_year'].items():
        text+=f"| {year} | {result['rows']} | {result['accuracy']*100:.2f}% | {result['balanced_accuracy']*100:.2f}% | {result['macro_f1']:.4f} | "+' / '.join(f'{r*100:.1f}%' for r in result['recall'])+' |\n'
    text+='\n## 8. Model khóa theo mã\n\n| Mã | Mẫu | Accuracy | Balanced | Macro-F1 | Recall giảm / ngang / tăng |\n|---|---:|---:|---:|---:|---|\n'
    for ticker,result in data['evaluation'][champ]['by_ticker'].items():
        text+=f"| {ticker} | {result['rows']} | {result['accuracy']*100:.2f}% | {result['balanced_accuracy']*100:.2f}% | {result['macro_f1']:.4f} | "+' / '.join(f'{r*100:.1f}%' for r in result['recall'])+' |\n'
    text+='\nMã mới ít mẫu hoặc thiếu lớp không phải bằng chứng chắc chắn tốt; xem counts và confusion matrix trong report.json. Với lớp không có mẫu, recall quy ước0 để không nâng điểm nhờ bỏ lớp.\n\n## 9. Kiểm tra chất lượng và bất định\n\n'
    for block,ci in data['paired_macro_f1_delta_ci95_vs_B2'].items():text+=f"- Chênh macro-F1 model khóa soB2, bootstrap1.000 lần theo khối{block} phiên, giữ các mã cùng ngày: CI95% [{ci[0]:.4f}; {ci[1]:.4f}].\n"
    ablation_file=folder/'feature_ablation_bootstrap.json'
    if ablation_file.exists():
        ablation=json.loads(ablation_file.read_text())
        text+=f"- Chẩn đoán feature B2 soB1 sau fit, không dùng chọn model: delta macro-F1 {ablation['macro_f1_delta']:.4f}; "+', '.join(f"CI95 khối{k} [{v[0]:.4f}; {v[1]:.4f}]" for k,v in ablation['ci95'].items())+'. Không khẳng định lợi thế chỉ từ validation.\n'
    for name,value in data['quality_gates'].items():text+=f"- `{name}`: {'đạt' if value else 'chưa đạt'}.\n"
    text+='''
Các kiểm tra bootstrap là nghiên cứu nội bộ trên lịch sử đã xem, chưa điều chỉnh cho mọi nghiên cứu trước. Một model trùng B2 sẽ có chênh0, không được coi là chứng minh cải thiện. Dù gate thống kê đạt, điều kiện nguồn và forward/execution vẫn chưa hoàn tất nên chưa production.

## 10. Code, kiểm tra và tái lập

```python
# Nhãn và ngưỡng chỉ dùng volatility quá khứ của chính mã.
label = np.where(log_return < -sigma, 0,
                 np.where(log_return > sigma, 2, 1))

# Purge đáp án chưa được biết vào thời điểm fit.
train = panel.loc[(panel.date < boundary)
                  & (panel.label_end < boundary)
                  & (panel.date >= boundary - pd.DateOffset(years=3))]
assert train.label_end.max() < boundary
```

```python
# Phân phối trong lá, giữ equality thuộc đi ngang.
bear = np.searchsorted(observed, low, side='left') / len(observed)
bull = 1 - np.searchsorted(observed, high, side='right') / len(observed)
class_mass = [bear, 1-bear-bull, bull]
```

- Script: `ml/train_stock_regime_transfer.py`.
- Feature/source loader: `ml/stock_regime_transfer_features.py`.
- Test: `ml/test_stock_regime_transfer.py`; postprocess: `ml/report_stock_regime_transfer.py`.
- 15 unittest (8 chuyển phương pháp +7 volume/lãi suất) pass; fit-smoke4 nhánh trên dữ liệu tổng hợp pass, không trộn dữ liệu tổng hợp vào train thật.
'''
    parity_file=folder/'recipe_parity.json'
    if parity_file.exists():
        parity=json.loads(parity_file.read_text())
        text+='- Đối chiếu thực tế với helper nhãn VN-Index gốc: '+', '.join(f"{r['ticker']} khớp {r['matching_labels']} nhãn, sigma error {r['maximum_sigma_error']}" for r in parity['rows'])+'. Chỉ là parity công thức nhãn/sigma, không phải điểm dự báo.\n'
    text+=f'- {len(checks)} file kết quả SHA256 pass; {boundaries} ranh giới fit có nhãn kết thúc trước dự báo; cùng mẫu mọi nhánh trong từng giai đoạn; {len(protected)} file model/optimizer cũ giữ hash.\n'
    text+='''- Protocol ghi trước fit; raw/source hashes kiểm tra lại sau fit. Output mới, không ghi đè lần trước.
- Không build/deploy, không sửa lịch15:30, không copy hoặc export đè ONNX thị trường. Không tạo artifact production khi nguồn/forward chưa đạt.

```bash
docker run --rm --cpus=1.5 --memory=1800m \\
  --user "$(id -u):$(id -g)" \\
  -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 \\
  -v "$PWD:/workspace" -w /workspace/ml equifolio-equity-research -u \\
  train_stock_regime_transfer.py \\
  --snapshot data/research/vn30_2006_20261023 \\
  --output reports/stock_regime_transfer_20261026
```

## 11. Phần chưa thực hiện

Chưa train30 model riêng, chưa thêm lãi suất/tài chính thiếu nguồn, chưa mở rộng5 năm/hyperparameter search, chưa sao chép toàn bộ analog/magnitude ensemble. Ensemble chỉ chạy nếu validation gate cho phép; trạng thái thực tế ở mục4. Chưa có kiểm chứng dự báo mới chờ đủ20 phiên và chưa backtest giao dịch có phí/khả năng khớp.

Các giới hạn không được giải quyết bằng đổi tên chỉ số hoặc tăng số model. Bước sau phải dựa trên ablation, coverage và lỗi từng mã/năm vừa lưu, không chọn lại tham số để làm đẹp2023–2026.
'''
    destination=Path(destination);destination.write_text(text)
    print('Report verified and written:',destination)
    print('Champion',champ,'metrics',m,'gates',data['quality_gates'],'passing components',data['passing_density_components'])

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--folder',required=True);parser.add_argument('--destination',required=True);parser.add_argument('--guard',required=True);args=parser.parse_args();write_report(args.folder,args.destination,args.guard)
