# Dữ liệu nghiên cứu VNINDEX cho team

Mở trực tiếp thư mục `prices/`: 122 file CSV, mỗi mã một file. Giữ bộ giá VN100 đã tải và bổ sung các mã VN30 lịch sử. Tổng 415,167 dòng. Vốn hóa chỉ bổ sung cho nhóm 76 mã đã xác định từng thuộc VN30; chưa chứng nhận danh sách này bao trùm mọi thay đổi lịch sử.

- VNINDEX.csv: 2006-01-03 đến 2026-10-28, nguồn nmquan, đối chiếu DNSE.
- VN30.csv: 2012-02-06 đến 2026-10-28, nguồn nmquan, đối chiếu DNSE.
- VN100.csv: 2014-01-27 đến 2026-10-28, 3.179 phiên, chuỗi OHLCV TradingView HOSE:VN100. Ngày cơ sở HOSE là 2014-01-24; nguồn không trả phiên đó nên không tự tạo dữ liệu. Không thiếu phiên so với lịch VNINDEX trong khoảng từ 2014-01-27.
- 100 cổ phiếu: ngày đầu thực tế khác nhau; xem ngay các cột DataStart/DataEnd trong từng file hoặc coverage.csv.

## Cột trong từng CSV

Date, Open, High, Low, Close, Volume là dữ liệu ngày. Source ghi nguồn được chọn; PriceUnit ghi đơn vị giá; DataStart/DataEnd là khoảng thực tế của file; UniverseBasis ghi cơ sở lựa chọn mã; HistoricalMarketCapAvailable cho biết dòng đó có quan sát vốn hóa hay không. Date dùng YYYY-MM-DD, CSV UTF-8 BOM, dấu phẩy phân cách. Giá cổ phiếu là VND theo nhà cung cấp, chỉ số là điểm.

## Nguồn và chất lượng

VN100 dùng một nguồn liền mạch, đối chiếu VNDIRECT trên 2.290 phiên trùng nhau: ngày 2025-07-29 TradingView Close=1578.81, VNDIRECT Close=1578.59; giữ TradingView. DNSE chỉ trả VN100 từ 2025-08-27; SSI từ 2018-12-11; truy vấn riêng 2014 và 2015–2017 rỗng. Không ghép tùy tiện phương pháp điều chỉnh giá khác nhau.

- TradingView: https://www.tradingview.com/symbols/HOSE-VN100/ ; websocket data.tradingview.com, ngày, regular session, adjustment=splits.
- nmquan: https://nmquan.vn/data/api/nen/{Ticker}.json
- DNSE: https://services.entrade.com.vn/chart-api/v2/ohlcs/index hoặc /stock
- VNDIRECT: https://dchart-api.vndirect.com.vn/dchart/history
- SSI: https://iboard-api.ssi.com.vn/statistics/charts/history

archive/ và sources/ giữ dữ liệu gốc cùng audit để truy vết, không phải các file đầu vào train thay thế. archive/symbols/<mã>/audit.json ghi bản ghi cách ly và khác biệt lợi suất giữa nmquan/DNSE. Phương pháp điều chỉnh cổ tức/chia tách chưa được xác minh độc lập. Không tự điền phiên thiếu; loại phiên 2026-10-29 vì lúc tải chưa đóng cửa.

## Giới hạn cần biết khi học

Rổ 100 cổ phiếu là snapshot 2026-10-26 theo iwinstock (membership_snapshot_20261026.json), chưa chứng nhận độc lập là rổ HOSE chính thức; không phải rổ thành phần lịch sử. Có survivorship bias khi backtest quá khứ. Ngày đầu quan sát không mặc định là ngày IPO; có thể chứa lịch sử trước chuyển sàn. Đã bổ sung vốn hóa nhà cung cấp cho nhóm VN30 lịch sử theo phạm vi ở dưới. Chưa có số cổ phiếu lưu hành và free-float lịch sử để tái lập độc lập trọng số chỉ số. Bộ này dành cho nghiên cứu, chưa chứng nhận để train production. Quyền phân phối lại nguồn chưa được xác minh.

Chia train/validation/test theo thời gian và chỉ fit scaler trên train. SHA256SUMS.txt dùng kiểm tra cùng phiên bản file.

## Vốn hóa nhóm VN30 lịch sử

Quy tắc: giữ mọi mã từng thuộc VN30 đã xác định; khi ra rổ vẫn giữ dữ liệu, mã mới vào bổ sung khi thu thập. 76 mã trong archive/vn30_capital/universe.json; nguồn đối chiếu ghi trong file đó. Danh sách chưa chứng nhận hoàn chỉnh, không tự động suy đoán các thay đổi tương lai.

- MarketCapVND: vốn hóa theo ngày do VNDIRECT báo cáo, đơn vị VND, API https://api-finfo.vndirect.com.vn/v4/ratios?q=code:{Ticker}~ratioCode:MARKETCAP&size=10000 . Không tính lại bằng số cổ phiếu hiện tại. Dữ liệu nhiều mã bắt đầu 2017-12-15, không đủ từ 2006. Trống nghĩa là không có quan sát hợp lệ tại ngày đó.
- MarketCapDataStart/End: phạm vi vốn hóa thực tế sau khi ghép theo ngày có giá hợp lệ. Không ghép các bản ghi vốn hóa sau khi lịch giá của một mã đã kết thúc; ví dụ PVF có bản ghi ratio 2017–2024 nhưng lịch giá tải được kết thúc 2013, nên vốn hóa PVF để trống. Phương pháp và danh tính doanh nghiệp qua sáp nhập/niêm yết lại chưa được xác minh độc lập.
- TrackedUnionCapShare/Rank/ObservedCount: tỷ trọng (0–1), hạng vốn hóa, và số mã có quan sát trong nhóm theo dõi ngày đó. Mẫu số chỉ gồm các mã có vốn hóa hợp lệ; thiếu mã làm mẫu số thay đổi. KHÔNG phải tỷ trọng toàn HOSE hay trọng số chính thức VNINDEX/VN30.
- MarketCapLag1VND và TrackedUnionCapShareLag1: lấy đúng phiên VNINDEX trước đó, không forward-fill qua các phiên thiếu. Dự báo trước phiên t nên dùng dữ liệu trễ thay vì vốn hóa cuối phiên t.
- VN30MemberOnDate: trước khi VN30 ra mắt=False; 2012–trước 2019-02-11 để trống vì chưa xác minh rổ theo từng đợt. Từ 2019-02-11 dùng tái dựng của nguồn thứ cấp và snapshot mới nhất có hiệu lực, không phải dữ liệu HOSE lịch sử đã chứng nhận. VN30MembershipEvidence ghi mức xác minh. Blank KHÔNG đồng nghĩa False. Chưa có ngày công bố cho mọi sự kiện nên chưa chứng nhận point-in-time cho backtest.
- VN30RawCapShare: chỉ tính cho thành viên theo snapshot khi đủ vốn hóa của 30 mã. Tỷ trọng vốn hóa THÔ, chưa điều chỉnh free-float/giới hạn tỷ trọng/ngành; không phải trọng số VN30 chính thức.
- Một số mã cũ (FLC/HVG/PVF/ROS) dùng lịch giá VNDIRECT stock_prices khi nmquan không có; dùng OHLC gốc x1000 sang VND, Volume=nmVolume. Không nối nguồn giá khác nhau trong một mã. Nguồn này có thể thiếu lịch sử đầu niêm yết; xem DataStart và coverage.csv. Có phiên volume=0, không mặc định là giao dịch thực hiện được.
- Nguồn vốn hóa là số liệu lịch sử do nhà cung cấp hiện trả về, chưa xác minh lịch sử sửa đổi/publication time. Chưa chứng nhận là dữ liệu point-in-time.

archive/vn30_capital/ giữ phản hồi gốc nén, manifest tải, danh sách nguồn, và merge_audit.json. File giá mỗi mã vẫn duy nhất trong prices/; dữ liệu gốc là bằng chứng để kiểm tra, không phải bản CSV train thứ hai.

## Tỷ trọng so với vốn hóa VNINDEX

Đã thêm VNINDEXCapSharePct = MarketCapVND / VNINDEXMarketCapVND × 100, đồng ngày và cùng nguồn VNDIRECT. Mẫu số do API ratios code=VNINDEX, group=MARKET, ratioCode=MARKETCAP báo cáo, phủ 2019-07-19 đến 2026-10-28. Không lấy điểm chỉ số làm mẫu số; không thay mẫu số bằng tổng 76 mã.

Đây là ƯỚC LƯỢNG tỷ trọng vốn hóa theo số liệu nhà cung cấp, chưa chứng nhận bằng trọng số chỉ số HOSE chính thức. Chưa xác minh độc lập cơ sở số cổ phiếu niêm yết/lưu hành, lịch sử sửa số liệu và lịch thành phần VNINDEX.

ListingExchange là sàn theo stock_prices.floor đúng ngày. Chỉ tính tỷ trọng dương nếu floor=HOSE/HSX và có đủ tử/mẫu. Nếu HNX/UPCOM, ghi 0 với trạng thái EXCLUDED_NON_HOSE khi có mẫu số. Nếu thiếu sàn, tử số hoặc mẫu số thì để trống và ghi lý do trong VNINDEXCapShareStatus. Không mặc định mã hiện ở HOSE đã luôn ở HOSE. Lịch sử sàn là bằng chứng đại diện, chưa chứng nhận đủ điều kiện thành phần chỉ số từng ngày.

VNINDEXCapShareLag1Pct lấy tỷ trọng ở phiên quan sát VNINDEX liền trước trong bộ dữ liệu; không lấy ngày có dữ liệu gần nhất của riêng cổ phiếu để lấp ngày thiếu. Cột này phù hợp hơn cho dự báo trước phiên kế tiếp. Không có tỷ trọng cho giai đoạn thiếu mẫu số trước 2019-07-19.

VNINDEX.csv giữ vốn hóa tổng trong MarketCapVND. archive/vnindex_capital/ giữ dữ liệu nguồn và merge_audit.json. Báo cáo đầy đủ: BAO_CAO_PHUONG_PHAP.md.
