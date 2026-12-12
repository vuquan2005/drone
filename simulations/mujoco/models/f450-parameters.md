# Thông số mô hình F450 trên MuJoCo

Các giá trị dưới đây lấy từ [f450.xml](f450.xml). Bảng khối lượng
ước lượng và dữ liệu load cell nằm trong [bản nháp thông số F450](../../../experiments/mujoco-parameters-draft.md).

| Thông số                               | Giá trị trong MJCF                                                                                                                                                                   | Cơ sở                                                                                        |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------- |
| Khối lượng cất cánh                    | 1,005 kg                                                                                                                                                                             | Ước lượng từ mô hình lắp ráp Inventor                                                        |
| Trọng tâm                              | `(0, 0, 0)` m trong hệ thân                                                                                                                                                          | Xấp xỉ trọng tâm Inventor tại tâm mặt phẳng gá motor                                         |
| Quán tính tại trọng tâm                | `Ixx = 0,008893`, `Iyy = 0,009404`, `Izz = 0,017328` kg·m². Tích quán tính bằng 0.                                                                                                   | Mômen quán tính chính từ Inventor, đổi đơn vị và xấp xỉ theo các trục thân                   |
| Tâm motor M1–M4                        | `(+a, −a, 0)`, `(−a, −a, 0)`, `(−a, +a, 0)`, `(+a, +a, 0)`, với `a = 0,1589 m`                                                                                                       | Tọa độ đối xứng xấp xỉ từ STEP, theo thứ tự mixer                                            |
| Lực đẩy mỗi motor                      | 0–6 N theo +Z thân                                                                                                                                                                   | Giới hạn danh định chọn cho mô phỏng                                                         |
| Mô men phản lực yaw trên mỗi N lực đẩy | M1–M4 lần lượt `−0,015`, `+0,015`, `−0,015`, `+0,015` N·m/N quanh +Z thân                                                                                                            | Độ lớn giả định. Dấu theo chiều quay trong hệ FLU.                                           |
| Trọng lực và bước tích phân            | `(0, 0, −9,81)` m/s² và 1 ms                                                                                                                                                         | Cấu hình mô phỏng                                                                            |
| Vị trí thân lúc khởi tạo               | X = 0, Y = 0, Z = 0,5 m trong hệ thế giới                                                                                                                                            | Tư thế ban đầu khi mở mô hình                                                                |
| Hình va chạm                           | Sàn phẳng, hộp thân tại Z = 0,001 m với nửa kích thước 0,091 × 0,059 × 0,020 m, bốn tay là capsule bán kính 0,012 m, bốn chân là cầu bán kính 0,007 m, cánh là đĩa trụ Ø228,6 × 2 mm | Hộp bao gần đúng hai tấm thân. Đáy mỗi chân ở Z = −0,0339 m theo điểm thấp nhất của tay CAD. |

Trục thân MJCF theo FLU (+X trước, +Y trái, +Z lên). Đổi vector từ FRD của
firmware sang FLU bằng cách giữ X và đảo dấu Y, Z. Actuator nhận lực đẩy trực
tiếp theo N. Mô hình hiện chỉ dùng sàn cho tiếp xúc và bỏ qua hiệu ứng mặt đất,
cản khí động và độ trễ motor.

Khối lượng và quán tính dùng chung cho hai cấu hình, theo bảng tham số danh
định trong báo cáo. Khi xấp xỉ các trục quán tính chính trùng với các trục CAD,
phép đổi trục CAD sang FLU `(X, −Z, Y)` cho thứ tự `(Ixx, Iyy, Izz)` tương
ứng với `(I1, I3, I2)` trong Inventor. Đổi từ kg·mm² sang kg·m² bằng cách
nhân với 10⁻⁶.

## Mesh hiển thị

Ba file STL trong `meshes/` được tessellate từ [assembly STEP F450](../../../hardware/cad/frame/exports/F450%20Quadcopter%20Frame.stp) bằng Open CASCADE DRAW. Dùng `testreadstep`, `explode`, rồi `incmesh` với sai lệch tuyến tính 0,3 mm và sai lệch góc 22°. Xuất hai tấm đế và tay trước phải bằng `writestl`. Ba tay còn lại dùng lại mesh đó, xoay quanh Z.

Để đổi từ CAD sang FLU, trừ gốc CAD `(78,3373; 143,0519; −249,5038) mm`, đổi thứ tự và dấu theo `(X, −Z, Y)`, rồi chia cho 1000. Cách đặt đầu trước theo CAD là quy ước hiển thị cho khung đối xứng. Mesh nằm ở nhóm geom 1 và có `contype = conaffinity = 0`. Hình va chạm đơn giản nằm ở nhóm geom 3. Mesh chỉ gồm khung, gồm hai tấm và bốn tay.

## Motor và cánh quạt

Motor hình trụ Ø28 × 28 mm và trục Ø8 × 18 mm là kích thước hiển thị tạm.
Đáy motor ở Z = 20 mm trong hệ thân, sát mặt gá CAD ở khoảng Z = 19,64 mm.
Cánh 9 inch được biểu diễn bằng đĩa trụ Ø228,6 mm, dày 2 mm, tại Z = 68 mm
trong hệ thân. Đĩa mô tả toàn bộ vùng cánh quét khi quay, nên
có thể báo tiếp xúc sớm hơn cánh thật khi cánh đứng yên hoặc quay chậm.

- Geom 1 chứa khung, motor và đĩa hiển thị. Các geom này tắt tương tác tiếp xúc.
- Geom 3 chứa hộp thân, capsule tay, bốn chân và bốn đĩa va chạm trùng với đĩa hiển thị.
- Site 0 đánh dấu điểm đặt lực motor. Site 1 dùng cho dấu trục FLU.

Khối lượng, trọng tâm và quán tính toàn thân lấy từ `<inertial>` với
`inertiafromgeom="false"`. Quán tính tính cả các cụm motor–cánh tại vị trí gá. Chiều cao đĩa ảnh hưởng khoảng hở và tiếp xúc.
Lực đẩy và mô men motor lấy từ vị trí, hướng site motor và thông số actuator.

## Cấu hình đối chứng và sai lệch

[f450.xml](f450.xml) là cấu hình danh định.
[f450-asymmetric.xml](f450-asymmetric.xml) dịch trọng tâm **10 mm về trước và 7 mm sang trái**
theo +X và +Y trong hệ thân FLU và dùng bốn giới hạn lực đẩy cố định khác nhau.

| Motor | Sai lệch so với 6 N | Giới hạn lực đẩy |
| ----- | ------------------- | ---------------- |
| M1    | −5%                 | 5,70 N           |
| M2    | −2%                 | 5,88 N           |
| M3    | +5%                 | 6,30 N           |
| M4    | +2%                 | 6,12 N           |

Các mức này là giả định thí nghiệm. Tổng lực đẩy cực đại vẫn là 24 N.
Runner nhân từng lệnh motor chuẩn hóa với giới hạn tương ứng. Sai lệch giữ
cố định trong mỗi phiên để có thể chạy lại cùng điều kiện.

Trong cấu hình sai lệch, hệ số yaw trong `gear` bằng hệ số danh định
có dấu chia cho tỷ lệ lực đẩy của từng motor. Cùng một lệnh chuẩn hóa
cho cùng độ lớn mô-men phản lực yaw, trong khi bốn motor vẫn tạo lực đẩy
khác nhau. Tổng mô-men phản lực yaw bằng 0 khi tổng lệnh chuẩn hóa của
M1 và M3 bằng tổng lệnh của M2 và M4. Đây là giả định để giảm ảnh hưởng
yaw trong bài thử roll/pitch.

Hai cấu hình dùng chung [environment.xml](environment.xml) cho sàn, ánh sáng
và các khai báo MJCF cấp gốc (mesh, lớp hình học, cảm biến).
[f450-common.xml](f450-common.xml) chứa hình học thân, các điểm gắn motor và
IMU, cùng hai camera gắn trên thân.
