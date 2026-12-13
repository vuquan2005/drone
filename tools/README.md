# Công cụ hỗ trợ

Chạy các lệnh từ gốc repository; `make help` liệt kê đầy đủ.

| Lệnh                                        | Tác dụng                                                          |
| ------------------------------------------- | ----------------------------------------------------------------- |
| `make telemetry`                            | Mở viewer RTT và ghi phiên dữ liệu                                |
| `make format` / `make lint`                 | Format / lint các tệp Git theo dõi                                |
| `make sync-papers` / `make sync-datasheets` | Trích xuất PDF sang Markdown và ảnh                               |
| `make report`                               | Build PDF; xem [hướng dẫn báo cáo](../report/AGENTS.md#biên-dịch) |
| `make report-plots`                         | Tạo lại đồ thị Chương 4 từ CSV trong `experiments/`               |
| `make clean`                                | Xóa build firmware/báo cáo, gồm PDF đã build                      |

## Cài đặt

Cần Make, Git, Python 3.10+ và [uv](https://docs.astral.sh/uv/):

```sh
uv sync --locked
uv run pre-commit install --install-hooks
```

Dependency quản lý tại `pyproject.toml` và `uv.lock`; môi trường nằm trong
`.venv/`. Nhóm `dev` cài mặc định, nhóm GUI `rtt` chọn bằng `--group rtt`.
Khi đổi dependency, chạy `uv lock` và xem diff; giữ lockfile trong Git.
Lần đầu cần mạng để tải môi trường/công cụ.

| Phạm vi        | Phụ thuộc                                                         |
| -------------- | ----------------------------------------------------------------- |
| Trích xuất PDF | Poppler: `pdftotext`, `pdfimages`                                 |
| Format/lint    | pre-commit; LaTeX cần `latexindent`, `chktex` từ TeX distribution |

Chạy bằng `uv run ...`, hoặc `uv run make lint` / `uv run make format`.
Các lệnh tổng hợp chỉ xử lý tệp Git theo dõi. Khi commit, nếu formatter sửa
file thì xem diff, stage lại rồi commit; dùng `make lint` để kiểm tra riêng.

## RTT

Cấu hình debug **Drone: OpenOCD + RTT** tự mở viewer để xem IMU, 16 kênh RC
và log. Có thể mở thủ công khi OpenOCD đang chạy:

```sh
make telemetry
```

Xem [hướng dẫn RTT](rtt/README.md) để cấu hình cổng, ghi CSV/log/raw,
đọc timing và chạy kiểm thử.

## Vẽ một phiên dữ liệu

```sh
uv run --locked --no-dev --group plots tools/rtt/plot_session.py \
  --session experiments/raw/mujoco/udp-20261208-230620-407395/telemetry.csv \
  --kind pid --start 19 --end 22 --output-dir /tmp/session-plots
```

[CLI vẽ một phiên](rtt/plot_session.py) nhận thư mục phiên STM32 hoặc MuJoCo, hoặc tệp `telemetry.csv` của MuJoCo. Mặc định dùng segment 1, vẽ toàn phiên và ghi PDF vector vào thư mục `plots/` tại nơi chạy lệnh. Có thể chọn segment bằng `--segment` và cắt theo `--start`, `--end` tính bằng giây. Mẫu tại mốc đầu được giữ, mẫu tại mốc cuối được loại. Trục thời gian dùng mốc mô phỏng hoặc mốc bộ điều khiển của phiên STM32.

`--kind` nhận một hoặc nhiều nhóm tín hiệu, mặc định là cả bốn. Mỗi nhóm tạo một PDF. Thêm `--combine` để xuất các đồ thị đã chọn vào một cột trên cùng một trang trong `session.pdf`. Các đồ thị dùng chung trục thời gian.

| Giá trị | Tệp PDF            | Đồ thị                              |
| ------- | ------------------ | ----------------------------------- |
| `angle` | `angles.pdf`       | Góc và lệnh góc roll, pitch         |
| `rate`  | `rates.pdf`        | Vận tốc góc roll, pitch, yaw        |
| `pid`   | `pid-output.pdf`   | Đầu ra bộ điều khiển vận tốc góc    |
| `motor` | `motor-thrust.pdf` | Lệnh lực đẩy M1–M4 và mức ga nếu có |

## Đồ thị Chương 4

```sh
make report-plots
make report-plots REPORT_PLOT_ARGS="--kind imu"
make report-plots REPORT_PLOT_ARGS="--kind rate motor --combine --output-dir /tmp/ch04-plots"
make report
```

[Script tái tạo hình Chương 4](rtt/plot_report.py) dùng chung hàm đọc và vẽ với CLI một phiên. Script ghi các hình PDF vector vào thư mục `imu/`, `simulation/`, `gimbal/` và `flight/` trong `report/figures/ch04/`. Khi dùng `--output-dir` để xuất sang thư mục riêng, script ghi các PDF trực tiếp vào thư mục đã chọn. `make report` dùng các hình đã lưu trong Git và chạy được sau khi clone chỉ với bộ công cụ LaTeX.

Lệnh mặc định tạo các hình được chèn trong Chương 4. Mỗi lượt STM32 có một PDF, chẳng hạn `experiment-stand.pdf`. Với mỗi mô hình MuJoCo, lượt roll và lượt pitch xuất thành hai PDF riêng, chẳng hạn `mujoco-ideal-roll.pdf` và `mujoco-ideal-pitch.pdf`. Dùng `--no-combine` để xuất riêng theo nhóm tín hiệu. Khi chỉ định `--kind`, script xuất thêm đồ thị khảo sát tương ứng và mặc định tách hình theo nhóm tín hiệu. Thêm `--combine` để gộp các nhóm đã chọn cho từng lượt. Dùng `--output-dir` để xuất hình dùng riêng.

Tùy chọn `--kind rate` cũng in RMSE trong xung, thời gian xác lập dài nhất và độ vọt lố lớn nhất của các cấu hình vòng vận tốc đã khảo sát.

Script lấy dữ liệu từ các thư mục phiên dưới `experiments/raw/mujoco/` và `experiments/raw/export/`. Nếu chưa giải nén phiên, script đọc CSV từ các bản ZIP trong `experiments/raw/archive/`. Xem [chỉ mục MuJoCo](../experiments/mujoco-index.md) để xác định bản ZIP của các phiên mô phỏng và chạy lại replay. Có thể dùng `--experiments-dir` để trỏ tới một cây dữ liệu khác có cùng cấu trúc.

Nhóm `imu` đọc mẫu BMI160 và cấu hình từ phiên RTT `telemetry_20261203_133805` trong `experiments/raw/telemetry/` hoặc bản dự phòng `experiments/raw.zip`. Script vẽ vận tốc góc ba trục trước và sau bù trên cửa sổ tính trung bình từ 0,5 s đến trước 2,5 s. Script cũng vẽ hai đồ thị LPF (tín hiệu trước và sau lọc, đáp ứng bước) và in các giá trị trung bình, độ lệch chuẩn cùng thời gian đáp ứng bước. Bước phát lại LPF dùng trình biên dịch C của máy (`cc` hoặc `CC`) để chạy mã lọc của firmware.

Tên phiên, segment và khoảng cắt được cố định trong script. Mỗi khoảng lấy mẫu từ mốc đầu đến trước mốc cuối. Hình MuJoCo giữ thời gian mô phỏng. Hình STM32 chọn mốc 0 s tại đầu đoạn cắt trên đồng hồ ghi dữ liệu. Các nét của tín hiệu đặt giữ giá trị đến mẫu mới, còn đường đo nối các mẫu hợp lệ.

## Đo lực đẩy động cơ

Nạp `firmware/thrust_test/thrust_test.ino` lên Arduino Uno hoặc Nano, đóng
Serial Monitor rồi chạy từ gốc repo trên Linux. Cổng mặc định là
`/dev/ttyUSB0`. Nếu Arduino dùng cổng khác, truyền cổng qua `THRUST_TEST_ARGS`.

```sh
make thrust-test
make thrust-test THRUST_TEST_ARGS=/dev/ttyACM0
```

Terminal hiển thị thời gian từ lúc Arduino khởi động, độ rộng xung PWM,
chênh lệch số đếm HX711 so với tare và lực theo N. Sau khi thấy
`# Tare complete` và Arduino đã khởi động ít nhất 3 giây, nhập `s` rồi nhấn
Enter để chạy lượt đo. Nhập `t` để tare lại khi động cơ dừng, `0` hoặc
`x` để dừng lượt đo và `q` hoặc Ctrl+C để thoát.

Mỗi phiên tạo một thư mục theo thời gian UTC trong `experiments/raw/thrust/`
với `samples.csv` chứa các mẫu đo và `serial.log` chứa toàn bộ dữ liệu nhận
từ Arduino. Dùng `--output-dir` để đổi thư mục gốc. Cột `force_N` để trống
khi chưa tare hoặc khi `kCountsPerNewton` trong sketch vẫn bằng 0.

## Đồng bộ PDF

```sh
uv run tools/sync_reference_pdfs.py --dry-run
make sync-papers
uv run tools/sync_reference_pdfs.py --collection datasheets --dry-run
make sync-datasheets
# Trích xuất riêng để đối chiếu
uv run tools/sync_reference_pdfs.py docs/references/papers/huy2024.pdf --output-dir /tmp/papers_md
```

Đầu ra mặc định: `docs/references/papers/papers_md/` và
`docs/references/datasheets/datasheets_md/`. Script bảo vệ đầu ra sửa thủ công
và thư mục có nội dung nhưng không có manifest. Manifest chỉ lưu cục bộ;
sau clone, dùng `--output-dir` khác để tạo bản đối chiếu.

Ảnh trích xuất và manifest bị Git bỏ qua nên có thể thiếu sau khi clone.
Lệnh đồng bộ giữ nguyên thư mục không có manifest (`KEEP`), kể cả khi thiếu
ảnh; lệnh này không xác nhận bản trích xuất khớp PDF hiện tại. Khi cần ảnh,
trích xuất vào thư mục riêng bằng `--output-dir` và mở bản Markdown ở đó.
Tên ảnh của bản trích xuất mới có thể khác bản cũ, nên không chép ảnh sang
bản biên tập thủ công chỉ dựa vào số thứ tự.

Kiểm tra lại PDF gốc: file thiếu lớp văn bản cần OCR; sơ đồ vector, công
thức và bảng có thể trích xuất không đầy đủ. Xem tùy chọn bằng `--help`.
