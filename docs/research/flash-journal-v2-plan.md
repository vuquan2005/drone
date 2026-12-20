# Kế hoạch journal flash v2

Ngày 19/12/2026. Nhánh `feat/flash-journal-v2`.

## Mục tiêu

Khắc phục tình trạng mất mẫu khi ghi telemetry sau [PR #81](https://github.com/vuquan2005/drone/pull/81).
Giữ đủ kết quả Rate PID hợp lệ ở nhịp danh định 400 Hz, IMU raw 800 Hz,
attitude control 100 Hz, RC 20 Hz và VBAT 5 Hz để đánh giá bộ điều khiển
trên bộ gá và khi bay theo [mục tiêu đề tài](../phieu-giao-de-tai.md).
Giữ độ chính xác, timestamp, sequence và cấu hình của các luồng hiện có.

## Cơ sở thiết kế

Ảnh flash ngày 19/12 tại
`experiments/raw/export/flash_export_20261219_173437_212233/flash.bin`
có 59.631 page DATA, 91.250 frame và 10.824.417 byte payload. Payload
trung bình đầy 78,2%. Bốn phiên có END báo tổng cộng 42.740 frame bị bỏ.
CRC của page và frame đã lưu đều hợp lệ. Các phiên trước #81 không báo mất
frame trong lần thử ngày 18/12 lúc 19:17.

ArduPilot sử dụng ring buffer dạng luồng byte, record có thể qua ranh giới
page và page header mặc định dài 6 byte. Betaflight và INAV dùng mã hóa
sai phân và số nguyên độ dài biến đổi để giảm kích thước log.

- [ArduPilot AP_Logger_Block](https://github.com/ArduPilot/ardupilot/blob/master/libraries/AP_Logger/AP_Logger_Block.cpp)
- [ArduPilot AP_Logger_Flash_JEDEC](https://github.com/ArduPilot/ardupilot/blob/master/libraries/AP_Logger/AP_Logger_Flash_JEDEC.cpp)
- [Betaflight Blackbox](https://github.com/betaflight/betaflight/blob/master/src/main/blackbox/blackbox.c)
- [INAV flashfs](https://github.com/iNavFlight/inav/blob/master/src/main/io/flashfs.c)
- [PX4 ULog](https://docs.px4.io/main/en/dev_log/ulog_file_format)

Ưu tiên luồng byte và giảm overhead trước. Sau khi kiểm tra trên board,
cân nhắc giảm thời gian thao tác SPI hoặc nén delta theo nhu cầu.

## Thiết kế đề xuất

### Page DATA

Giữ page vật lý 256 byte, journal append-only, BEGIN và END. Dùng
magic `DRJ!` và version 2. Layout dự kiến (little-endian).

| Offset | Kiểu    | Trường        | Ý nghĩa                              |
| -----: | ------- | ------------- | ------------------------------------ |
|      0 | byte[4] | magic         | DRJ!                                 |
|      4 | uint8   | version       | 2                                    |
|      5 | uint8   | kind          | BEGIN / DATA / END                   |
|      6 | uint8   | payload_size  | 0–236 byte                           |
|      7 | uint8   | first_record  | Offset record đầu tiên trong payload |
|      8 | uint16  | physical_page | Chỉ số page vật lý                   |
|     10 | uint16  | session_id    | Chỉ số page BEGIN                    |
|     12 | uint32  | uptime_ms     | Timestamp theo quy ước journal       |
|     16 | uint32  | crc32         | CRC phần header trước CRC + payload  |
|     20 | byte[]  | payload       | Tối đa 236 byte                      |

`first_record = 0xFF` khi không có đầu record trong page. Với DATA,
offset khác `0xFF` phải nhỏ hơn `payload_size`. BEGIN/END dùng `0xFF`.
Chỉ số page và session 16 bit biểu diễn đủ 65.536 page của W25Q128FV.
Giữ kiểu rộng hơn cho biến đếm và địa chỉ trong firmware để biểu diễn
cả trạng thái hết flash.

### Record và buffering

- Record flash có header 2 byte gồm type và độ dài payload, theo sau là
  payload tương ứng của DRT v1. Record có thể chạy qua ranh giới page,
  kể cả hai byte header của record. Version journal xác định schema record.
- Ghi CRC-32/ISO-HDLC cho mỗi page, dùng cùng thuật toán hiện tại.
  RTT vẫn dùng nguyên frame DRT cùng CRC của nó. Encoder flash dùng chung
  payload với RTT để hạn chế triển khai trùng và giữ độ chính xác.
- Ring buffer nhận trọn record hoặc bỏ trọn record khi thiếu RAM. Đọc
  theo thứ tự FIFO, lấy đủ 236 byte mỗi page. Flush page dở khi dừng RECORD
  hoặc đến deadline 100 ms hiện có. Giữ một page RAM để chuẩn bị ghi và một buffer tối đa 236 byte
  cho phần record chuyển sang page tiếp theo.
- Giữ CONFIG ở đầu mỗi phiên. Luồng record không đổi thứ tự, kể cả CONFIG
  và attitude control cần cấu hình để giải mã rate request.
- Khi mất hoặc hỏng page, decoder bỏ record đang dở, sử dụng `first_record`
  ở page hợp lệ kế tiếp để đồng bộ. CRC, ID phiên và chỉ số page được kiểm
  tra trước khi dùng payload. Không nối record qua ranh giới session.
  Record bị cắt bởi reset hoặc lỗi ghi được tính vào chẩn đoán giải mã.
- Dành chỗ cho END trước khi nhận dữ liệu cuối. Kiểm tra dung lượng để
  tránh bắt đầu record mà flash không đủ chỗ hoàn tất. END tiếp tục đếm
  record đã lưu đầy đủ và record bị bỏ. Chỉ tính record đã ghi sau khi
  page chứa byte cuối cùng được xác nhận ghi thành công.

### Tương thích

Firmware nhận diện cả journal v1 và v2 khi quét, tìm marker, liệt kê và
xuất session. Mỗi session chỉ dùng một version. Session mới ghi v2,
có thể nối tiếp các session v1 trong vùng flash còn trống. Marker DRM1,
giao thức chuyển ảnh DRE v1, retransmission, xác nhận CRC toàn ảnh và
xóa flash theo quy trình hiện có tiếp tục được hỗ trợ.

Công cụ export mới đọc cả v1/v2, dùng cùng decoder payload và schema
CSV hiện tại. Cập nhật công cụ cùng firmware khi bắt đầu ghi v2.

## Ước tính hiệu quả

Tại nhịp danh định, giả sử batch IMU và Rate đầy, lưu lượng v1 là
43.050 B/s (325 frame/s). Bỏ 10 byte overhead/frame và tăng payload
page lên 236 byte cho lưu lượng 39.800 B/s, tương đương khoảng 169 page/s.
V1 ngay cả khi lấp đầy payload tuyệt đối cũng cần khoảng 186 page/s.

Tính lại trên các record thực có trong ảnh flash ngày 19/12, giữ nguyên
payload và thứ tự, làm tròn số page riêng từng session.

| Session | Page DATA v1 | Page DATA v2 ước tính |
| ------: | -----------: | --------------------: |
|       0 |       13.162 |                 9.126 |
|   13164 |          353 |                   269 |
|   13519 |        2.963 |                 2.145 |
|   16483 |        9.988 |                 6.966 |
|   26473 |       33.165 |                23.496 |
|    Tổng |       59.631 |                42.002 |

Mức giảm 29,6% là ước tính trên dữ liệu đã ghi thành công. Dữ liệu bị bỏ
trong lần thử gốc không thể khôi phục từ ảnh này. Phiên đầy tải cần kiểm
chứng thông lượng thực, đặc biệt khi batch dở hoặc RTT chạy đồng thời.

## Kết quả kiểm tra ngày 19/12/2026

Chuyển các frame DRT có CRC hợp lệ trong ảnh v1 thành record v2 bằng cách
giữ type và payload, đóng gói 236 byte/page theo từng session, đặt offset
First record theo ranh giới thực và tính CRC page mới. Giữ BEGIN/END và
ánh xạ ID phiên theo địa chỉ BEGIN mới. Giải mã hai ảnh ở thư mục tạm rồi
so sánh CSV và CONFIG từng phiên.

Kết quả 42.002 page DATA, 5 phiên (1 gián đoạn), không có orphan page
hay invalid_telemetry ở ảnh mô phỏng, 30 tệp CSV/CONFIG khớp từng byte.
Fixture và test trên máy tính cũng kiểm tra record bị chia ngay tại
header, dừng phiên trong lúc ghi page có record dở và export hỗn hợp v1/v2.

Build STM32 Debug dùng 17.720 byte RAM và 102.344 byte flash nội;
Release dùng 17.672 byte RAM và 55.476 byte flash nội.
17 kiểm thử C (flash, logging, runtime, rate, IMU) và 73 kiểm thử RTT
Python đều đạt. Thông lượng và drop count thực tế còn cần đo trên board;
ST-LINK chưa kết nối tại thời điểm kiểm tra.

## Kiểm tra trên board ngày 20/12/2026

Session 13049 trong `flash_export_20261220_000751_636703` có thời lượng
26,881 giây, cùng cấu hình IMU và PID với dữ liệu ngày 19/12.

- 3.489/3.490 page DATA đầy 236 byte; page cuối có 199 byte.
- 6.255 record đã ghi, 210 record bị bỏ (3,25%).
- Export đủ 3.492 page, CRC khớp, `invalid_pages = invalid_telemetry = 0`.
- Khi PID hoạt động, Rate lưu được khoảng 383 Hz trên nhịp sinh mẫu
  khoảng 398 Hz (loại các khoảng gián đoạn từ 100 ms khi tính nhịp).
- Trong khoảng uptime từ 47 đến 53 giây, Rate khoảng 400 Hz, IMU khoảng
  800 Hz và không có khoảng nhảy sequence. Vòng attitude không hoạt động
  trong đoạn này.
- Khi vòng attitude hoạt động cùng Rate và IMU, vẫn mất mẫu. Tốc độ ghi
  quan sát theo timestamp page ổn định khoảng 150 page/s, thấp hơn nhu
  cầu danh định khoảng 169 page/s.

Journal v2 đã lấp đầy page như dự kiến. Cần tăng thông lượng ghi và kiểm
tra tiếp với tải liên tục, gồm thử nghiệm dài 120 giây và đối chiếu RTT.

### Thử SPI2 18 MHz và polling BUSY 250 µs

Các phiên dưới đây có cùng CONFIG IMU/PID với session 13049. Thông lượng
trong bảng là trung bình các giây có ít nhất 300 mẫu Rate và 80 mẫu
Attitude control. Do tải thực tế khác nhau, số này chỉ phản ánh các khoảng
ghi quan sát được.

| Session | Cấu hình ghi              | Thời lượng (s) | Page/s khi tải cao | Record bỏ |
| ------: | ------------------------- | -------------: | -----------------: | --------: |
|   13049 | SPI2 9 MHz                |          26,88 |              148,6 |       210 |
|   16541 | SPI2 18 MHz               |          54,02 |              158,5 |       638 |
|   25045 | SPI2 18 MHz, BUSY 250 µs  |          20,74 |              158,9 |         0 |
|   27970 | SPI2 18 MHz, BUSY 250 µs  |          20,55 |              166,7 |         0 |
|   31242 | Thêm tối đa 3 record/lượt |          24,74 |              166,3 |         0 |

Session 16541 thuộc export `flash_export_20261220_121653_465068`,
25045 thuộc `flash_export_20261220_122743_962946`, và 27970 thuộc
`flash_export_20261220_123757_441466`. Session 27970 vẫn dùng firmware
polling 250 µs với một record mỗi lượt do chưa nạp bản thay đổi recorder.

Tất cả các phiên trên có CRC hợp lệ, `invalid_pages = invalid_telemetry = 0`.
Session 27970 có khoảng 10 giây tải cao liên tục, không mất mẫu theo sequence.
Rate khi chạy liên tục đạt khoảng 397,33 Hz, IMU 794,66 Hz, P95/P99 của
`dt_us` lần lượt là 3.461/3.772 µs.

Session 31242 thuộc export `flash_export_20261220_124241_762209`, dùng
SPI2 18 MHz, polling BUSY 250 µs và giới hạn nạp 3 record mỗi lượt
runtime. Có khoảng 16 giây tải cao liên tục, ghi đủ 6.892 record với CRC
hợp lệ và không mất mẫu theo sequence. Rate liên tục đạt 396,03 Hz,
IMU đạt 793,57 Hz, P95/P99 của `dt_us` là 3.509/3.797 µs. Tiếp tục
kiểm chứng bằng phiên tải cao dài hơn.

## Các bước triển khai

### 1. Chốt giao thức và kiểm tra bằng dữ liệu cũ

- [x] Bổ sung đặc tả v2 vào [flash-journal.md](../../protocol/flash-journal.md),
      gồm layout, CRC, cách đồng bộ sau lỗi, quy ước END và tương thích v1.
- [x] Tạo fixture v2 có record chia qua page, kể cả header record bị chia.
- [x] Cập nhật `tools/rtt/flash_export.py` đọc v1/v2, nối record và sử dụng
      decoder payload hiện có. Dùng parser có bộ nhớ giới hạn theo kích
      thước record.
- [x] Mô phỏng chuyển các page DATA v1 hợp lệ sang v2 trong thư mục tạm.
      So sánh từng CSV và CONFIG theo session với kết quả export gốc.
      Báo số page, tỷ lệ đầy và thông lượng danh định.

### 2. Firmware ghi luồng byte

- [x] Cập nhật `app_flash_journal.c` và header tương ứng để ghi v2,
      đọc envelope v1/v2 và khôi phục vị trí append sau reset.
- [x] Cập nhật `app_flash_recorder.c` để FIFO chứa record liên tục, cấp
      đủ byte cho page và theo dõi record hoàn tất kể cả khi bị chia.
      Bắt đầu với ngân sách RAM hiện có 2 KiB, kiểm tra kích thước build.
- [x] Cập nhật `app_telemetry.c` và API recorder để dùng chung encoder
      payload, tạo CRC DRT khi cần gửi RTT và giữ lịch telemetry hiện tại.
- [x] Cập nhật `flash_export.c` và các đường quét/marker/erase sử dụng
      decoder journal, bao gồm list session, export toàn chip và export
      từng session.
- [x] Kiểm thử FIFO đầy, vòng qua cuối buffer, batch dở, stop/start,
      mất RC, hết flash, reset giữa record, page CRC sai, marker bị lỗi
      và ảnh có cả v1/v2. Kiểm tra dữ liệu hợp lệ sau page lỗi được phục hồi.

### 3. Kiểm chứng thông lượng

- [x] Build Debug và Release, chạy các nhóm test C flash, logging, runtime
      và rate cùng test Python RTT. Đối chiếu kích thước RAM/flash của build.
- [ ] Thử trên bộ gá với cùng cấu hình IMU và PID như lần thử 19/12.
      Ghi tối thiểu một phiên tải liên tục 120 giây và một phiên đủ dài
      đến khi flash đầy. Thử Release ghi flash và Debug có RTT chạy cùng.
- [ ] Export, xác minh CRC và CONFIG, kiểm tra sequence từng luồng,
      `dt_us`, drop count và mức đầy page. Đối chiếu Rate cùng timestamp
      với RTT ở các khoảng RTT không mất dữ liệu.

### 4. Tối ưu driver nếu thông lượng vẫn thiếu

- [x] Rà soát `bsp_flash.c`, mỗi page hiện cần đọc trạng thái, kiểm tra
      vùng đã xóa, ghi, chờ BUSY và đọc xác minh. Ưu tiên giảm độ trễ
      giữa các bước và các lần poll trạng thái. Thử riêng để đo tác động.
- [x] Nạp tối đa 3 record FIFO mỗi lượt runtime, dừng khi page đầy
      hoặc journal từ chối record. Kiểm tra giới hạn trong test và session 31242.
- [ ] Nếu bỏ kiểm tra page trống hoặc đọc xác minh từng page, giới hạn
      thay đổi ở vùng journal append đã được xác nhận xóa và giữ kiểm tra
      bảo vệ ghi, timeout, CRC khi đọc lại cùng các đường ghi marker/erase.
      Kiểm chứng recovery trên board trước khi đưa đường ghi mới vào sử dụng.
- [ ] Nếu vẫn thiếu thông lượng hoặc cần ghi lâu hơn, thử delta encoding
      trên dữ liệu Rate thực trước. Đánh giá sai số và thời gian CPU khi
      sử dụng fixed-point, đồng thời định nghĩa điểm đồng bộ định kỳ và
      trường hợp fallback. Quyết định phạm vi codec dựa trên kết quả thử.

## Tiêu chí hoàn thành

- `dropped_frames = 0` trong các phiên tải thử liên tục, không có khoảng
  mất sequence của các mẫu được sinh hợp lệ trong mỗi phiên.
- Rate duy trì nhịp danh định 400 Hz trong đoạn PID hoạt động hợp lệ,
  IMU khoảng 800 Hz, chu kỳ điều khiển không suy giảm so với lần chạy
  đối chứng cùng build và điều kiện. Các khoảng reset PID phải được nhận
  diện khi đánh giá nhịp Rate.
- Page DATA đầy payload khi có backlog, giảm số page gốc theo mức đã mô
  phỏng, và `invalid_pages = invalid_telemetry = 0` trong thử nghiệm
  ghi/xuất bình thường.
- Đọc được dữ liệu v1, v2 và phiên bị gián đoạn, không ghi đè dữ liệu cũ
  khi khởi động lại. Các CSV giữ nguyên đơn vị và hệ trục FRD.
- Lưu ảnh flash gốc, cấu hình và kết quả kiểm tra để tái lập thí nghiệm.
