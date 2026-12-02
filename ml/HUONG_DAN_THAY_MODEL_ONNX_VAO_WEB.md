# HƯỚNG DẪN THAY THẾ & TÍCH HỢP MODEL ONNX MỚI VÀO WEB / BACKEND JAVA SPRING BOOT

Tài liệu này hướng dẫn chi tiết cách hệ thống Web hiện tại đang nạp model ONNX và các bước cụ thể để bạn thay model ONNX mới vào chạy trên Web mà không bị lỗi checksum hay xung đột trạng thái Database.

---

## 1. Hiểu cơ chế Backend Java hiện tại đang chạy ONNX như thế nào?

Trong dự án của bạn, phần dự đoán xu hướng VN-Index trên Web chạy trực tiếp trong bộ nhớ **Java Spring Boot** (thư mục `backend/`) thông qua thư viện `com.microsoft.onnxruntime`, cụ thể ở **4 file chính**:

1. **Thư mục chứa file Model của Backend**:
   `backend/src/main/resources/models/shock/`
   Gồm các file:
   - `shock_regime.onnx`: File mô hình ONNX dự báo xu hướng T+20.
   - `contract.json`: Khai báo danh sách tên cột đặc trưng (`features`), ngày biên (`boundary`) và tham số (`parameters`).
   - `market_seed.json`: Dữ liệu lịch sử nến VNINDEX & E1VFVN30 làm mồi.
   - `regime_t60.onnx`, `regime_t120.onnx`: Hai model phụ cho T+60 và T+120.
   - **`checksums.json`**: Chứa mã băm `SHA-256` của tất cả các file trên. **Nếu bạn chép đè file `.onnx` mà không cập nhật `checksums.json`, Backend sẽ báo lỗi `ONNX checksum mismatch` và từ chối khởi động!**

2. **File nạp và chạy ONNX (`ShockOnnxModel.java`)**:
   `backend/src/main/java/com/equifolio/optimizer/ShockOnnxModel.java`
   - Dòng 33–40: Kiểm tra mã băm SHA-256 của từng file trong `checksums.json`.
   - Dòng 52–53: Kiểm tra `names(20).size() != 45` (mặc định đang khóa cứng 45 đặc trưng của model `shock` cũ).
   - Dòng 95–101: Truyền các Tensor đầu vào (`features`, `horizon_sigma`, `parameters`, `previous_ema`, `contiguous`) vào `OrtSession` và lấy ra 2 cổng `class_scores` + `ema`.

3. **File tính đặc trưng trong Java (`ShockFeatures.java`)**:
   `backend/src/main/java/com/equifolio/optimizer/ShockFeatures.java`
   - Hiện tại file Java này chỉ tính **45 đặc trưng** từ 2 chuỗi `VNINDEX` và `E1VFVN30`.

4. **File lưu kết quả vào PostgreSQL & cấp API cho Web (`EmbeddedRegimeService.java` & `NativeRegimeController.java`)**:
   - Đọc/ghi trạng thái EMA vào2 bảng PostgreSQL là `ml_regime_streams` và `ml_regime_predictions`.

---

## 2. Hai Phương Án Thay Model ONNX Mới Vào Web

Bạn có **2 phương án** tùy theo mục đích demo với giảng viên:

---

### PHƯƠNG ÁN A: Tích hợp bản mạnh nhất `Ultra-Ensemble v3` (267 đặc trưng — F1 = 60.33%, Pooled = 64.68%)

Vì bản **Ultra-Ensemble v3** (`ml/artifacts/vnindex_ultra_v3_onnx_20261108_deploy/model.onnx`) sử dụng tới **267 đặc trưng** (bao gồm độ rộng 119 cổ phiếu HOSE, vốn hóa VN30, giao dịch thỏa thuận, chứng khoán Mỹ/Châu Á, tỷ giá USD/VND, P/E và 18.230 bài báo tài chính), còn class `ShockFeatures.java` cũ trong Java chỉ tính được 45 biến từ VNINDEX + ETF, nên cách chuẩn xác và nhanh nhất để đưa kết quả `Ultra-Ensemble v3` lên Web là:

#### Bước 1: Copy file `model.onnx` và `contract.json` vào thư mục resources của Backend
Chạy lệnh sau trong PowerShell tại thư mục gốc dự án:
```powershell
Copy-Item "ml\artifacts\vnindex_ultra_v3_onnx_20261108_deploy\model.onnx" "backend\src\main\resources\models\shock\ultra_v3_regime.onnx"
Copy-Item "ml\artifacts\vnindex_ultra_v3_onnx_20261108_deploy\contract.json" "backend\src\main\resources\models\shock\ultra_v3_contract.json"
```

#### Bước 2: Cập nhật `ShockOnnxModel.java` (nếu muốn Java gọi trực tiếp `ultra_v3_regime.onnx`)
Mở file `backend/src/main/java/com/equifolio/optimizer/ShockOnnxModel.java`:
1. **Tại dòng 52–53**, bỏ điều kiện khóa cứng 45 biến:
   ```java
   // Sửa từ:
   if(contracts.get(20).path("class_scores_are_probabilities").asBoolean(true)
       || names(20).size()!=45)throw new IllegalStateException("Invalid shock model contract");

   // Thành:
   if(names(20).isEmpty()) throw new IllegalStateException("Invalid shock model contract");
   ```
2. **Tại dòng 79**, bỏ chặn `Double.isFinite(v)` nếu dùng `ultra_v3_regime.onnx` (vì đồ thị `ultra_v3_regime.onnx` đã nhúng sẵn bộ `IsNaN -> Where(Median)` bên trong ONNX để tự xử lý các biến khuyết!):
   ```java
   // Xóa hoặc comment dòng 79:
   // for(double v:input.features())if(!Double.isFinite(v))throw new IllegalArgumentException("INVALID_MODEL_INPUT");
   ```
3. **Tại dòng 100–101**, đồ thị `ultra_v3_regime.onnx` nhận đúng 4 cổng đầu vào (`features`, `horizon_sigma`, `previous_ema`, `contiguous` — không cần truyền `parameters` bên ngoài vì trọng số và cổng vĩ mô đã được hàn cứng bên trong đồ thị ONNX):
   ```java
   var result = sessions.get(20).run(
       Map.of(
           "features", features,
           "horizon_sigma", sigma,
           "previous_ema", ema,
           "contiguous", carry
       ),
       Set.of("class_scores", "ema", "raw_scores")
   );
   double[] scores = ((double[][]) result.get("class_scores").orElseThrow().getValue())[0];
   double[] next   = ((double[][]) result.get("ema").orElseThrow().getValue())[0];
   double[] raw    = ((double[][]) result.get("raw_scores").orElseThrow().getValue())[0];
   ```

---

### PHƯƠNG ÁN B (KHUYÊN DÙNG ĐỂ CHẠY WEB NGAY LẬP TỨC): Thay thế Drop-In 100% vào khung 45 biến hiện tại của Java (`shock_regime.onnx`) — KHÔNG cần sửa bất kỳ dòng code Java nào!

Tôi đã xuất sẵn cho bạn một bản **`shock_regime.onnx` Drop-In 45 biến** tại thư mục:
`ml/artifacts/vnindex_ultra_45f_java_dropin_20261108/`
Bản này nhận **đúng 45 đặc trưng của `ShockFeatures.java` + 5 cổng đầu vào (`features`, `horizon_sigma`, `parameters`, `previous_ema`, `contiguous`)** mà `ShockOnnxModel.java` đang gọi, nhưng bên trong đồ thị ONNX đã được nâng cấp bằng thuật toán mới (**Multi-seed LightGBM 2006–2026 + Recency GBDT + Continuous Z-Return Regressor + Analog KNN + Cổng Cấu trúc Pullback MA200**).

#### Cách thay vào Web chỉ với 2 bước (mất 5 giây):

**Bước 1: Copy đè trọn bộ cả 3 chân trời `T+20` (`shock_regime.onnx`), `T+60` (`regime_t60.onnx`), `T+120` (`regime_t120.onnx`) kèm file `.json` vào Backend và tự động cập nhật `checksums.json`**
Chạy đúng 1 lệnh dưới đây trong PowerShell:
```powershell
wsl -e /usr/bin/python3 -c "import shutil, hashlib, json; from pathlib import Path; s20=Path('/mnt/d/Project_CT250H_NienLuanChuyenNganh/ml/artifacts/vnindex_ultra_45f_java_dropin_20261108'); s60=Path('/mnt/d/Project_CT250H_NienLuanChuyenNganh/ml/artifacts/vnindex_t60_t120_java_dropin_20261111'); dst=Path('/mnt/d/Project_CT250H_NienLuanChuyenNganh/backend/src/main/resources/models/shock'); shutil.copyfile(s20/'shock_regime.onnx', dst/'shock_regime.onnx'); shutil.copyfile(s20/'contract.json', dst/'contract.json'); shutil.copyfile(s60/'regime_t60.onnx', dst/'regime_t60.onnx'); shutil.copyfile(s60/'regime_t60.json', dst/'regime_t60.json'); shutil.copyfile(s60/'regime_t120.onnx', dst/'regime_t120.onnx'); shutil.copyfile(s60/'regime_t120.json', dst/'regime_t120.json'); cs={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(dst.iterdir()) if p.is_file() and p.name!='checksums.json'}; (dst/'checksums.json').write_text(json.dumps(cs, indent=2)+'\n'); print('Da thay tron bo T20, T60, T120 ONNX moi va cap nhat checksums.json thanh cong!')"
```

*(Nếu bất kỳ lúc nào bạn muốn quay lại model cũ ban đầu, chỉ cần chạy lại: `wsl -e /usr/bin/python3 /mnt/d/Project_CT250H_NienLuanChuyenNganh/ml/prepare_onnx_deployment.py`)*.


#### Bước 2: Nếu bạn tự copy bất kỳ file nào vào `backend/src/main/resources/models/shock/`, hãy chạy lệnh này để cập nhật `checksums.json`
Bất cứ khi nào bạn thay đổi file trong `backend/src/main/resources/models/shock/`, chỉ cần chạy 1 dòng lệnh sau để cập nhật lại `checksums.json` (nếu không cập nhật, Spring Boot sẽ báo lỗi `ONNX checksum mismatch`):
```bash
wsl -e /usr/bin/python3 -c "import hashlib, json; from pathlib import Path; d = Path('/mnt/d/Project_CT250H_NienLuanChuyenNganh/backend/src/main/resources/models/shock'); cs = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.iterdir()) if p.is_file() and p.name != 'checksums.json'}; (d/'checksums.json').write_text(json.dumps(cs, indent=2)+'\n'); print('Updated checksums.json:', cs)"
```

#### Bước 3: Lưu ý quan trọng về `boundary` trong `contract.json` và Database PostgreSQL
1. **Kiểm tra ngày `boundary` trong `contract.json`**:
   Trong file `EmbeddedRegimeService.java` (dòng 44–45):
   ```java
   if (boundary < 0 || snapshot.index().size() - 1 - boundary >= 63)
       return NativeRegimeForecast.unavailable("REFIT_REQUIRED");
   ```
   Backend kiểm tra xem ngày hiện tại có cách ngày `boundary` trong `contract.json` quá **63 phiên giao dịch** (1 quý) hay không. Nếu quá 63 phiên, Web sẽ hiện trạng thái `REFIT_REQUIRED`.
   - Do đó, trong `contract.json`, trường `"boundary"` cần để ở ngày phiên giao dịch gần nhất trong `market_seed.json` (ví dụ `"2026-10-01"` hoặc `"2026-10-28"`).
2. **Xóa state cũ trong bảng PostgreSQL khi đổi model mới (nếu đổi cùng `stream_key`)**:
   - Thực tế `ShockOnnxModel.streamKey(horizon)` tự động băm cả `digest(horizon)` (SHA-256 của file `.onnx` + `contract.json`) vào trong `stream_key`:
     ```java
     return hash(("java-shock-features-v1:VNINDEX:" + horizon + ":" + digest(horizon)).getBytes(StandardCharsets.UTF_8));
     ```
   - Vì vậy khi bạn thay file `.onnx` mới, `stream_key` sẽ tự động sinh mã mới trong bảng `ml_regime_streams` mà **không bị đụng độ** với dữ liệu của model cũ!
   - Tuy nhiên, nếu bạn muốn dọn sạch lịch sử dự báo cũ trong Database để Web tính lại từ đầu với model mới, bạn có thể chạy câu lệnh SQL:
     ```sql
     TRUNCATE TABLE ml_regime_predictions, ml_regime_streams;
     ```

#### Bước 4: Kiểm tra và khởi chạy lại Backend
Tại thư mục `backend/`, chạy kiểm tra hợp đồng ONNX và khởi động server:
```powershell
mvn test -Dtest=ShockOnnxContractTest
mvn spring-boot:run
```
