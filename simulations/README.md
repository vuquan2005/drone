# Mô phỏng F450 với MuJoCo

Từ gốc repository, dùng `uv` với Python 3.10 trở lên để mở mô hình F450 trong
MuJoCo Viewer trên máy có môi trường đồ họa.

```sh
uv sync --locked --group simulation --inexact
uv run --locked --group simulation python simulations/mujoco/view_f450.py
```

Viewer mở ở trạng thái tạm dừng. Nhấn **P** để chạy hoặc tạm dừng và **R** để
đưa mô hình về tư thế ban đầu. Cả viewer độc lập và `make sim` mở bằng
**F450 tracking**. Camera nhìn chếch xuống từ phía sau, di chuyển và xoay
cùng drone. Chọn **F450 top** để xem từ trên với đầu drone ở phía trên
màn hình, hoặc **Free** để quan sát độ nghiêng của thân so với sàn.

Góc trên bên phải hiển thị thời gian mô phỏng, vị trí và vận tốc XYZ trong
hệ thế giới, tốc độ, góc roll/pitch/yaw, tốc độ góc theo trục thân FLU và số
điểm tiếp xúc. Bảng dùng trạng thái thật của mô hình và có trong cả viewer
độc lập lẫn `make sim`. Để đặt cỡ chữ của viewer và bảng về **100%**, chọn
**Option → Font → 100%**.

- **Hướng trục FLU.** Đỏ là +X hướng về trước, xanh lá là +Y sang trái, xanh
  dương là +Z hướng lên. Xem góc xiên để phân biệt trục Z với hai trục còn lại.
- **Thứ tự motor.** Chọn **Rendering → Label → Site** để hiện tên các điểm.
  Nhìn từ trên, M1 ở trước phải, M2 sau phải, M3 sau trái và M4 trước trái.
- **Nhóm hiển thị.** Trong **Group enable**, **Geom 1** là khung, motor và
  đĩa cánh. **Geom 3** là hình va chạm của thân, tay và đĩa cánh.
  **Geom 0** là sàn, **Site 0** là điểm motor và **Site 1** là dấu trục.
- **Va chạm.** Bật **Contact Point** trong **Rendering** và cho mô phỏng chạy
  để xem điểm tiếp xúc khi drone rơi xuống sàn. Bật/tắt nhóm chỉ đổi hiển thị.

Xem [thông số mô hình F450](mujoco/models/f450-parameters.md) để đối chiếu
các giá trị MJCF, nguồn dữ liệu và giả định.

## Ví dụ gọi bộ điều khiển từ Python

Ví dụ build cùng mã C trong `firmware/drone/Control/` thành thư viện dùng
chung, rồi truyền mẫu IMU giả lập ở 800 Hz và in bốn lệnh lực đẩy ở dạng Q15.

Chạy từ gốc repository bằng CMake, trình biên dịch C và Python 3.10 trở lên.
Thư viện dùng lại giữa các lần chạy tại `build/controller_bridge/`. Dữ liệu
đo lưu trong `experiments/raw/mujoco/`. Git bỏ qua cả hai thư mục.

```sh
cmake -S simulations/controller_bridge -B build/controller_bridge
cmake --build build/controller_bridge
python3 simulations/controller_bridge/example.py build/controller_bridge/libdrone_control.so
```

`push_imu()` nhận gyro theo rad/s và gia tốc theo m/s² trong hệ thân FRD.
Timestamp của mẫu và thời gian truyền vào `step()` dùng cùng đồng hồ µs.
`get_motors()` trả bốn giá trị theo thứ tự M1–M4. Chia từng giá trị cho
32768 để nhận lực đẩy chuẩn hóa.

## Chạy vòng kín thử nghiệm và ghi CSV

Từ gốc repository, chạy kịch bản bước roll với cửa sổ 2,5 s để quan sát
đáp ứng trước khi mô hình chạm sàn.

```sh
make sim HEADLESS=1 REPLAY=path/to/roll-step.csv
```

`make sim` build thư viện và tự in đường dẫn phiên trong
`experiments/raw/mujoco/`, nơi lưu `telemetry.csv` và `telemetry.json`.
Bỏ `HEADLESS=1` để mở cửa sổ MuJoCo. Nhấn **P** để chạy hoặc tạm dừng,
**R** để reset và tạm dừng. Cột `segment` tăng sau mỗi lần reset vì
`t_sim_us` bắt đầu lại từ 0.

Kịch bản dùng các cột `t_sim_us,enable,throttle,roll_radps,pitch_radps,yaw_radps`.
Timestamp phải tăng nghiêm ngặt và `enable` là 0 hoặc 1. Mỗi hàng có hiệu lực
từ chu kỳ đọc lệnh đầu tiên tại hoặc sau timestamp, rồi giữ đến hàng kế tiếp
hoặc hết thời lượng. Trước hàng đầu tiên, đầu ra được tắt.

### Gửi lệnh qua UDP

Ở terminal thứ nhất, chạy runner nhận lệnh tại `127.0.0.1:9000`.

```sh
make sim
```

Nhấn **P** trong viewer để bắt đầu. Từ gốc repository ở terminal thứ hai,
gửi lệnh cố định trong hai giây. Nếu đổi cổng, dùng cùng giá trị `--port`
cho runner và sender. Với Make, truyền tùy chọn runner qua
`SIM_ARGS`, ví dụ `make sim SIM_ARGS="--port 9001 --log-state"`.

```sh
uv run --locked --group simulation python -m simulations.mujoco.send_command \
  --throttle 0.43 --rates 0.3 0 0 --duration 2
```

Tiến trình khác có thể gửi cùng định dạng JSON qua UDP.

```json
{ "enable": true, "throttle": 0.43, "rate_radps": [0.3, 0, 0] }
```

Throttle nằm trong [0, 1]. Ba tốc độ góc lần lượt là roll, pitch, yaw trong
hệ FRD và nằm trong ±1,5 rad/s. Gửi định kỳ khoảng 50 Hz. Runner ngắt lực đẩy
khi nhận `enable=false`, quá 250 ms kể từ gói hợp lệ cuối hoặc khi pause/reset.
Dùng một sender tại một thời điểm.

Chế độ gửi lệnh cố định của sender dùng được trên Linux và Windows.
Tùy chọn `--joystick` đọc thiết bị joydev của Linux. Trên Windows, dùng
hai cần ảo bên dưới để điều khiển tương tác.

Với joystick Linux có thiết bị `/dev/input/js0`, chạy sender như sau. Chỉnh
chỉ số các trục roll, pitch, yaw, trục throttle và nút theo thiết bị thực tế.
Dùng `--invert` để đảo chiều và `--deadzone` để đặt vùng chết cho các trục
tốc độ góc. Giữ nút enable để gửi lệnh điều khiển.

```sh
uv run --locked --group simulation python -m simulations.mujoco.send_command \
  --joystick /dev/input/js0 --axes 3 4 0 --throttle-axis 1 \
  --enable-button 0 --invert pitch throttle
```

### Hai cần ảo trên Linux và Windows

Mở runner ở chế độ UDP, rồi nhấn **P** trong MuJoCo. Trên Linux, dùng
`make sim` để mở runner và `make sim-joy` ở terminal thứ hai để mở hai cần ảo.
Cũng có thể mở cửa sổ hai cần trực tiếp bằng lệnh sau trên Linux hoặc Windows.
Python cần có Tkinter. Dùng `uv run --locked python -m tkinter` để kiểm tra.

```sh
uv run --locked python -m simulations.mujoco.virtual_joystick
```

Bấm **Output off** để bật đầu ra. Kéo cần trái để chỉnh ga và yaw, kéo cần
phải để chỉnh roll và pitch. Dùng phím mũi tên để chỉnh roll/pitch trong
khi kéo cần trái. Ga giữ nguyên khi thả chuột, còn roll, pitch và yaw về
giữa khi thả cần tương ứng. Bấm **Output on** hoặc chuyển sang cửa sổ khác
sẽ ngắt đầu ra và đưa ga về 0. Bấm **Rate/Attitude** để đổi chế độ.
Nếu runner dùng cổng khác, thêm `--port` với cùng số cổng khi mở hai cần.

Để chạy cả MuJoCo trên Windows, dùng PowerShell với CMake và Visual Studio
Build Tools có bộ công cụ C/C++. Các lệnh sau dùng generator Visual Studio
và build cấu hình Release.

```powershell
cmake -S simulations/controller_bridge -B build/controller_bridge
cmake --build build/controller_bridge --config Release
$session = "experiments/raw/mujoco/joy-$(Get-Date -Format yyyyMMdd-HHmmss)-$PID"
uv run --locked --group simulation python -m simulations.mujoco.run_f450 build/controller_bridge/Release/drone_control.dll --session-dir $session --duration-us 60000000
```

### Jumper T20 với EdgeTX

Với model [DA-Drone](../firmware/Jumper-T20/model04.yml), chọn **USB Joystick**
và chế độ **Classic** trên T20. Kiểm tra lệnh nhận được trên Linux bằng
`--preview` trước khi gửi vào MuJoCo.

```sh
uv run --locked --group simulation python -m simulations.mujoco.send_command \
  --joystick /dev/input/js0 --edgetx-t20 --preview
```

`--edgetx-t20` đọc CH1–CH4 theo thứ tự roll, pitch, throttle, yaw.
Sender gửi lệnh ngay khi nhận đủ CH1–CH4 và CH6, ở mọi vị trí của SA.
SC (CH6) chọn rate ở LOW và attitude
ở MID/HIGH, kể cả khi mô phỏng đang chạy. Chế độ này mặc định đảo riêng
pitch để khớp cách firmware chuyển lệnh sang FRD. Nếu cấu hình radio đã
đảo kênh khác với model mẫu, truyền `--invert` cùng danh sách trục cần
đảo. Truyền `--invert` với danh sách trống để bỏ đảo trục.

Preview hiện giá trị trục thô. Trục `5` là SC. Trong preview, kiểm tra throttle về gần 0 khi
hạ hết cần ga. Đẩy cần pitch về trước phải cho góc hoặc tốc độ pitch
âm. Gạt SC để kiểm tra `tilt_rad` xuất hiện trong attitude mode. Khi
đã kiểm tra xong, chạy lại lệnh trên bỏ `--preview` để gửi vào `make sim`.

### Điều khiển attitude

Thêm `--attitude` vào lệnh joystick ở trên để ánh xạ roll/pitch sang góc
đặt ±20°. Yaw vẫn là tốc độ góc và throttle vẫn do người gửi đặt. Để thử
một góc cố định, chạy `make sim`, nhấn **P**, rồi gửi lệnh từ terminal khác.

```sh
uv run --locked --group simulation python -m simulations.mujoco.send_command \
  --throttle 0.43 --tilt-deg 10 0 --duration 2
```

Gói UDP attitude thêm `"tilt_rad": [0.174533, 0]` và đặt hai phần tử
roll/pitch của `rate_radps` bằng 0. Góc và tốc độ góc theo hệ thân FRD.
Kịch bản attitude dùng góc theo radian.

```csv
t_sim_us,enable,throttle,roll_rad,pitch_rad,yaw_radps
0,1,0.43,0,0,0
800000,1,0.43,0.174533,0,0
```

Nếu cả hai ô góc trống, hàng dùng các cột tốc độ góc như kịch bản rate.
Vòng attitude chạy ở 100 Hz và cần ước lượng tư thế hợp lệ. Vì mô hình
khởi tạo ở độ cao 0,5 m, trong lúc rơi tự do bộ ước lượng có thể phải
chờ đến khi mô hình ổn định trên sàn để khởi tạo bằng gia tốc trọng trường.

### Đọc dữ liệu đáp ứng

Sao chép lệnh ở dòng `Open:` mà `make sim` in ra để mở phiên đã lưu.
Ví dụ, nếu đường dẫn phiên là `experiments/raw/mujoco/replay-20261208-183711-1234`:

```sh
make telemetry TELEMETRY_ARGS="--session experiments/raw/mujoco/replay-20261208-183711-1234"
```

Để mở lại một phiên cũ, chạy `make telemetry` rồi chọn **Open session…**
và thư mục phiên trong `experiments/raw/mujoco/`. Tab **Attitude Control**
hiển thị góc đặt, góc ước lượng, sai số nghiêng và tốc độ góc yêu cầu.
Tab **Control Response** đặt các tín hiệu này cạnh đáp ứng rate và lệnh motor
trên cùng trục thời gian mô phỏng. Phiên cũ chỉ có góc đặt trong các đồ thị
attitude. Với `--csv`, đặt tên file là `telemetry.csv`
nếu muốn mở thư mục chứa file bằng viewer.

`telemetry.csv` ghi nhiều loại sự kiện trên cùng đồng hồ `t_sim_us`.
Ô trống nghĩa là tín hiệu không có cập nhật ở dòng đó.

`true_q_flu_to_world_{w,x,y,z}` ghi quaternion thật của thân F450 trong
MuJoCo, cùng dòng và cùng `t_sim_us` với `tilt_q_{w,x,y,z}`. Quaternion
ước lượng biểu diễn thân FRD sang NED. Để so độ nghiêng, chiếu hướng xuống
của mỗi hệ thế giới về hệ thân rồi đổi vector MuJoCo từ FLU sang FRD.

| Dữ liệu                                                                              | Nhịp ghi                              |
| ------------------------------------------------------------------------------------ | ------------------------------------- |
| Nguồn lệnh, setpoint, tốc độ góc thật, gyro đã lọc, PID, residual và M1–M4 chuẩn hóa | Mỗi lần bộ điều khiển có đầu ra mới   |
| Góc đặt, quaternion ước lượng, sai số nghiêng và tốc độ góc yêu cầu                  | Mỗi mẫu vòng attitude hợp lệ (100 Hz) |
| Motor về 0 và lý do ngắt ở cột `event`                                               | Khi đầu ra đang được giữ bị ngắt      |
| Độ cao và số tiếp xúc                                                                | Cùng dòng PID nếu bật `--log-state`   |

Vật lý bước mỗi 250 µs. IMU mô phỏng vẫn cấp mẫu 800 Hz cho bộ điều khiển.
CSV ghi lần cập nhật PID, mẫu vòng attitude và sự kiện ngắt đầu ra. Nếu
chưa có lệnh hợp lệ thì file chỉ có tiêu đề. Runner gọi bridge mỗi 2.000 µs. Bridge dùng
timestamp IMU để quyết định lúc cập nhật PID, nên tần số đầu ra thực tế
thấp hơn nhịp gọi. `pid_sample_us` là timestamp mẫu đã dùng,
`pid_dt_us` là khoảng thời gian PID dùng để tính và `t_sim_us` trên cùng
dòng là thời điểm áp motor. Đồ thị rate trong viewer dùng `pid_sample_us`.
Các lần ngắt tạo khoảng ngắt trên đồ thị và xuất hiện trong log của viewer.

So sánh `setpoint_roll_radps` với `true_rate_roll_radps` (tốc độ góc
thật tại `t_sim_us`) để xem đáp ứng. `gyro_filtered_roll_radps` là phản hồi
mà PID dùng tại `pid_sample_us`. Cột `command_mode` cho biết chế độ và
`setpoint_roll_rad`, `setpoint_pitch_rad` ghi góc đặt trong attitude mode.
Dùng `height_m`
và `contacts` từ `--log-state` để nhận biết phần đáp ứng có tiếp xúc sàn.
`telemetry.json` ghi cấu hình chạy, điều kiện ban đầu và nội dung kịch bản
replay nếu có. Mô hình thử nghiệm dùng lực đẩy tỷ lệ tuyến tính
với Q15 và không có vòng giữ độ cao.

### Chạy đối chứng với F450 lệch trọng tâm và lực đẩy

Dùng cùng file replay cho hai lần chạy. Lần đối chứng dùng mô hình mặc
định. Lần thử sai lệch chọn `f450-asymmetric.xml`.

```sh
make sim HEADLESS=1 REPLAY=path/to/roll-step.csv SIM_ARGS="--log-state"
make sim HEADLESS=1 REPLAY=path/to/roll-step.csv SIM_ARGS="--log-state --model simulations/mujoco/models/f450-asymmetric.xml"
```

Viewer độc lập cũng nhận `--model`. Runner ghi tên MJCF, trọng tâm trong
hệ thân FLU và giới hạn lực đẩy theo thứ tự M1–M4 vào `telemetry.json`.

Dùng `--rate-kp ROLL PITCH YAW` để thay hệ số tỉ lệ vòng vận tốc góc theo
s/rad, hoặc `--attitude-kp KP` để thay hệ số vòng tư thế theo s⁻¹.
Xem [chỉ mục MuJoCo](../experiments/mujoco-index.md) để chạy lại các phép
thử cùng đầu vào của Chương 4.

### So sánh cấu hình Mahony trên cùng dữ liệu IMU

[Kịch bản pitch 25 giây](mujoco/replays/pitch-disturbance.csv) giữ pitch đặt
0° ở ga 80,66% từ giây 7 đến 12, rồi đổi pitch gần +20° → −20° → 0°.
Chạy một lần headless để lưu luồng gyro/accel FRD ở 800 Hz và tư thế thật,
sau đó phát lại cùng luồng IMU cho từng cấu hình Mahony.

```sh
cmake -S simulations/controller_bridge -B build/controller_bridge
cmake --build build/controller_bridge
uv run --locked --group simulation --group rtt python -m simulations.mujoco.compare_mahony \
  build/controller_bridge/libdrone_control.so build/mahony-comparison
```

Thư mục đầu ra phải chưa tồn tại. `imu.csv` và `telemetry.csv` lưu đầu vào
và tư thế tham chiếu. `config-*.csv` lưu góc thật, góc ước lượng và sai số
roll/pitch theo độ. `mahony-error.png` vẽ sai số theo thời gian mô phỏng.
Ba cấu hình mặc định là `0.25 0 0.10`, `1 0 0.10` và `2 0 0.05`. Mỗi bộ
gồm Kp (s⁻¹), Ki (s⁻²) và nửa độ rộng cửa sổ accel theo g.

Dùng `--input` để so cấu hình mới trên dữ liệu đã lưu. Mỗi `--config` thêm
một cấu hình vào lần so sánh.

```sh
uv run --locked --group simulation --group rtt python -m simulations.mujoco.compare_mahony \
  build/controller_bridge/libdrone_control.so build/mahony-retune \
  --input build/mahony-comparison --config 2 0 0.10 --config 2 0.005 0.05
```

Để thử với nhiễu đo được, truyền `--stationary-imu` là đường dẫn tới
`imu_raw_*.csv` của một đoạn đứng yên 800 Hz, có `config.jsonl` cùng thư
mục. Công cụ đổi raw counts sang FRD, áp dụng hiệu chuẩn và trừ trung bình
từng trục để loại trọng lực tĩnh và bias gyro còn dư khỏi chuỗi nhiễu.
Chuỗi giữ nguyên thứ tự mẫu và lặp lại nếu ngắn hơn replay. Mọi cấu hình
nhận cùng chuỗi `imu-noisy.csv`. Tùy chọn này áp dụng cho phép so sánh
Mahony sau khi thu dữ liệu mô phỏng.

```sh
imu=experiments/processed/telemetry-selection/lpf-offline/telemetry_20261203_133805/imu_raw_20261203_133805.csv
uv run --locked --group simulation --group rtt python -m simulations.mujoco.compare_mahony \
  build/controller_bridge/libdrone_control.so build/mahony-noisy \
  --input build/mahony-comparison --stationary-imu "$imu" \
  --config 2 0 0.10 --config 2 0 0.075 --config 2 0 0.05 --config 0.20 0.005 0.075
```

Dùng `--replay` để thu dữ liệu từ một CSV lệnh khác, chẳng hạn kịch bản
đổi roll trong khi giữ pitch đặt bằng 0°.

### Chạy F450 vòng kín với nhiễu IMU đo được

`run_f450` mặc định cộng chuỗi nhiễu BMI160 đã lưu vào gyro và accel trước
khi firmware lọc và ước lượng. [Mẫu mặc định](mujoco/bmi160-stationary-noise.npz)
gồm 16.288 mẫu ở 800 Hz, lấy từ phiên đứng yên `telemetry_20261203_133805`,
đã đổi sang FRD, hiệu chuẩn và trừ trung bình từng trục. Tệp lưu mã SHA-256
của CSV gốc và file hiệu chuẩn để đối chiếu nguồn dữ liệu.

Chuỗi bắt đầu lại ở mẫu đầu tiên mỗi khi reset mô phỏng. `telemetry.json`
ghi đường dẫn nguồn, số mẫu và cấu hình Mahony được truyền qua
`--mahony KP KI WINDOW_G`.

```sh
make sim HEADLESS=1 REPLAY=simulations/mujoco/replays/pitch-disturbance.csv \
  SIM_ARGS="--duration-us 25000000 --log-state --model simulations/mujoco/models/f450-asymmetric.xml"
```

Dùng `--ideal-imu` để chạy đối chứng với IMU lý tưởng, hoặc
`--stationary-imu <imu_raw.csv>` để thay mẫu mặc định. Bỏ `--mahony`
để dùng gain và cửa sổ mặc định của bridge. Công cụ `compare_mahony` vẫn
thu đầu vào lý tưởng để có thể áp dụng cùng một chuỗi nhiễu khi phát lại.

### Kiểm tra sai số roll ở ga gần hover

[Replay roll gần hover](mujoco/replays/roll-near-hover.csv) cho F450 leo
lấy độ cao, hạ ga về 41,85% ở giây 5, đặt roll +12° từ giây 8 đến 9,
rồi trả về 0° tới giây 17. So sánh góc roll thật và ước lượng ở giây
14–17. Dùng `contacts` để kiểm tra đoạn đánh giá có tiếp xúc sàn hay không.

```sh
make sim HEADLESS=1 REPLAY=simulations/mujoco/replays/roll-near-hover.csv \
  SIM_ARGS="--duration-us 17500000 --log-state --model simulations/mujoco/models/f450-asymmetric.xml"
```

Để so với gain cao, chạy lại cùng lệnh và thêm `--mahony 2 0 0.10` vào
`SIM_ARGS`. Hai phiên dùng
cùng chuỗi nhiễu mặc định. Giữ cả góc thật và góc ước lượng trong phần
đánh giá, vì vòng điều khiển có thể giữ góc ước lượng gần 0° khi thân
thật vẫn nghiêng.
