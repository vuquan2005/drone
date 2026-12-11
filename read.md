# Nguồn dữ liệu và khoảng cắt của Chương 4

Bảng dưới đây đối chiếu các đồ thị trong [Chương 4 – Thực nghiệm và đánh giá](report/chapters/04_evaluation.tex) với phiên ghi gốc.

## Thực nghiệm STM32 (mục 4.3)

| Thử nghiệm | Hình | Phiên ghi | Thời điểm xuất nhật ký (UTC+7) | Đoạn cắt trên RTT Viewer | Trục trong báo cáo |
| --- | --- | --- | --- | --- | --- |
| Gimbal dạng trụ đứng | 4.14–4.16 | [25340](<experiments/raw/raw (4)/raw/raw (1)/raw/export/flash_export_20261122_203244_859466/session_25340/>) | 22/11/2026 20:32:44 | **5–30 s** | 0–25 s |
| Gimbal khung hình vuông | 4.17–4.19 | [11353](<experiments/raw/raw (4)/raw/export/export/flash_export_20261125_175341_561089/session_11353/>) | 25/11/2026 17:53:41 | **11–17,6 s** | 0–6,6 s |
| Bay thực tế | 4.20–4.22 | [26001](<experiments/raw/raw (4)/raw/raw/raw/export/flash_export_20261127_173403_625353/session_26001/>) | 27/11/2026 17:34:03 | **61,5–71,5 s** | 0–10 s |

Để đối chiếu, mở thư mục phiên trong RTT Viewer và chọn **Segment 1**. Mốc 0 s trên hình là thời điểm bắt đầu đoạn cắt. Ví dụ, đỉnh vận tốc roll ở 6,37 s trên hình gimbal khung vuông nằm tại 17,37 s trong phiên 11353. Thời điểm theo lịch trong bảng lấy từ `export.log`. Nhật ký trên bo lưu thời gian theo đồng hồ STM32.

## Mô phỏng MuJoCo (mục 4.2)

| Điều kiện và trục khảo sát | Phiên ghi | Ngày theo tên phiên | Đoạn cắt từ đầu mô phỏng |
| --- | --- | --- | --- |
| Lý tưởng, roll | [udp-20261208-230620-407395](<experiments/raw/raw (4)/raw/mujoco/udp-20261208-230620-407395/telemetry.csv>) | 08/12/2026 | **19–22 s** |
| Lý tưởng, pitch | [udp-20261208-212152-2811457](<experiments/raw/raw (4)/raw/mujoco/udp-20261208-212152-2811457/telemetry.csv>) | 08/12/2026 | **46–53 s** |
| Không lý tưởng, roll | [udp-20261209-020956-1522591](<experiments/raw/raw (4)/raw/mujoco/udp-20261209-020956-1522591/telemetry.csv>) | 09/12/2026 | **9–15 s** |
| Không lý tưởng, pitch | [udp-20261209-025900-1823509](<experiments/raw/raw (4)/raw/mujoco/udp-20261209-025900-1823509/telemetry.csv>) | 09/12/2026 | **23–31 s** |

Hình 4.1 và các hình đáp ứng 4.2–4.11 dùng cùng khoảng cắt của từng lượt. Trục thời gian giữ mốc từ đầu mô phỏng. Khi cắt CSV, script lấy mẫu từ thời điểm đầu đến trước thời điểm cuối khoảng. [Cấu hình cắt và vẽ](experiments/raw/mujoco/ch04-ideal-comparison/export_report_plots.py)

## Dữ liệu nhiễu BMI160

Hai lượt mô phỏng không lý tưởng dùng đủ **16.288 mẫu** từ phiên đo đứng yên `telemetry_20261203_133805` ngày **03/12/2026**. Thời điểm đọc mẫu đầu và cuối theo cột `t_read_us` là **0,114629 s** và **20,269498 s** theo đồng hồ STM32. Mã SHA-256 của CSV gốc khớp với mã lưu trong tệp chuỗi nhiễu. [CSV gốc](<experiments/raw/raw (4)/raw/telemetry/telemetry_20261203_133805/imu_raw_20261203_133805.csv>) · [Chuỗi nhiễu dùng trong mô phỏng](simulations/mujoco/bmi160-stationary-noise.npz)
