# Công cụ hỗ trợ

Chạy các lệnh từ gốc repository; `make help` liệt kê đầy đủ.

| Lệnh                                        | Tác dụng                                                          |
| ------------------------------------------- | ----------------------------------------------------------------- |
| `make telemetry`                            | Mở viewer RTT và ghi phiên dữ liệu                                |
| `make format` / `make lint`                 | Format / lint các tệp Git theo dõi                                |
| `make sync-papers` / `make sync-datasheets` | Trích xuất PDF sang Markdown và ảnh                               |
| `make report`                               | Build PDF; xem [hướng dẫn báo cáo](../report/AGENTS.md#biên-dịch) |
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
uv run tools/sync_reference_pdfs.py docs/references/papers/huy2024-262.pdf --output-dir /tmp/papers_md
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
