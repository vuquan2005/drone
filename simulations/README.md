# Ví dụ gọi bộ điều khiển từ Python

Ví dụ build cùng mã C trong `firmware/drone/Control/` thành thư viện dùng
chung, rồi truyền mẫu IMU giả lập ở 800 Hz và in bốn lệnh lực đẩy ở dạng Q15.

Chạy từ gốc repository bằng CMake, trình biên dịch C và Python 3.10 trở lên.

```sh
cmake -S simulations -B /tmp/drone-control
cmake --build /tmp/drone-control
python3 simulations/example.py /tmp/drone-control/libdrone_control.so
```

`push_imu()` nhận gyro theo rad/s và gia tốc theo m/s² trong hệ thân FRD.
Timestamp của mẫu và thời gian truyền vào `step()` dùng cùng đồng hồ µs.
`get_motors()` trả bốn giá trị theo thứ tự M1–M4. Chia từng giá trị cho
32768 để nhận lực đẩy chuẩn hóa.
