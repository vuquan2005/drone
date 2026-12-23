# Journal telemetry SPI NOR

## Journal v1

W25Q128FV có 65.536 trang, mỗi trang 256 byte. Chỉ số trang bắt đầu từ 0
và địa chỉ byte bằng chỉ số trang nhân 256. Journal ghi nối tiếp trên vùng
đã xóa. Phần dư ngoài payload giữ giá trị `0xFF`.

| Offset | Số byte | Trường         | Giá trị                                         |
| ------ | ------- | -------------- | ----------------------------------------------- |
| 0      | 4       | Magic          | ASCII `DRJ!`                                    |
| 4      | 1       | Version        | `1`                                             |
| 5      | 1       | Loại trang     | `1` BEGIN, `2` DATA, `3` END                    |
| 6      | 2       | Độ dài payload | Tối đa 232 byte                                 |
| 8      | 4       | Chỉ số trang   | Phải khớp vị trí vật lý                         |
| 12     | 4       | ID phiên       | Chỉ số trang BEGIN                              |
| 16     | 4       | Uptime         | ms modulo 2³²                                   |
| 20     | 4       | CRC            | CRC-32/ISO-HDLC của 20 byte đầu nối với payload |
| 24     | 0–232   | Payload        | Theo loại trang                                 |

Số nhiều byte dùng little-endian. BEGIN có payload rỗng và timestamp lúc
yêu cầu mở. DATA chứa một hoặc nhiều [frame DRT!](telemetry.md) nguyên
vẹn, với timestamp journal lấy lúc nhận frame đầu tiên trong trang. Từng
frame vẫn mang timestamp và CRC gốc. Khi giải mã DATA, kiểm tra CRC của
từng frame theo giao thức DRT!. END có ba trường `uint32` theo thứ tự:
lý do (`1` dừng theo yêu cầu, `2` hết chỗ cho DATA), số frame đã ghi
và số frame bỏ mà bên gọi đã báo. Timestamp END là lúc yêu cầu dừng hoặc
lúc journal xác nhận đã ghi trang DATA cuối cùng khi đầy.

Khi khởi động, journal quét tất cả các trang. Mọi trang có byte khác
`0xFF` đều chiếm chỗ, kể cả trang hỏng hoặc dữ liệu cũ. Vị trí ghi mới
nằm sau trang bị chiếm cuối cùng. DATA và END chỉ thuộc phiên nếu có
BEGIN hợp lệ mở phiên tương ứng. Phiên thiếu END hợp lệ được xem là
gián đoạn. Khi bỏ một trang hỏng giữa phiên, vẫn giữ các trang hợp lệ
phía sau có cùng ID phiên. Sau reset, lần ghi tiếp theo tạo phiên mới.

Mỗi lần mở cần còn ít nhất bốn trang cho BEGIN, một DATA chứa cấu hình,
một DATA chứa telemetry và END. Journal luôn dành một trang cho END. Một trang DATA được đóng khi đầy,
khi frame kế tiếp không vừa, khi đã chờ 100 ms hoặc khi đóng phiên. Bên
gọi giữ frame chưa được nhận để thử lại khi trạng thái trở về OPEN.
Khi SPI, timeout hoặc xác minh flash lỗi, journal báo FAULT đến lần
khởi động lại. Các trang trước đó vẫn có thể phục hồi bằng quét.

## Journal v2

Page vật lý vẫn có 256 byte. Phiên mới dùng version 2, các phiên v1 cũ
vẫn đọc được và giữ nguyên nội dung. Mỗi phiên chỉ dùng một version.

| Offset | Số byte | Trường        | Giá trị                                    |
| ------ | ------- | ------------- | ------------------------------------------ |
| 0      | 4       | Magic         | DRJ!                                       |
| 4      | 1       | Version       | 2                                          |
| 5      | 1       | Kind          | 1 BEGIN, 2 DATA, 3 END                     |
| 6      | 1       | Payload size  | 0–236 byte                                 |
| 7      | 1       | First record  | Offset đầu record hoặc 0xFF                |
| 8      | 2       | Physical page | Chỉ số page vật lý                         |
| 10     | 2       | Session ID    | Chỉ số page BEGIN                          |
| 12     | 4       | Uptime        | ms modulo 2³²                              |
| 16     | 4       | CRC           | CRC-32/ISO-HDLC của 16 byte đầu và payload |
| 20     | 0–236   | Payload       | Theo loại page                             |

Tất cả số nguyên dùng little-endian. BEGIN và END có payload theo v1,
First record bằng 0xFF. DATA chứa luồng record liên tục, mỗi record gồm
type DRT v1 (uint8), độ dài payload (uint8) và payload DRT v1 tương ứng.
Record dài tối đa 236 byte, có thể chia qua page, kể cả giữa hai byte header. First record
chỉ offset đầu record mới đầu tiên, nhỏ hơn Payload size; nếu page chỉ
chứa phần nối tiếp, dùng 0xFF. Padding ngoài payload là 0xFF.
CONFIG vẫn là record đầu tiên của phiên. CRC cấp page bảo vệ cả header
record lẫn dữ liệu; RTT tiếp tục sử dụng CRC từng frame DRT.

Writer ghi đủ 236 byte khi có dữ liệu, flush page dở khi dừng hoặc sau
100 ms. Dành page END và chỉ bắt đầu record khi còn đủ dung lượng DATA
để ghi trọn record. END đếm record đã ghi đầy đủ và record bị bỏ.
Record chia page chỉ tính đã ghi khi page chứa byte cuối đã được xác nhận.

Decoder xác minh envelope và CRC trước khi nối dữ liệu. Khi thiếu page,
CRC sai hoặc không cùng session/version, bỏ record dở. Bỏ phần nối tiếp
không có đầu record và đồng bộ tại First record hợp lệ kế tiếp. Record
dở cuối phiên tính vào invalid_telemetry. Sequence và timestamp từng
luồng vẫn giữ nguyên. Marker DRM1 và giao thức DRE v1 dùng chung. Fixture kiểm tra header record
bị chia qua page tại [journal_v2_split.hex](fixtures/journal_v2_split.hex).

## Ghi trong chế độ bay

Firmware hỗ trợ ghi SPI flash cả khi
`DRONE_ENABLE_RTT` tắt. Trong `RUNTIME_FLIGHT`, SD MIDDLE mở phiên sau
khi quét và xác minh BEGIN. Rời RECORD thì ngừng nhận frame mới, xả FIFO
RAM rồi ghi END. Khi mất RC, logger giữ yêu cầu ghi hợp lệ gần nhất.

Đầu mỗi phiên, logger lưu record cấu hình type 10 với ID yêu cầu bằng 0,
rồi ghi IMU raw gộp, RC gọn, rate, attitude control và điện áp pin.
Attitude control ghi [type 15](telemetry.md#attitude-control-trên-flash-v1-type-15)
thay cho type 12. Type 7 vẫn dùng khi tuổi quaternion vượt 32.767 µs.
Các record IMU đủ tám mẫu, attitude control type 15 và RC type 8 lần lượt
dài 131, 44 và 23 byte trong journal v2. Firmware chỉ gửi bản tin Mahony
riêng (type 6) qua RTT live.
VBAT dùng [DRT! type 13](telemetry.md#điện-áp-pin-rtt-v1-type-13) với timestamp
ADC và điện áp đã lọc. Logger chọn tối đa một mẫu mỗi 200 ms (5 Hz),
tương đương 40 B/s trước overhead trang của v2. IMU raw
type 9 giữ tất cả mẫu đọc thành công ở ODR 800 Hz, tối đa tám mẫu mỗi
frame. Nhóm đang dở được tách theo ranh giới phiên để giữ mẫu đầu và cuối
đúng phiên. RTT live tiếp tục dùng lịch phát hiện có và thống kê RTT vẫn
đi riêng qua RTT.

Rate dùng [type 14](telemetry.md#rate-pid-gộp-v1-type-14)
ở từng bước PID hợp lệ (danh định 400 Hz). Mỗi nhóm tối đa bốn mẫu.
Firmware đóng nhóm đang dở khi reset PID, khi chênh lệch timestamp
khác `dt_us` của mẫu mới hoặc khi dừng ghi. Trong thời gian PID chưa có
kết quả hợp lệ, flash không ghi mẫu Rate. RTT live cũng dùng type 14 ở cùng nhịp PID.

Bộ đếm trong END tính theo record lưu trên flash. Số record đã ghi bao gồm CONFIG.
Số record bỏ gồm các record không vừa FIFO và các record còn trong FIFO hoặc
batch IMU và Rate khi hết chỗ ghi DATA. Dùng sequence trong type 9 và
type 14 để đếm mẫu mất giữa các nhóm đã lưu của từng luồng.

## Xuất ảnh flash qua RTT v1

Trong chế độ FLASH_EXPORT, host gửi ASCII `EXPORT` nối với đúng 8 chữ
số hex thường của ID yêu cầu trên RTT down-channel 0. Ví dụ
`EXPORT0000002a`. Firmware trả các bản tin dưới đây trên RTT DATA.
Mỗi lệnh `EXPORT` mới bắt đầu đọc từ trang 0. Bản tin còn tồn trong
buffer của yêu cầu trước được nhận diện bằng ID.

| Offset | Số byte | Trường                                |
| ------ | ------- | ------------------------------------- |
| 0      | 4       | Magic ASCII `DRE!`                    |
| 4      | 1       | Version `1`                           |
| 5      | 1       | Loại bản tin                          |
| 6      | 2       | Độ dài payload                        |
| 8      | 4       | ID yêu cầu                            |
| 12     | 4       | Chỉ số trang hoặc mốc kết thúc        |
| 16     | N       | Payload                               |
| 16+N   | 4       | CRC-32/ISO-HDLC của header và payload |

Số nhiều byte dùng little-endian. Payload theo loại bản tin:

- `1 BEGIN` có chỉ số 0 và hai `uint32` lần lượt là kích thước trang và
  tổng số trang.
- `2 PAGE` chứa 256 byte nguyên bản tại chỉ số trang. Trang toàn
  `0xFF` được lược khỏi luồng. Các trang không trống, kể cả trang có dữ
  liệu cũ hoặc CRC journal sai, được giữ nguyên và gửi theo thứ tự tăng
  khi xuất toàn chip. Lệnh xuất theo phiên chỉ gửi trang journal hợp lệ
  của phiên được chọn.
- `3 END` dùng tổng số trang của chip làm chỉ số. Ba `uint32` lần lượt
  là số trang đã gửi, số trang đã gửi có envelope journal không hợp lệ
  và CRC-32/ISO-HDLC của luồng trang. Đầu vào CRC là chuỗi nối
  `uint32 page_index` với 256 byte dữ liệu cho từng trang đã gửi.
- `4 ERROR` báo chỉ số trang đang xử lý và một `uint32` mã lỗi BSP.
  Sau lỗi, có thể gửi yêu cầu mới. Lỗi BSP bị khóa cần reset board.
- `5 ERASE_STATUS` dùng tổng số trang làm chỉ số và chứa một `uint32`
  trạng thái xóa. Giá trị `0` báo đã nhận yêu cầu, `1` báo đã xác minh
  toàn chip là `0xFF`, và `2` báo lỗi xóa hoặc xác minh.
- `7 BITMAP` dùng địa chỉ đầu của nhóm 2.048 trang làm chỉ số và chứa
  256 byte, mỗi bit theo thứ tự từ thấp đến cao ứng với một trang.
  Bit 1 đánh dấu trang được gửi. Firmware gửi bitmap cho mọi nhóm trước
  `END` với `EXPORT`, `EXSESS`, `EXPREV` và `EXRANG`. Nhóm nằm ngoài
  phạm vi xuất có bitmap toàn bit 0. CRC của luồng trang chỉ tính bản tin
  `PAGE`.

Host chỉ xác nhận bản xuất khi nhận `END` đúng ID, đúng số trang và CRC.
Các khoảng chỉ số bị lược được điền lại bằng `0xFF` để tái tạo ảnh toàn
chip. Trong ảnh, CSV được trích từ các trang hợp lệ có `BEGIN` tương ứng.

Nếu `END` hợp lệ và thiếu trang, host dùng bitmap để tìm lại các địa chỉ.
Lệnh `EXMISS` nối ID yêu cầu gửi lại, ID lượt xuất gốc, địa chỉ đầu nhóm
256 trang (mỗi trường đúng 8 chữ số hex thường), rồi 32 byte mặt nạ được
mã hóa bằng 64 chữ số hex thường. Bit thấp nhất của byte đầu ứng với
trang đầu nhóm. Ví dụ, mặt nạ bắt đầu bằng `04` rồi 31 byte 0 yêu cầu
trang có địa chỉ đầu nhóm cộng 2. Board chỉ nhận lệnh theo ID của lượt
xuất toàn chip hoặc theo phiên đã hoàn tất gần nhất. Board gửi `BEGIN`,
các `PAGE` được yêu cầu có dữ liệu thuộc phạm vi xuất gốc, rồi `END`
mang ID gửi lại.

Nếu mất một phần bitmap, host có thể yêu cầu các địa chỉ chưa nhận trong
phần đó. Với firmware cũ thiếu bitmap hoặc khi chưa có `END` gốc, host
có thể thử lại lệnh xuất gốc. Sau khi ghép, host xác minh số trang và CRC tổng
theo `END` gốc.

Sau khi lưu và kiểm tra ảnh trên đĩa, host có thể gửi ASCII `ERASE!` nối
với đúng 8 chữ số hex thường của ID `EXPORT` gốc. Ví dụ
`ERASE!0000002a`. Firmware chỉ nhận lệnh khi lượt xuất tương ứng vừa hoàn
tất trong lần boot hiện tại. Các lệnh đến trong lúc xóa bị bỏ qua. Board
trả `ERASE_STATUS` với cùng ID khi nhận lệnh và sau khi xóa, đọc xác minh
toàn bộ chip. Sau khi board nhận lệnh, quá trình vẫn tiếp tục nếu RTT ngắt.
