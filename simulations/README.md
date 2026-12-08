# Mô phỏng F450 với MuJoCo

Từ gốc repository, dùng `uv` với Python 3.10 trở lên để mở mô hình F450 trong
MuJoCo Viewer trên máy có môi trường đồ họa.

```sh
uv sync --locked --group simulation --inexact
uv run --locked --group simulation python simulations/mujoco/view_f450.py
```

Viewer mở ở trạng thái tạm dừng. Nhấn **P** để chạy hoặc tạm dừng và **R** để
đưa mô hình về tư thế ban đầu. Chọn camera **F450 top** để xem từ trên với đầu
drone ở phía trên màn hình.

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

```sh
cmake -S simulations/controller_bridge -B /tmp/drone-controller-bridge
cmake --build /tmp/drone-controller-bridge
python3 simulations/controller_bridge/example.py /tmp/drone-controller-bridge/libdrone_control.so
```

`push_imu()` nhận gyro theo rad/s và gia tốc theo m/s² trong hệ thân FRD.
Timestamp của mẫu và thời gian truyền vào `step()` dùng cùng đồng hồ µs.
`get_motors()` trả bốn giá trị theo thứ tự M1–M4. Chia từng giá trị cho
32768 để nhận lực đẩy chuẩn hóa.
