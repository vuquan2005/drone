# Công cụ RTT

Viewer nhận log và telemetry theo đường firmware → RTT RAM → OpenOCD/SWD →
TCP. Cần Python 3.10+, uv, OpenOCD và các dependency GUI. Chạy từ gốc repo:

```sh
uv sync --locked --group rtt
make telemetry
```

Cách nạp firmware và chạy OpenOCD xem [debug](../../firmware/drone/DEBUG.md#dùng-từ-máy-tính).
Launch VS Code **Drone: OpenOCD + RTT** tự mở viewer; nhấn Continue tại
`app_process` để nhận dữ liệu. Viewer chờ và tự nối lại nếu RTT chưa sẵn sàng.
LOG channel 0 mặc định dùng TCP 9090, DATA channel 1 dùng 9091. Có thể đổi:

```sh
make telemetry TELEMETRY_ARGS="--host 127.0.0.1 --log-port 9090 --data-port 9091"
```

Đọc byte thô không cần dependency GUI:

```sh
uv run tools/rtt/capture_raw.py --port 9091 > /tmp/imu.bin
uv run tools/rtt/capture_raw.py --port 9090 > /tmp/drone-rtt.log
```

## Xuất telemetry đã ghi trong flash

Cắm ST-LINK qua SWD và dừng phiên debug đang dùng cùng ST-LINK.
Tắt tay điều khiển rồi reset board để firmware Debug hoặc Release chờ RC.
Bấm **Flash Export…** trong cửa sổ `make telemetry` để mở GUI xuất flash.
Cũng có thể mở trực tiếp từ gốc repo:

```sh
make telemetry-export
```

Sau khi xuất xong, đóng OpenOCD, gạt SB và SD xuống LOW rồi reset để trở
lại chế độ bay. Thao tác xóa telemetry trong Viewer tác động lên chip
ngoài W25Q128FV.

Bấm **Start OpenOCD**. Viewer gửi lệnh lấy danh sách phiên qua RTT.
Nếu board còn chờ RC, lệnh này chọn chế độ xuất và firmware giữ PWM tắt.
Viewer xác nhận kết nối xuất qua phản hồi có ID khớp với yêu cầu.
Nếu receiver vẫn gửi RC hợp lệ, có thể vào chế độ xuất bằng cách đặt
SD HIGH, SB LOW hoặc MIDDLE rồi reset với tay điều khiển đang kết nối.
Danh sách hiển thị ID, số trang và trạng thái của từng phiên. Dùng **Scan sessions** để
làm mới, rồi chọn phiên và bấm **Export selected** để tải khoảng trang của phiên
đó. Viewer lưu CSV, thông tin phiên và ảnh `session.bin`.
Dùng **Export flash** khi cần sao lưu toàn chip vào `flash.bin` trước khi xóa.

Cửa sổ quản lý OpenOCD với
GDB ở `127.0.0.1:3333` và RTT ở cổng 9092/9093. Khi cần kết nối GDB,
dùng `target extended-remote :3333` và cho CPU chạy trước khi export.
**Stop OpenOCD** hoặc đóng cửa sổ sẽ dừng server đã mở từ công cụ.
Có thể chọn executable và cổng bằng
`FLASH_EXPORT_ARGS="--openocd /đường/dẫn --gdb-port 0"`, trong đó `0`
tắt GDB. Dùng `--log-port` và `--data-port` để đổi cổng RTT của công cụ.

Mỗi lượt xuất được lưu vào `experiments/raw/export/flash_export_<thời điểm>`.
Đổi thư mục xuất bằng `make telemetry-export FLASH_EXPORT_ARGS="--export-dir /đường/dẫn"`.

Trong lúc xuất, cửa sổ hiển thị lượt thử, lúc nhận `BEGIN` và số trang
khác `0xFF` đã nhận. **STM32 log (RTT 0)** hiển thị mode, số trang chip đã
quét và kết quả phía board khi firmware bật log mức INFO. Hai bộ đếm
có thể khác nhau vì trang trống được lược khỏi kênh DATA. Nếu hết 15 giây
chưa nhận `BEGIN` đúng ID, thiếu trang hoặc CRC sai, cửa sổ thử lại tối đa
năm lượt tính cả lượt đầu.
Khi firmware gửi bitmap cho lần xuất toàn chip hoặc một phiên, Viewer yêu cầu
gửi lại chỉ các trang còn thiếu sau khi nhận END. Nếu mất một phần bitmap,
Viewer yêu cầu các địa chỉ chưa nhận trong phần đó. Firmware cũ hoặc
lượt chưa nhận END cần thử lại phạm vi xuất ban đầu. Các trang qua
kiểm tra CRC được ghép theo địa chỉ. Ảnh chỉ hoàn tất khi đủ số trang
và khớp CRC của board. **Cancel export** dừng truyền về máy.
Board ghi `export_end` khi đã đưa gói cuối vào bộ đệm RTT. Viewer báo
`Flash saved` khi đã nhận đủ dữ liệu, kiểm tra CRC và lưu ảnh.

`flash.bin` là ảnh 16 MiB của chip, giữ cả dữ liệu cũ ở các trang journal
không nhận diện được. Công cụ đọc cả journal v1 và v2 trong cùng ảnh;
cập nhật công cụ cùng firmware ghi v2 để xuất đầy đủ CSV. `export.json` tóm tắt kết quả và `export.log` ghi
thời điểm, số trang, lỗi CRC và kết quả từng lần đọc. Tab **Export / erase log**
hiển thị nội dung file trong lúc chạy. Khi hoàn tất, danh sách hiển thị tổng
số session, số session gián đoạn và trạng thái từng session. Chọn một mục rồi
bấm **Open session** để mở dữ liệu đã lưu trong Viewer offline. Lượt xuất
chưa xác minh giữ `flash.bin.part` và ghi nguyên nhân vào `export.log`.

Khi Viewer đã kết nối với board ở chế độ export, bấm **Erase flash** và
xác nhận để xóa toàn bộ telemetry trên W25Q128FV. Có thể xóa ngay mà không
cần xuất dữ liệu trước. Nếu vừa **Export flash** thành công, Viewer kiểm tra
lại kích thước và CRC của `flash.bin` rồi gửi lệnh theo ID của lượt xuất.
Để xóa trực tiếp, board cần firmware có hỗ trợ lệnh này.
Giữ board ở chế độ export cho đến khi Viewer báo đã xóa và xác minh.
`export.log` ghi thời điểm gửi lệnh, xác nhận của board và kết quả theo ID
yêu cầu. Nếu kết quả chưa được xác nhận, kiểm tra tab **STM32 log (RTT 0)**.
Sau khi xóa và xác minh toàn chip, firmware ghi mốc `EMPTY` trong sector cuối
để Flight có thể bỏ lượt quét toàn chip ngay sau erase. Vì vậy, một bản export
ngay sau erase có thể chứa trang mốc và vẫn có 0 phiên.

Có thể dùng CLI sau khi board đã vào FLASH_EXPORT bằng SD HIGH hoặc
qua Viewer. Nếu dùng Viewer để chọn chế độ, dừng OpenOCD trong Viewer trước
khi mở phiên OpenOCD riêng và giữ board chạy. Mở OpenOCD
với [cấu hình RTT độc lập](../../firmware/drone/DEBUG.md#dùng-từ-máy-tính),
giữ cổng 9090/9091 dành cho CLI và chạy từ gốc repo:

```sh
python3 tools/rtt/flash_export.py
```

CLI dùng cùng thư mục mặc định với viewer. Để lưu vào nơi khác, truyền
đường dẫn tới thư mục mới. Có thể thay số lần đọc tối đa bằng
`--attempts` và cấu hình kết nối qua `--host`, `--control-port` và
`--data-port`.

Chế độ FLASH_EXPORT hỗ trợ xuất trực tiếp theo ID phiên (số trang `BEGIN`) hoặc
xuất phiên liền trước một ID đã biết. CLI tạo `session.bin` theo địa chỉ
flash gốc cùng CSV và `session.json` của phiên đã chọn.

```sh
python3 tools/rtt/flash_export.py --session 180
python3 tools/rtt/flash_export.py --previous 180
```

Nếu một phiên thiếu `END`, firmware dò đến khi gặp một phiên khác hoặc
chạm cuối flash. Lệnh xóa chip yêu cầu một lượt export toàn flash.

## Xem và ghi dữ liệu

Chạy `make telemetry` để xem và ghi telemetry live. Thư mục ghi được chọn
trong **Recording options → Save folder**, mặc định là
`experiments/raw/telemetry`.

Viewer hiển thị log có filter, IMU, receiver và rate/mixer. IMU hiển thị
m/s² và rad/s trong hệ thân FRD. Tab **Receiver · RC** gộp roll, pitch và
yaw trên một đồ thị raw CRSF, với mức ga ở đồ thị bên dưới. SA–SD dùng
chung một đồ thị, mỗi công tắc có một hàng và một màu riêng. Nét bậc
thang biểu diễn trạng thái LOW/MIDDLE/HIGH. Viewer lấy
trạng thái từ cờ của bản ghi compact hoặc suy ra từ kênh raw của bản ghi
RC cũ, đồng thời hiển thị các giá trị CH5–CH16 cho bản ghi cũ. Các đường
dùng chung thời gian kể từ mẫu RC đầu phiên và ngắt khi thiếu snapshot
hoặc mất kết nối RC. `connected` phản ánh tuổi frame RC
hợp lệ, còn `telemetry stale`
chỉ báo snapshot cũ hoặc TCP DATA ngắt. Chế độ **Rate · FRD** trong
**Control Response** nhận [Rate type 14](../../protocol/telemetry.md#rate-pid-gộp-v1-type-14)
qua RTT live ở nhịp PID danh định 400 Hz, tối đa bốn mẫu mỗi frame.
Khi ghi live hoặc xuất flash, mỗi bước PID hợp lệ chiếm một dòng CSV.
Ba cột cuối của
`rate_*.csv` là `i_roll`, `i_pitch`, `i_yaw`, lưu đóng góp I chuẩn hóa
sau anti-windup. Viewer vẫn vẽ các trường chung. Dùng viewer và công cụ
xuất mới với firmware gửi type 14. Phiên cũ và firmware cũ dùng type 5
hoặc 11 vẫn giữ nguyên các cột CSV cũ.

Tab **Attitude** hiển thị mô hình quadrotor với ba trục thân và ba đồ thị riêng
cho roll, pitch và yaw tương đối từ quaternion Mahony (tối đa 20 Hz).
Ba đồ thị Attitude dùng chung trục thời gian và đánh dấu cùng mẫu khi
kéo thanh xem lại. Bản ghi
`attitude_*.csv` lưu quaternion gốc để xem lại. **Diagnostics** hiển thị counter host, MCU
và lỗi ghi; tốc độ nhận host không phải phép đo chính xác tần số lấy mẫu.

Trong **Control Response**, chọn **Attitude Control** để xem góc đặt và
góc ước lượng roll/pitch, sai số nghiêng X/Y trong hệ thân và tốc độ góc
lệnh trước giới hạn rate. Với SC
MIDDLE/HIGH, firmware thử gửi một bản tin cho mỗi lần tính vòng attitude
(danh định 100 Hz). Đồ thị dùng thời gian MCU, ngắt nét khi thiếu số thứ tự
hoặc khoảng cách giữa hai bản tin vượt 50 ms. Bản ghi `attitude_control_*.csv` hỗ trợ xem
lại trong viewer. Khi xuất flash [type 15](../../protocol/telemetry.md#attitude-control-trên-flash-v1-type-15),
công cụ tính lại hai cột `rate_request_x_radps` và `rate_request_y_radps`
từ tilt error và Kp của phiên. Dùng công cụ xuất mới cho firmware này.

Chế độ **Overview** trong **Control Response** đặt góc đặt và góc ước
lượng roll/pitch, tốc độ góc yêu cầu từ vòng ngoài, setpoint và gyro của
vòng rate, cùng lệnh lực
đẩy M1–M4 và mức ga trên một trục thời gian. Xem sai số nghiêng trong
**Attitude Control**, đầu ra PID và phần dư phân bổ trong **Rate · FRD**.
Nhãn thời gian nằm dưới hàng cuối. Các ô góc roll/pitch dùng chung chú
giải, và các ô tốc độ góc cũng dùng chung chú giải. Tín hiệu đặt và tốc
độ góc yêu cầu được vẽ theo bậc thang, dừng nét ở khoảng thiếu dữ liệu.
Di chuột trên một đồ thị để đánh dấu cùng thời điểm trên toàn bộ tab.
Cuộn hoặc kéo trong vùng đồ thị để chỉnh trục thời gian của cả tab. Thao
tác trực tiếp trên trục tung chỉ chỉnh trục đó. **Fit data** đưa các trục
về khung dữ liệu đang hiển thị. Khi xem live, chỉnh trục thời gian sẽ giữ
nguyên dữ liệu trên màn hình để xem kỹ. Bật **Follow live** để trở lại 10
giây gần nhất. Trạng thái ở đầu tab báo riêng khi một trong hai luồng
thiếu dữ liệu hoặc đã cũ. Để tạo PDF từ dữ liệu đã ghi, dùng
[CLI vẽ một phiên](../README.md#vẽ-một-phiên-dữ-liệu) và chọn segment,
khoảng thời gian cùng nhóm tín hiệu cần vẽ.

Các ô **Mixer thrust** và **Motor thrust command** vẽ **Throttle input**
bằng nét đứt trên cùng thang 0–1 với M1–M4. Với STM32, mức ga là vị trí
CH3 quy đổi từ 172–1811 và căn theo đồng hồ MCU. Với MuJoCo, viewer dùng
cột `throttle` của phiên đã ghi. Đường ga ngắt khi mất kết nối RC, thiếu
snapshot RC hoặc phiên MuJoCo ghi sự kiện dừng.

Mở **Recording options**, chọn thư mục và **Start recording**; có thể bật
**Save raw hex**. Hoặc chạy:

```sh
make telemetry TELEMETRY_ARGS="--record --raw"
make telemetry TELEMETRY_ARGS="--record --output-dir /tmp/drone-sessions"
```

Mặc định mỗi phiên được lưu riêng trong `experiments/raw/telemetry/` (Git
ignore), gồm `imu_raw_*.csv`, `receiver_compact_*.csv` (RC mới), `rc_*.csv` (RC cũ),
`rate_*.csv`, `rtt_stats_*.csv`,
`attitude_*.csv`, `attitude_control_*.csv`, `events_*.log` và `data_*.hex` nếu bật
raw. Viewer đọc cả type 4 và type 9. IMU CSV giữ một dòng mỗi mẫu, gồm
counts gốc, timestamp, range, ODR và mã ánh xạ trục. Với type 9, viewer điền
cấu hình cố định theo đặc tả. Raw hex giữ byte DATA trước decode. Log được ghi kể cả
khi bị filter trên UI. Queue ghi đầy hoặc lỗi ghi có thể làm phiên thiếu dữ
liệu; kiểm tra writer drops và trạng thái recording trước khi phân tích.

Tab **Configuration** hiển thị cấu hình IMU và các vòng điều khiển. Viewer
yêu cầu snapshot qua cổng LOG khi hai kết nối RTT sẵn sàng. Firmware trả
snapshot qua cổng DATA. Viewer lưu một dòng mỗi segment trong `config.jsonl`
khi bật recording, kể cả khi snapshot đã đến trước lúc bấm ghi. Dùng trường
`segment` để ghép với CSV và `config_sha256` để đối chiếu giữa các phiên.
Từ CONFIG v2, `gyro_lpf_hz` và `accel_lpf_hz` là tần số cắt của bộ lọc
phần mềm. Nhóm `mahony` có thêm `recovery_kp_per_s`,
`recovery_gyro_limit_radps` và `recovery_quiet_us`. Bản ghi v1 thiếu
năm trường này. Dùng viewer đã hỗ trợ v2 khi đọc firmware mới.
Nếu phiên thiếu snapshot, tab này sẽ báo thiếu cấu hình khi mở lại.

Chọn **Open session…** và thư mục phiên để xem dữ liệu đã lưu, **Segment** để
chọn đoạn, hoặc **Return to live** để nối lại. Viewer không sửa file nguồn;
không mở phiên khi đang ghi. Log hiển thị tối đa 2000 dòng cuối và không đồng
bộ theo segment. File chỉ có log chưa được hỗ trợ.

**Rate · FRD** và **Attitude Control** dùng cùng mốc thời gian MCU trong
mỗi segment khi xem live và khi mở bản ghi. Rate đặt mẫu tại thời điểm gyro
(`t_sample_us`), còn Attitude Control đặt mẫu tại thời điểm tính vòng ngoài
(`t_control_us`). Mốc 0 lấy từ timestamp hợp lệ đầu tiên theo thứ tự đọc,
nên có thể khác giữa live và bản ghi. Hiệu thời gian giữa các mẫu được giữ
theo đồng hồ MCU, kể cả lúc bộ đếm 32 bit quay vòng. Phép ghép mốc hai luồng
giả định hai mẫu đầu cách nhau dưới 2³¹ µs (khoảng 35 phút 47 giây). Các
tab còn lại dùng mốc riêng.

### Điện áp pin

Nhãn **Battery** ở thanh trạng thái hiển thị điện áp trung bình từ frame
type 13 trên DATA (RTT CH1, mặc định TCP 9091). Nhãn thêm `stale` nếu DATA
ngắt hoặc không nhận mẫu mới trong 0,5 giây. Cần bật RTT telemetry trong
firmware. Mức log text CH0 có thể tắt.

Tab **Battery** vẽ điện áp đã lọc theo thời gian MCU tính từ mẫu pin đầu
tiên của segment. Khi xem live, đồ thị cuộn theo 10 giây gần nhất. Khi mở
phiên live đã lưu hoặc phiên xuất từ flash, đồ thị hiển thị toàn bộ segment
đang chọn và hỗ trợ phóng to. Đồ thị ngắt nét nếu hai mẫu liên tiếp cách
nhau hơn 250 ms.

Khi ghi phiên live hoặc xuất phiên flash, công cụ lưu `battery_*.csv` với
các cột `segment,sample_ms,mv`. `mv` là điện áp đã lọc. Dùng `sample_ms` để
ghép với log lực đẩy cùng mốc. RTT live chạy danh định 100 Hz, còn flash lưu
tối đa 5 Hz.
Khi mở phiên đã lưu, nhãn hiển thị giá trị cuối của segment được chọn.
Phiên cũ dùng CH0 vẫn giữ các dòng `vbat` trong `events_*.log`.
[Đặc tả frame điện áp pin](../../protocol/telemetry.md#điện-áp-pin-rtt-v1-type-13)

## Diễn giải dữ liệu

Segment tăng khi DATA nối lại hoặc nghi reset; không so gap qua ranh giới này.
Thiếu boot ID nên không phải mọi reset đều được phát hiện. Trong cùng segment,
hiệu `t_read_us` modulo 2^32 giữa sequence liên tiếp cho biết khoảng cách đọc
MCU, không trực tiếp đo jitter lấy mẫu cảm biến. Tách gap khỏi thống kê và
đối chiếu `imu_tx_full` cùng writer drops. Với type 9, mỗi lần RTT bỏ một
frame có thể làm thiếu tối đa 8 mẫu. Chi tiết frame, đơn vị, ánh xạ trục
và counter nằm trong [đặc tả telemetry](../../protocol/telemetry.md).

Viewer không hỗ trợ telemetry IMU type 1 hoặc CSV `IMU1` cũ; dùng phiên bản
công cụ trước đó nếu cần xem lại. Type chưa hỗ trợ được đếm là unknown.

## Kiểm thử

Parser và writer không cần Qt/board; test GUI dùng TCP localhost giả lập:

```sh
uv run python -m unittest discover -s tools/tests -p test_rtt_records.py -v
uv run python -m unittest discover -s tools/tests -p test_rtt_telemetry.py -v
uv run python -m unittest discover -s tools/tests -p test_rtt_session_writer.py -v
QT_QPA_PLATFORM=offscreen uv run --group rtt python -m unittest discover -s tools/tests -p test_rtt_view.py -v
```
