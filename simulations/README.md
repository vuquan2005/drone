# Mô phỏng F450 với MuJoCo

Từ gốc repository, dùng `uv` với Python 3.10 trở lên để mở mô hình F450 trong
MuJoCo Viewer trên máy có môi trường đồ họa.

```sh
uv sync --locked --group simulation --inexact
uv run --locked --group simulation python -m mujoco.viewer --mjcf=simulations/mujoco/models/f450.xml
```

Viewer khởi tạo lực đẩy ở 0 N. Dừng mô phỏng để xem tư thế ban đầu hoặc
chỉnh lực trong mục **Control**.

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
