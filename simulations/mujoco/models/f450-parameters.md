# Thông số mô hình F450 trên MuJoCo

Các giá trị dưới đây lấy từ [f450.xml](f450.xml). Bảng khối lượng
ước lượng và dữ liệu load cell nằm trong [bản nháp thông số F450](../../../experiments/mujoco-parameters-draft.md).

| Thông số                               | Giá trị trong MJCF                                                                           | Cơ sở                                                                                                   |
| -------------------------------------- | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| Khối lượng cất cánh                    | 1,09 kg                                                                                      | Cân drone đã lắp đủ pin, cánh và mạch                                                                   |
| Trọng tâm                              | `(0, 0, 0)` m trong hệ thân                                                                  | Giả định tại tâm mặt phẳng gá motor                                                                     |
| Quán tính tại trọng tâm                | `Ixx = 0,00923`, `Iyy = 0,00977`, `Izz = 0,01890` kg·m². Tích quán tính bằng 0.              | Ước lượng từ khối lượng pin và phân bố khối lượng tạm của các cụm                                       |
| Tâm motor M1–M4                        | `(+a, −a, 0)`, `(−a, −a, 0)`, `(−a, +a, 0)`, `(+a, +a, 0)`, với `a = 0,1589 m`               | Tọa độ đối xứng xấp xỉ từ STEP, theo thứ tự mixer                                                       |
| Lực đẩy mỗi motor                      | 0–6,23 N theo +Z thân                                                                        | Giới hạn ước lượng tại 1900 µs từ đường cong load cell, dùng mốc rời sàn khoảng 45% ga (xấp xỉ 1450 µs) |
| Mô men phản lực yaw trên mỗi N lực đẩy | M1–M4 lần lượt `−0,015`, `+0,015`, `−0,015`, `+0,015` N·m/N quanh +Z thân                    | Độ lớn giả định. Dấu theo chiều quay trong hệ FLU.                                                      |
| Trọng lực và bước tích phân            | `(0, 0, −9,81)` m/s² và 1 ms                                                                 | Cấu hình mô phỏng                                                                                       |
| Vị trí thân lúc khởi tạo               | X = 0, Y = 0, Z = 0,5 m trong hệ thế giới                                                    | Tư thế ban đầu khi mở mô hình                                                                           |
| Hình va chạm                           | Sàn phẳng, thân hộp có nửa kích thước 0,07 × 0,055 × 0,02 m, tay là capsule bán kính 0,012 m | Hình học đơn giản để thử tiếp xúc                                                                       |

Trục thân MJCF theo FLU (+X trước, +Y trái, +Z lên). Đổi vector từ FRD của
firmware sang FLU bằng cách giữ X và đảo dấu Y, Z. Actuator nhận lực đẩy trực
tiếp theo N. Mô hình hiện chỉ dùng sàn cho tiếp xúc và bỏ qua hiệu ứng mặt đất,
cản khí động và độ trễ motor. Mốc rời sàn dùng để ước lượng giới hạn lực có
thể chịu ảnh hưởng mặt đất. Chưa có mốc hover tự do để hiệu chỉnh giới hạn này.
