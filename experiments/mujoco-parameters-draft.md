# Thông số mô phỏng F450 trên MuJoCo

Cấu hình drone lúc cân hoặc lúc bay `____`.

Pin Ovonic 5200 mAh, 3S 11,1 V, 90C/180C, đầu xả XT60, đầu cân bằng JST-XHR. Cánh, motor và ESC `____`.

Bài thử đầu tiên dự kiến `____`

## Khối lượng, hình học và quán tính

Hệ trục thân dùng để điền bảng là FRD (+X tiến, +Y phải, +Z xuống), cùng quy ước với cấu hình trong log. Ghi gốc tọa độ CAD và phép đổi sang FRD trước khi nhập MJCF. Với motor thẳng đứng, lực đẩy hướng theo −Z thân.

| Thông số                            | Giá trị                                                                                       | Nguồn hoặc ghi chú                       |
| ----------------------------------- | --------------------------------------------------------------------------------------------- | ---------------------------------------- |
| Tổng khối lượng lúc cất cánh        | **1,09 kg**                                                                                   | Cân với đầy đủ cánh và mạch              |
| Trọng lực mô phỏng                  | 9,81 m/s²                                                                                     | Giá trị chọn cho bản đầu                 |
| Tổng lực hover ngang                | **10,69 N**                                                                                   | Tính từ khối lượng và trọng lực          |
| Lực hover trung bình mỗi motor      | **2,67 N**                                                                                    | Giả định bốn motor chia đều              |
| Gốc tọa độ CAD và phép đổi sang FRD | Tâm hình học bốn gá motor làm mốc tạm. Chọn đầu trước và hoàn thiện phép đổi sang FRD `____`. | Tọa độ STEP ở bảng bên dưới              |
| Trọng tâm trong FRD, m              | `(____, ____, ____)`                                                                          | Tính theo khối lượng các cụm             |
| `Ixx, Iyy, Izz`, kg·m²              | `____, ____, ____`                                                                            | Tại trọng tâm, theo FRD                  |
| `Ixy, Ixz, Iyz`, kg·m²              | `____, ____, ____`                                                                            | Kiểm tra quy ước dấu khi xuất từ CAD     |
| Hình va chạm và vị trí tiếp đất     | `____`                                                                                        | Dùng hình đơn giản lấy kích thước từ CAD |

| Cụm                     | Khối lượng (kg) | Tâm cụm trong FRD (m)                               | Nguồn hoặc giả định                                                                                                                                                |
| ----------------------- | --------------- | --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Khung và gá             | `____`          | `____`                                              | `____`                                                                                                                                                             |
| Pin                     | **≈0,296**      | `(0, 0, z_pin)`                                     | Khối lượng theo thông số người dùng cung cấp. Pin nằm giữa hai tấm đế. Giả định tâm pin trùng tâm khung theo phương ngang. Lấy `z_pin` theo vị trí lắp và mốc FRD. |
| Motor và cánh 1–4       | `____` mỗi cụm  | Dùng tọa độ từng motor bên dưới cho xấp xỉ đầu tiên | `____`                                                                                                                                                             |
| ESC, PCB, bộ thu và dây | `____`          | `____`                                              | Tách cụm nếu linh kiện phân bố xa nhau                                                                                                                             |
| Tổng                    | **1,09**        |                                                     |                                                                                                                                                                    |

Khối lượng còn lại để phân bổ cho các cụm ngoài pin là khoảng **0,794 kg**.

Tính trọng tâm theo trung bình có trọng số. Tính quán tính của mỗi cụm theo hình học gần đúng rồi dời về trọng tâm chung bằng định lý trục song song. Đổi `kg·mm²` sang `kg·m²` bằng cách nhân với 10⁻⁶.

Nếu các cụm còn lại gần đối xứng theo phương ngang, có thể đặt `CoM_x = CoM_y = 0` ở bản đầu. Tính `CoM_z` từ cao độ và khối lượng các cụm.

Mô hình pin bằng hộp chữ nhật đồng nhất **131 × 46 × 25 mm** theo thông số người dùng cung cấp. Tạm giả định pin đặt nằm với chiều dài dọc X thân. Khi đó, quán tính riêng tại tâm pin theo FRD là `(Ixx, Iyy, Izz) ≈ (6,76e−5; 4,39e−4; 4,75e−4) kg·m²`. Nếu pin đặt ngang dọc Y thân, đổi chỗ `Ixx` và `Iyy`. Khi tâm pin chỉ lệch trọng tâm chung theo Z một đoạn `dz`, phần dời trục cộng `m_pin × dz²` vào cả `Ixx` và `Iyy`.

### Hình học trích từ STEP

[Assembly STEP F450](<../hardware/cad/frame/exports/F450 Quadcopter Frame.stp>) gồm hai tấm đế và bốn tay. Lấy tâm lỗ Ø10 mm ở đầu tay (mặt trụ STEP `#40966`) làm xấp xỉ vị trí đường tâm motor. Áp dụng các phép đặt tay `#48700`–`#48703` và trừ trung bình bốn tâm. Bảng dùng **trục CAD**, đơn vị **m**. Mặt phẳng bốn tâm là XZ và trục lỗ song song Y. Tâm hình học này là mốc tọa độ, còn trọng tâm được tính theo bảng khối lượng phía trên.

| Tay trong STEP |    X (m) | Y (m) |    Z (m) |
| -------------- | -------: | ----: | -------: |
| 1              | +0,15890 |     0 | +0,15891 |
| 2              | −0,15890 |     0 | −0,15891 |
| 3              | −0,15891 |     0 | +0,15890 |
| 4              | +0,15891 |     0 | −0,15890 |

Khoảng cách tâm đến mỗi trục motor xấp xỉ **0,22473 m**. Hai motor đối diện cách nhau **0,44946 m**. Tọa độ dọc trục motor trong bảng lấy cùng một mặt chuẩn của lỗ gá. Cao độ cụm motor và cánh thực so với mặt này `____ m`. Số thứ tự tay STEP cần đối chiếu với mixer.

| Motor theo mixer | Tâm motor trong FRD (m) | Hướng trục lực | Chiều quay và dấu mô men yaw lên thân |
| ---------------- | ----------------------- | -------------- | ------------------------------------- |
| 1, trước phải    | (+0,1589, +0,1589, 0)   | −Z             | CCW, mô men thân +Z                   |
| 2, sau phải      | (−0,1589, +0,1589, 0)   | −Z             | CW, mô men thân −Z                    |
| 3, sau trái      | (−0,1589, −0,1589, 0)   | −Z             | CCW, mô men thân +Z                   |
| 4, trước trái    | (+0,1589, −0,1589, 0)   | −Z             | CW, mô men thân −Z                    |

Vị trí và chiều quay nhìn từ trên khớp giữa [sơ đồ báo cáo](../report/figures/ch02/quadrotor_layout.tex) và [mixer firmware](../firmware/drone/Control/README.md). Tọa độ FRD ở bảng dùng hình học X đối xứng, lấy mặt phẳng gá làm Z = 0. Phép xoay mesh STEP cụ thể vẫn cần xác định theo đầu trước thực tế.

### Giá trị tạm để chạy mô phỏng

| Đại lượng                 | Giá trị tạm                                                                                    | Cách chọn                                                                                                                                                                                                                                      |
| ------------------------- | ---------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Phân bố khối lượng        | Pin 0,296 kg, bốn cụm motor–cánh 0,055 kg/cụm, bốn tay 0,075 kg/tay, cụm giữa còn lại 0,274 kg | Cộng đủ 1,09 kg. Ba nhóm ngoài pin là giả định. Cụm giữa gồm hai tấm, gá và điện tử.                                                                                                                                                           |
| Trọng tâm ban đầu         | (0, 0, 0) m                                                                                    | Giả định đối xứng và quy các tâm cụm về cùng cao độ cho lần chạy đầu.                                                                                                                                                                          |
| Tensor tại trọng tâm      | `Ixx = 0,00923`, `Iyy = 0,00977`, `Izz = 0,01890` kg·m². Tích quán tính đặt 0.                 | Pin theo kích thước đã cho, motor–cánh là khối lượng điểm ở bán kính 0,22473 m, tay là thanh đều từ bán kính 0,055 đến 0,22473 m, cụm giữa là hộp 0,14 × 0,11 × 0,04 m.                                                                        |
| Mốc lực đẩy               | 1450 µs → khoảng 2,673 N/motor. Hệ số khoảng 3,17 × 10⁻⁵ N/count.                              | Người bay ghi nhận drone rời sàn ở khoảng 45% ga trong SC LOW, điện áp gần lúc thử load cell. Giả định lệnh từng motor gần 0,45, thân gần ngang và gia tốc đứng nhỏ tại ngưỡng rời sàn. Nội suy giữa 1400 và 1500 µs cho khoảng 84.453 counts. |
| Hệ số mô men yaw trên lực | 0,015 N·m/N                                                                                    | Giá trị khởi tạo để thử; có thể chạy thêm 0,0075 và 0,030 để kiểm tra độ nhạy.                                                                                                                                                                 |
| Hằng số thời gian lực đẩy | 0,05 s khi tăng và giảm                                                                        | Mô hình bậc nhất khởi tạo; có thể chạy thêm 0,025 và 0,10 s.                                                                                                                                                                                   |
| Bước vật lý               | 0,001 s                                                                                        | Hai bước vật lý mỗi chu kỳ vòng tốc độ góc danh định.                                                                                                                                                                                          |

Các phép tính trên là giá trị để chạy mô phỏng. Ưu tiên cập nhật khối lượng cụm motor–cánh, cao độ các cụm và mốc lực tuyệt đối khi có số liệu.

Nếu giữ các giả định trên, mô hình cho khoảng 6,23 N/motor ở 1900 µs. Đây là giá trị suy ra từ phép chuẩn hóa một điểm. Hiệu ứng mặt đất, cách tăng ga và bù PID có thể làm mốc rời sàn khác hover tự do. Giữ nguyên CSV gốc.

## Lực đẩy và mô men

[CSV đo lực đẩy](raw/thrust/20261203T094450.191854Z/samples.csv) có 404 mẫu, khoảng 83 ms giữa hai mẫu theo trung vị. Cột `force_N` trống. Bảng dưới lấy trung vị của `raw − tare_raw` ở nửa cuối từng mức PWM.

| PWM (µs)       | 1100 |  1200 |  1300 |  1400 |  1500 |   1600 |   1700 |   1800 |   1900 |
| -------------- | ---: | ----: | ----: | ----: | ----: | -----: | -----: | -----: | -----: |
| HX711 (counts) | 5837 | 22817 | 46636 | 70278 | 98627 | 126112 | 152345 | 175475 | 196879 |

| Thông số                                    | Giá trị hoặc cách lấy                                                                                                        |
| ------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| Điện áp pin và bộ motor–cánh lúc đo         | `____`                                                                                                                       |
| PWM dừng / ngưỡng motor quay / giới hạn PWM | `____ / ____ / ____ µs`. Sketch dùng 1000 µs để dừng. Dải quét đã đo là 1100–1900 µs.                                        |
| PWM hover từng motor và thời điểm trong log | `____`. Điền nếu xác nhận được đoạn hover tự do và ánh xạ lệnh motor sang PWM.                                               |
| Hệ số quy đổi counts sang N                 | `____ N/count`. Nếu dùng hover để ước lượng, lấy 10,69 N chia cho tổng counts nội suy từ PWM của cả bốn motor trong đoạn đó. |
| Phương án khi chưa có mốc lực tuyệt đối     | PWM hover giả định `____ µs`. Đặt lực tại mốc đó bằng 2,67 N/motor, ghi rõ đây là giả định mô phỏng.                         |
| Hằng số thời gian motor khi tăng / giảm lực | `____ / ____ s`. Log load cell chưa đủ để tách riêng độ trễ motor khỏi hệ đo.                                                |
| Hệ số mô men yaw trên lực đẩy               | `____ N·m/N`. Cần giả định ban đầu.                                                                                          |
| Hệ số cản khí động                          | `____`. Có thể đặt bằng 0 cho bài bay chậm đầu tiên.                                                                         |

## Cấu hình và log bay

Phiên nguồn [flash export ngày 05/12/2026](raw/export/flash_export_20261205_110908_039343/session_00000/session.json) có trạng thái `interrupted`. Các mốc dưới đây tính theo uptime từ khi khởi động.

| Dữ liệu                                            | Đã xác nhận                                                                                                                                                                                                                       |
| -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Cấu hình điều khiển                                | FRD, vòng tốc độ góc đặt 500 Hz (2000 µs), vòng góc danh định 100 Hz, Mahony danh định 200 Hz. Gain và hiệu chuẩn IMU có trong [config.jsonl](raw/export/flash_export_20261205_110908_039343/session_00000/config.jsonl).         |
| IMU                                                | BMI160, gia tốc ±16 g và gyro ±2000 °/s, cả hai đặt 800 Hz.                                                                                                                                                                       |
| Lệnh motor                                         | [rate_00000.csv](raw/export/flash_export_20261205_110908_039343/session_00000/rate_00000.csv) lưu `motor_1_thrust_norm` đến `motor_4_thrust_norm`. Có 4409 mẫu với ít nhất một lệnh motor dương, từ khoảng 129,201 đến 398,902 s. |
| Nhận diện hover                                    | Các CSV có quaternion, gyro, gia tốc, kênh thu và điện áp. Không có kênh độ cao hay PWM thực gửi ESC. Các mẫu có lệnh motor dương chưa xác nhận drone đang ở trên không.                                                          |
| Đoạn hover do người bay xác nhận                   | `____ đến ____ s`, dựa trên `____` (ghi chú buổi bay hoặc video đồng bộ nếu có).                                                                                                                                                  |
| Ánh xạ `thrust_norm → PWM µs` của firmware lúc ghi | `____` (phiên bản firmware và cấu hình đầu ra).                                                                                                                                                                                   |
| Ánh xạ ở mã firmware hiện tại                      | Làm tròn `1000 + 1000 × thrust_norm` cho từng motor. Kiểm tra build lúc ghi có cùng ánh xạ trước khi áp vào log. Dùng bốn lệnh sau mixer thay cho ga tay khi biết thời điểm rời sàn.                                              |
| Bước tích phân MuJoCo                              | `____ s`. Giữ chu kỳ từng vòng điều khiển theo cấu hình khi nối firmware.                                                                                                                                                         |
