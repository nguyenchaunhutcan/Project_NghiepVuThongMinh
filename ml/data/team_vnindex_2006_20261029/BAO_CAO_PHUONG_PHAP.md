# Báo cáo phương pháp thu thập và chuẩn hóa dữ liệu VNINDEX

Ngày lập: **29/10/2026** (UTC+7). Phiên cuối được xuất: **28/10/2026**. Mục đích: chia sẻ bộ dữ liệu nghiên cứu để team xây dựng và đánh giá model; không thay model hoặc dữ liệu nghiệp vụ production trong tác vụ này.

## 1. Kết quả cuối cùng và phạm vi

Đầu ra chính là thư mục [prices/](prices/), **mỗi mã/chỉ số đúng một CSV**. Không tách CSV theo nhà cung cấp, không gom toàn bộ mã thành một Excel. Phản hồi gốc nén trong `archive/` là bằng chứng kiểm tra, không phải các bản CSV train thay thế.

| Hạng mục | Kết quả thực tế |
|---|---|
| Tổng số CSV giá | 122: 119 cổ phiếu và 3 chỉ số |
| Tổng số dòng giá | 415.167 |
| VNINDEX | 5.187 dòng; 03/01/2006–28/10/2026 |
| VN30 | 3.675 dòng; 06/02/2012–28/10/2026 |
| VN100 | 3.179 dòng; 27/01/2014–28/10/2026 |
| Phạm vi bổ sung vốn hóa | 76 mã đã xác định từng thuộc VN30; danh sách chưa chứng nhận hoàn chỉnh |
| Mã ghép được vốn hóa hợp lệ | 75; PVF chưa có vốn hóa trùng lịch giá hợp lệ |
| Quan sát vốn hóa cổ phiếu đã ghép | 158.708 |
| Vốn hóa VNINDEX nguồn trả về | 1.823 quan sát, bắt đầu 19/07/2019 |
| Vốn hóa VNINDEX hợp lệ sau lọc ngày | 1.818 quan sát; 19/07/2019–28/10/2026 |
| Quan sát tỷ trọng vốn hóa dương so với VNINDEX | 122.785 |
| Dòng loại khỏi tỷ trọng do sàn HNX/UPCoM | 8.219, tỷ trọng được ghi 0 khi có mẫu số |

Ban đầu tải 100 cổ phiếu thuộc snapshot VN100 ngày 26/10/2026. Khi mở rộng sang các mã VN30 lịch sử, bổ sung 19 mã giá còn thiếu, giữ nguyên các mã cũ đã tải theo yêu cầu giữ dữ liệu dư. Vì vậy bộ cuối có 119 cổ phiếu; **vốn hóa và tỷ trọng mới chỉ bổ sung cho nhóm 76 mã VN30 đã xác định**, không phải mọi cổ phiếu niêm yết.

Khoảng yêu cầu là từ 2006, nhưng không phải mã nào cũng có từ 2006. `DataStart/DataEnd` trong từng CSV và [coverage.csv](coverage.csv) ghi khoảng quan sát thực tế. Ngày đầu quan sát không mặc định là ngày IPO. Một số mã có lịch sử trước khi chuyển sàn hoặc nguồn chỉ trả một phần lịch sử.

## 2. Nguồn dữ liệu và vai trò

| Nguồn | Dữ liệu lấy | Cách sử dụng |
|---|---|---|
| nmquan.vn | OHLCV ngày của cổ phiếu, VNINDEX, VN30 | Chuỗi giá chính cho các mã nguồn có dữ liệu |
| DNSE/Entrade | OHLCV ngày qua chart API | Đối chiếu chuỗi giá, không tự ghép vào chuỗi chính khi phương pháp điều chỉnh chưa rõ |
| TradingView HOSE:VN100 | OHLCV ngày VN100 | Một chuỗi liền mạch từ 2014 thay cho các file VN100 theo nguồn bị cắt ngắn |
| VNDIRECT dchart | Lịch sử VN100 từ 2017 | Đối chiếu Close với TradingView |
| VNDIRECT stock_prices | OHLCV và `floor` theo ngày | Bổ sung giá mã cũ FLC/HVG/PVF/ROS; xác định sàn giao dịch lịch sử cho nhóm 76 mã |
| VNDIRECT ratios | `MARKETCAP` từng cổ phiếu và `VNINDEX` | Tử số vốn hóa cổ phiếu và mẫu số tổng vốn hóa chỉ số theo nhà cung cấp |
| Danh mục trong repo, bài công bố và danh sách tái dựng thứ cấp | Thành phần VN30/VN100 | Xác định phạm vi mã và cờ thành viên ở khoảng có bằng chứng; chưa chứng nhận point-in-time đầy đủ |
| SSI | Lịch sử VN100 đã thử truy vấn | Không bổ sung được phần 2014–2017; dùng làm bằng chứng phạm vi nguồn đã thử |

Các endpoint được gọi trong quá trình làm:

```text
nmquan OHLCV:
https://nmquan.vn/data/api/nen/{TICKER}.json

DNSE:
https://services.entrade.com.vn/chart-api/v2/ohlcs/index
https://services.entrade.com.vn/chart-api/v2/ohlcs/stock
  ?symbol={TICKER}&resolution=1D&from={UNIX_SECONDS}&to={UNIX_SECONDS}

VNDIRECT VN100:
https://dchart-api.vndirect.com.vn/dchart/history
  ?resolution=D&symbol=VN100&from=1136077200&to=1793318400

VNDIRECT vốn hóa:
https://api-finfo.vndirect.com.vn/v4/ratios
  ?q=code:{TICKER}~ratioCode:MARKETCAP&size=10000

VNDIRECT vốn hóa VNINDEX:
https://api-finfo.vndirect.com.vn/v4/ratios
  ?q=code:VNINDEX~ratioCode:MARKETCAP&size=10000

VNDIRECT giá và sàn lịch sử:
https://api-finfo.vndirect.com.vn/v4/stock_prices
  ?q=code:{TICKER}&size=10000

SSI VN100:
https://iboard-api.ssi.com.vn/statistics/charts/history
  ?resolution=D&symbol=VN100&from={UNIX_SECONDS}&to={UNIX_SECONDS}

TradingView:
wss://data.tradingview.com/socket.io/websocket
```

Không cần tài khoản broker/API key để gọi các endpoint đã dùng ở lần tải này. Điều đó không bảo đảm endpoint luôn duy trì truy cập hoặc cho phép phân phối lại dữ liệu. Đã giữ nguồn và phản hồi để truy vết; quyền phân phối lại chưa được xác minh.

## 3. Thu thập và chuẩn hóa OHLCV

### 3.1. Nguyên tắc thời gian và đơn vị

- Chỉ giữ ngày từ 01/01/2006 đến 28/10/2026. Bỏ phiên 29/10 vì đang trong ngày giao dịch khi thu thập.
- nmquan trả ngày dạng ngày; timestamp DNSE được đổi sang ngày theo `Asia/Ho_Chi_Minh`.
- TradingView được chuyển timestamp thành ngày và đối chiếu với lịch VNINDEX đang có. Chuỗi VN100 không thiếu ngày so với lịch quan sát VNINDEX từ 27/01/2014 đến 28/10/2026.
- Giá chỉ số là điểm. Giá cổ phiếu xuất là VND theo phương pháp của nguồn, không tự tuyên bố đồng nhất total-return hay adjustment.
- Giá cổ phiếu DNSE và OHLC gốc từ VNDIRECT stock_prices được nhân 1000 khi đầu vào theo nghìn VND; volume không nhân theo giá. Với bốn mã cũ từ stock_prices, dùng `open/high/low/close`, không dùng các cột `ad*`; `Volume=nmVolume`, không gộp giao dịch thỏa thuận.

### 3.2. Kiểm tra chất lượng

Các bản ghi được kiểm tra: đúng mã và danh tính index/stock khi API cung cấp; ngày parse được và thuộc khoảng yêu cầu; số hữu hạn; giá dương; volume không âm; `High >= max(Open, Low, Close)` và `Low <= min(Open, High, Close)`; không có hai dòng cùng mã/ngày trong đầu ra.

Trùng lặp hoàn toàn có thể loại bản lặp. Nếu cùng ngày có nội dung xung đột, collector ban đầu cách ly toàn bộ ngày đó thay vì tùy tiện chọn một bản. Các ngày nhảy giá lớn được ghi vào audit để kiểm tra; nhảy giá lớn không tự động đồng nghĩa lỗi vì có thể liên quan corporate action.

Đã áp dụng bộ lọc thứ Hai–thứ Sáu. Đây là quy tắc kiểm tra của bộ nghiên cứu, chưa thay thế một lịch phiên giao dịch chính thức đầy đủ và các ngoại lệ lịch sử. Các bản ghi loại/cách ly nằm trong audit tương ứng; không âm thầm điền ngược lại.

### 3.3. Chọn nguồn và ghép nhiều nguồn

Không lấy trung bình hai giá, không tạo hai file train cho một mã. Với các mã có nmquan, giữ chuỗi nguồn chính và dùng DNSE để đối chiếu lợi suất. Collector ghi ngày sai khác lợi suất vượt **0,005**, tức 0,5 điểm phần trăm; đó là dấu hiệu cần kiểm tra, không phải bằng chứng một nguồn chắc chắn sai.

Với FLC, HVG, PVF, ROS, nmquan trả 404 và DNSE không trả chuỗi dùng được trong lần thử, nên dùng một chuỗi VNDIRECT stock_prices riêng cho mỗi mã. Không nối OHLC từ hai phương pháp điều chỉnh giá khác nhau trong một mã.

Các chuỗi này còn hạn chế phủ dữ liệu: ví dụ PVF chỉ tải được 02/01/2013–24/09/2013. Không suy ra PVF không tồn tại trước thời điểm nguồn trả dữ liệu.

## 4. Cách lấy đầy đủ hơn chuỗi VN100

Các nguồn thử có phạm vi khác nhau:

| Nguồn | Phiên đầu thực tế được trả về ở lần thử |
|---|---|
| VNDIRECT dchart | 24/08/2017 |
| Vietcap gap-chart | 20/06/2022 |
| DNSE | 27/08/2025 với truy vấn toàn khoảng đã lưu |
| SSI | 11/12/2018 |
| TradingView HOSE:VN100 | 27/01/2014 |

Truy vấn riêng DNSE/SSI cho năm 2014 và 2015–2017 không trả quan sát. Không dùng ngày chỉ số ra đời để tự tạo OHLCV còn thiếu.

TradingView dùng chart session, resolve symbol `HOSE:VN100`, `session=regular`, `adjustment=splits`, resolution `D`, yêu cầu 5000 bars. Các message gồm `set_auth_token` với token khách `unauthorized_user_token`, `chart_create_session`, `resolve_symbol`, `create_series`. Parse các frame `~m~<length>~m~`, đọc `timescale_update`, yêu cầu có `series_completed` trước khi chấp nhận bản tải.

Đối chiếu 2.290 ngày Close trùng với VNDIRECT: một ngày lệch hơn 0,05 điểm là **29/07/2025**, TradingView **1578,81**, VNDIRECT **1578,59**. Giữ TradingView làm nguồn liền mạch và ghi chênh lệch, không sửa bằng trung bình.

Ngày cơ sở HOSE được công bố là 24/01/2014, nhưng chuỗi tải được bắt đầu 27/01/2014. Không thêm một dòng OHLCV giả vào ngày cơ sở. Tham khảo [factsheet HOSE](https://staticfile.hsx.vn/Uploads/UploadDocuments/2487402/Form_Factsheet_MCIndices_VN_T08.2026.pdf).

## 5. Phạm vi cổ phiếu VN30 và lịch vào/ra

Quy tắc yêu cầu: lấy các mã đã xác định từng thuộc VN30; ra rổ vẫn giữ dữ liệu; mã vào mới bổ sung khi thu thập. Không xóa lịch sử chỉ vì mã không còn trong rổ hiện tại.

Danh sách 76 mã và các nguồn bằng chứng nằm tại [universe.json](archive/vn30_capital/universe.json). Bao gồm danh sách khởi đầu, những mã thêm vào các kỳ cũ, chuỗi snapshot tái dựng 2019–2026 và snapshot hiện tại có hiệu lực 03/08/2026. Chuỗi thứ cấp được lưu nguyên trạng từ [repository cung cấp lịch sử tái dựng](https://github.com/alexhoang1110/vn30-portfolio-optimization); các nguồn công bố đối chiếu được ghi trong universe.json.

**Không tuyên bố danh sách này đã được chứng nhận bao trùm mọi thay đổi hoặc mọi kỳ review.** Cờ `VN30MemberOnDate` trước ngày ra mắt chỉ số là False; từ 06/02/2012 đến trước 11/02/2019 để trống vì chưa có lịch rổ được xác minh đầy đủ. Từ 11/02/2019 dùng snapshot gần nhất có hiệu lực từ nguồn tái dựng và snapshot mới nhất; `VN30MembershipEvidence` ghi mức bằng chứng.

Trống không đồng nghĩa không thuộc VN30. Ngày hiệu lực cũng không thay thế ngày công bố nếu làm chiến lược giao dịch quanh sự kiện. Việc chọn “mọi mã từng thuộc rổ” cho toàn bộ quá khứ vẫn có thể đưa hiểu biết tương lai vào lựa chọn universe; dataset này chưa bảo đảm backtest point-in-time không thiên lệch.

## 6. Vốn hóa cổ phiếu được lấy như thế nào?

Định nghĩa kinh tế thường dùng là giá nhân số cổ phiếu tương ứng tại thời điểm đó. Tuy nhiên lần thực hiện này **không tự tái dựng số cổ phiếu lịch sử**. Tải trực tiếp chỉ tiêu:

```json
{
  "code": "VIC",
  "group": "STOCK",
  "reportDate": "2026-10-28",
  "ratioCode": "MARKETCAP",
  "value": 1857153476784000.0
}
```

Đơn vị xuất `MarketCapVND` là VND theo nhà cung cấp. Kiểm tra đúng code, ratioCode, số hữu hạn và dương, không xung đột theo ngày; kiểm tra số dòng API trả bằng `totalElements` để phát hiện response bị cắt trang. Tham số size=10000 đủ cho các response đã nhận, không mặc định luôn đủ cho mọi lần tải sau.

Ghép vốn hóa vào giá bằng **đúng mã và đúng ngày**. Không forward-fill qua ngày thiếu, không lấy vốn hóa hiện tại nhân/điền ngược từ năm 2006. Các bản ghi vốn hóa không trùng ngày giá hợp lệ vẫn giữ trong phản hồi gốc nhưng không được đưa vào feature của ngày khác.

Ví dụ PVF: nguồn ratios trả 28 bản ghi từ 2017–2024 nhưng lịch giá tải được kết thúc 2013. Không gán các con số đó cho PVF năm 2013; toàn bộ vốn hóa PVF trong CSV hiện để trống. Tương tự, dữ liệu ratios của VPL trước đợt lịch giá niêm yết hiện có không được tự ghép vào lịch giá mới. Cần xác minh danh tính chứng khoán qua sáp nhập/niêm yết lại nếu mở rộng lịch sử.

Đây là số liệu nhà cung cấp hiện trả về; chưa kiểm chứng độc lập cách dùng số cổ phiếu niêm yết/lưu hành, lịch sửa số liệu, free-float và ngày công bố. Vì vậy không chứng nhận đây là dữ liệu vốn hóa point-in-time hoặc trọng số chỉ số chính thức.

## 7. Mẫu số vốn hóa VNINDEX

VNDIRECT ratios trả `code=VNINDEX`, `group=MARKET`, `ratioCode=MARKETCAP`. Dùng **giá trị vốn hóa tổng**, không lấy điểm VNINDEX làm mẫu số. Cũng không thay mẫu số bằng tổng vốn hóa 76 mã đang theo dõi.

Nguồn trả 1.823 bản ghi từ 19/07/2019 đến 28/10/2026; sau quy tắc lọc ngày còn 1.818. Năm bản ghi cuối tuần bị loại là 31/12/2022, 30/09/2023, 31/12/2023, 31/03/2024, 30/06/2024. Những bản ghi này được giữ nguyên trong nguồn nén để truy vết.

Đã thử truy vấn riêng trước 19/07/2019 và các alias `HOSE`, `HSX`, không nhận được bản ghi bổ sung. **Chưa có mẫu số trước 19/07/2019**, nên không có tỷ trọng dương được tính cho giai đoạn đó. Không nội suy ngược từ giá trị hiện tại hoặc từ điểm chỉ số.

`prices/VNINDEX.csv` chứa mẫu số trong `MarketCapVND`; các file cổ phiếu thuộc phạm vi chứa `VNINDEXMarketCapVND` để tính được ngay trong một file.

VNINDEX được mô tả là chỉ số có trọng số vốn hóa của các cổ phiếu niêm yết HOSE; tham khảo [metadata thị trường trên IMF DSBB](https://dsbb.imf.org/e-gdds/dqaf-base/country/VNM/category/SPI00). Tuy nhiên chỉ tiêu MARKETCAP của vendor chưa được chứng nhận tương đương chính xác vốn hóa dùng trong phép tính chỉ số HOSE từng ngày. Vì vậy kết quả dưới đây được gọi là **ước lượng tỷ trọng vốn hóa theo vendor**, không gọi là trọng số chính thức.

## 8. Công thức tỷ trọng và điều kiện thuộc sàn

```text
VNINDEXCapSharePct(i,t)
    = MarketCapVND(i,t) / VNINDEXMarketCapVND(t) × 100
```

Tử và mẫu cùng nguồn VNDIRECT, cùng ngày và cùng đơn vị VND. Chỉ tính tỷ trọng dương khi `stock_prices.floor` đúng ngày là HOSE/HSX. Đây là bằng chứng đại diện cho điều kiện sàn; chưa phải lịch thành phần chỉ số chính thức đã được chứng nhận.

| Trường hợp | Kết quả | Status |
|---|---|---|
| Có mẫu số, có vốn hóa cổ phiếu, floor=HOSE/HSX | Tính công thức | ESTIMATE_PROVIDER_MARKETCAP_NOT_OFFICIAL_WEIGHT |
| Có mẫu số, floor=HNX/UPCOM | 0 | EXCLUDED_NON_HOSE |
| Thiếu mẫu số | Trống | MISSING_INDEX_CAPITAL |
| Không xác định được floor đúng ngày | Trống | UNKNOWN_HISTORICAL_EXCHANGE |
| floor=HOSE nhưng thiếu vốn hóa cổ phiếu | Trống | MISSING_STOCK_CAPITAL |
| Tử/mẫu không hợp lệ | Trống | INVALID_CAPITAL_RATIO |

Ví dụ thực tế từ dữ liệu ngày **28/10/2026**:

| Đại lượng VIC | Giá trị |
|---|---:|
| Vốn hóa VIC | 1.857.153.476.784.000 VND |
| Vốn hóa VNINDEX | 8.575.669.951.265.800 VND |
| Sàn theo lịch sử nguồn | HOSE |
| Tỷ trọng ước lượng VIC | 21,6560745381% |
| Tỷ trọng VIC ở phiên quan sát trước | 21,6433509278% |

Ví dụ này khác tỷ trọng VIC trong riêng nhóm VN30 hoặc nhóm 76 mã. Một mã chiếm 21,656% vốn hóa cũng không có nghĩa nó gây ra 21,656% biến động thị trường mỗi ngày: đóng góp biến động còn phụ thuộc lợi suất của mã và các điều chỉnh cơ cấu/số chia.

ACB, DGC, BSR, GVR, LPB, VIB và một số mã khác có dữ liệu thể hiện chuyển sàn. Vì thế việc lấy lịch sử sàn là cần thiết: không dùng sàn hiện tại cho toàn bộ quá khứ. Mã ra VN30 nhưng vẫn ở HOSE có thể tiếp tục được tính tỷ trọng; mã giao dịch ngoài HOSE không được gán tỷ trọng dương chỉ vì từng là VN30.

## 9. Các cột phục vụ train

| Cột | Ý nghĩa và thang đo |
|---|---|
| Date, Open, High, Low, Close, Volume | Giá/khối lượng theo phiên và phương pháp nguồn |
| Source, PriceUnit | Nguồn và đơn vị chuỗi giá được chọn |
| DataStart, DataEnd | Khoảng giá thực tế trong file |
| MarketCapVND | Vốn hóa cổ phiếu; riêng file VNINDEX là vốn hóa tổng |
| HistoricalMarketCapAvailable | Dòng đó có quan sát vốn hóa hợp lệ hay không |
| MarketCapDataStart, MarketCapDataEnd | Khoảng vốn hóa đã ghép được |
| MarketCapLag1VND | Vốn hóa ở phiên quan sát VNINDEX liền trước |
| TrackedUnionCapShare | Tỷ trọng trong các mã thuộc nhóm theo dõi có vốn hóa quan sát được; **0–1** |
| TrackedUnionCapRank, TrackedUnionObservedCount | Hạng và số mã quan sát có vốn hóa của ngày đó |
| TrackedUnionCapShareLag1 | Tỷ trọng nhóm theo dõi ở phiên quan sát trước |
| VN30MemberOnDate, VN30MembershipEvidence | Cờ thành viên và mức bằng chứng; có thể trống/không chắc chắn |
| VN30RawCapShare | Tỷ trọng vốn hóa thô trong rổ VN30 tái dựng nếu đủ 30 vốn hóa; **0–1**, không phải trọng số free-float/capping |
| ListingExchange, ListingExchangeSource | Sàn đúng ngày và nguồn xác định |
| VNINDEXMarketCapVND, VNINDEXMarketCapSource | Mẫu số và nguồn mẫu số |
| VNINDEXCapSharePct | Tỷ trọng vốn hóa so với VNINDEX; **0–100**, chưa phải official index weight |
| VNINDEXCapShareLag1Pct | Tỷ trọng so với VNINDEX ở phiên quan sát trước |
| VNINDEXCapShareStatus | Phân biệt ước lượng hợp lệ, loại do sàn hoặc dữ liệu thiếu |

Các cột lag dùng lịch ngày quan sát trong VNINDEX.csv, không phải lịch phiên HOSE được chứng nhận độc lập. Nếu bản thân lịch giá thiếu phiên thì phải kiểm tra thêm trước khi coi đó là phiên giao dịch liền trước tuyệt đối.

Không điền mọi ô trống bằng 0: “không biết” khác “biết không thuộc sàn HOSE”. Không dùng vốn hóa/giá cuối ngày t để dự báo trước ngày t mở cửa. Với dự báo sau khi đóng cửa t cho t+1, dữ liệu cuối ngày t mới có thể được dùng nếu đã thực sự công bố.

## 10. Code thực hiện và cách tái dựng

| File code | Vai trò |
|---|---|
| [sync_vn100_data.py](../../sync_vn100_data.py) | Collector giá nmquan + DNSE, kiểm tra OHLCV, archive/audit, tải có thể tiếp tục |
| [collect_team_vn100_tradingview.py](../../collect_team_vn100_tradingview.py) | Thu thập raw VN100 TradingView đủ series; không tạo một CSV thứ hai theo nguồn |
| [rebuild_team_price_csvs.py](../../rebuild_team_price_csvs.py) | Tái dựng 122 CSV giá cơ sở từ archive vào thư mục mới |
| [collect_team_capital_sources.py](../../collect_team_capital_sources.py) | Tải/cache vốn hóa cổ phiếu, vốn hóa VNINDEX và lịch giá/sàn VNDIRECT; retry và kiểm tra phân trang |
| [enrich_team_vn30_capital.py](../../enrich_team_vn30_capital.py) | Ghép vốn hóa nhóm VN30 lịch sử, rank/share nhóm, cờ thành viên và lag |
| [enrich_team_vnindex_weights.py](../../enrich_team_vnindex_weights.py) | Ghép mẫu số VNINDEX, kiểm tra floor và xuất tỷ trọng/lag/status |
| [verify_team_market_dataset.py](../../verify_team_market_dataset.py) | Kiểm tra số dòng, unique, OHLCV, nguồn vốn hóa, sàn, tỷ trọng, lag và checksum |

Các script mới chủ yếu dùng standard library. Collector HTTP vốn hóa cần `requests`, collector TradingView cần `websocket-client`. Script sync giá VN100 hiện hữu dùng standard library. Không cần cài thư viện train model để đọc CSV.

### Tái dựng từ dữ liệu đã đóng băng, không gọi lại nguồn

Chạy từ thư mục gốc repository:

```bash
python3 ml/rebuild_team_price_csvs.py --output /tmp/team_prices_rebuilt_20261029
```

Thư mục output phải chưa tồn tại. Script chỉ tạo CSV cơ sở ở thư mục mới; chưa ghi đè CSV đã enrichment. Đã thử tái dựng vào thư mục tạm riêng và đối chiếu: **122 file, toàn bộ 415.167 dòng OHLCV trùng giá trị với bản xuất**.

Hai script enrichment hiện trỏ vào bundle cố định trong repo. Để tái dựng toàn bộ trên một bản sao riêng của repository, đặt CSV cơ sở vào `prices/` của bản sao, rồi chạy theo thứ tự:

```bash
python3 ml/enrich_team_vn30_capital.py
python3 ml/enrich_team_vnindex_weights.py
python3 ml/verify_team_market_dataset.py
```

Không chạy lại bước vốn hóa VN30 để kết thúc pipeline vì bước đó cập nhật coverage; bước vốn hóa VNINDEX cần chạy sau để cập nhật coverage đầy đủ.

### Tải lại từ mạng

```bash
# Dùng raw đã có nếu tồn tại; thêm --refresh mới tải đè evidence.
python3 ml/collect_team_capital_sources.py --kind all

# Muốn raw VN100 mới: chọn một thư mục output mới.
python3 ml/collect_team_vn100_tradingview.py --output /tmp/vn100_raw_moi
```

Đây là tải snapshot mới, không bảo đảm tái tạo checksum snapshot cũ: nhà cung cấp có thể sửa lịch sử, đổi API hoặc quyền truy cập. Khi thay raw, chạy lại kiểm tra/chọn khoảng ngày và ghi nhận phiên bản mới trước khi dùng chung. Collector TradingView lưu raw mới; không tự thay CSV nghiên cứu hiện tại.

Collector giá ban đầu chạy với `--start 2006-01-01 --end 2026-10-29` vào `archive/`; bước xuất cắt tới 28/10. Collector mã cũ dùng cùng quy tắc chuẩn hóa và raw lưu ở `archive/vn30_capital/`. Không dùng tùy chọn import market container trong tác vụ nghiên cứu này.

## 11. Kiểm tra đã thực hiện

Kết quả máy đọc được: [verification.json](archive/vnindex_capital/verification.json).

- Đúng 122 file CSV, 415.167 dòng; ngày duy nhất và tăng dần trong mỗi mã.
- OHLCV hữu hạn, giá dương, volume không âm và đúng giới hạn High/Low.
- Vốn hóa đã ghép bằng đúng giá trị raw VNDIRECT và đúng ngày.
- ListingExchange bằng đúng floor trong phản hồi nguồn lịch sử.
- Mẫu số bằng đúng vốn hóa VNINDEX nguồn cùng ngày; công thức phần trăm được kiểm lại bằng số thực với tolerance.
- Chỉ tỷ trọng dương khi có đủ tử/mẫu và floor HOSE/HSX; HNX/UPCoM được loại bằng status rõ ràng.
- Không có tỷ trọng được tự tạo trước ngày nguồn mẫu số bắt đầu.
- Các lag khớp đúng ngày quan sát trước trong bộ VNINDEX, không tự lấp ngày thiếu.
- Tổng tỷ trọng của tập cổ phiếu HOSE đang theo dõi không vượt 100%; mức lớn nhất quan sát được **87,61343845%**. Tập con không phải toàn HOSE nên không yêu cầu cộng thành 100%.
- Kiểm tra SHA256 cho các file đã đóng băng. Tổng bằng 100% hay pass checksum không tự chứng minh nguồn đúng về mặt kinh tế hoặc lịch sử chưa từng bị sửa.

Trong bước vốn hóa nhóm, đã kiểm tra tỷ trọng nhóm quan sát và tỷ trọng vốn hóa thô của 30 thành viên đủ dữ liệu cộng xấp xỉ 1. Đây là kiểm tra số học, không chứng minh khớp trọng số official.

## 12. Các giới hạn còn lại trước khi train chính thức

1. **2006 không phải mốc có đủ mọi feature.** VNINDEX có từ 2006, vốn hóa cổ phiếu phần lớn từ 2017, mẫu số VNINDEX từ 2019. Không quảng bá dataset là có trọng số VNINDEX đầy đủ từ 2006.
2. **Thành phần lịch sử chưa đầy đủ/chưa chứng nhận.** Rổ 76 mã là danh sách đã phát hiện; trước 2019 thiếu cờ theo giai đoạn, các snapshot sau đó dựa một phần vào tái dựng thứ cấp.
3. **Chưa có ngày công bố và lịch sửa số liệu cho mọi quan sát.** ReportDate không tự bảo đảm thông tin đã có trước thời điểm ra quyết định.
4. **Corporate action và cơ sở số cổ phiếu chưa xác minh độc lập.** Không tự tái dựng số cổ phiếu lịch sử và chưa tính official free-float/capping.
5. **Thành phần VNINDEX được xấp xỉ bằng floor HOSE theo ngày.** Chưa đối chiếu đủ danh sách eligible/index divisor của HOSE để gọi kết quả là trọng số chính thức.
6. **Mã cũ có thể bị thiếu lịch sử, volume=0 hoặc thay đổi danh tính.** Không tự động coi giá báo cáo là giá có thể giao dịch được.
7. **Kiểm định dữ liệu không phải kiểm định model.** Chưa retrain, chưa có kết quả out-of-sample mới hoặc cam kết cải thiện dự báo từ feature vốn hóa.

Đề xuất thí nghiệm: giữ baseline VNINDEX từ 2006; tạo bản feature mở rộng ở giai đoạn có dữ liệu từ 2019 trở đi; so sánh trên cùng cửa sổ kiểm thử theo thời gian. Fit preprocessing chỉ trên train, chọn feature trên validation, giữ test cuối không dùng để chọn mô hình. Chỉ khi hoàn thiện lịch thành phần/công bố mới tuyên bố backtest point-in-time chặt chẽ.

## 13. Cấu trúc bàn giao

```text
team_vnindex_2006_20261029/
  prices/                         # 122 CSV, một mã/chỉ số một file
  coverage.csv                    # Số dòng và khoảng thực tế từng loại dữ liệu
  README.md                       # Hướng dẫn ngắn
  BAO_CAO_PHUONG_PHAP.md           # Báo cáo này
  SHA256SUMS.txt                   # Checksum snapshot
  membership_snapshot_20261026.json
  archive/
    symbols/                      # Raw nmquan/DNSE và audit ban đầu
    vn100_full/                   # Raw TradingView và thử nguồn VN100
    vn30_capital/                 # Raw vốn hóa cổ phiếu, universe và merge audit
    vnindex_capital/              # Raw mẫu số, lịch floor, audit và verification
  sources/                        # Raw VN100 của các nguồn dùng đối chiếu
```

Không còn các bản ZIP, Excel tổng hợp và CSV VN100 chia theo provider đã xuất nhầm trước đó. Các bản raw còn giữ phục vụ audit, tái dựng và xác minh nguồn của từng con số.
