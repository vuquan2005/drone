# Chỉ mục dữ liệu mô phỏng MuJoCo

## Các phiên dùng trong Chương 4

Thư mục phiên nằm dưới `experiments/raw/mujoco/paired-f450-20261212/`. Mỗi phiên có `telemetry.csv` và `telemetry.json`. Chương 4 dùng segment 1, từ 2 s đến trước 7,5 s.

| Thư mục phiên    | Mô hình               | Replay                                                                       |
| ---------------- | --------------------- | ---------------------------------------------------------------------------- |
| `ideal-roll`     | `f450.xml`            | [f450-paired-roll.csv](../simulations/mujoco/replays/f450-paired-roll.csv)   |
| `nonideal-roll`  | `f450-asymmetric.xml` | [f450-paired-roll.csv](../simulations/mujoco/replays/f450-paired-roll.csv)   |
| `ideal-pitch`    | `f450.xml`            | [f450-paired-pitch.csv](../simulations/mujoco/replays/f450-paired-pitch.csv) |
| `nonideal-pitch` | `f450-asymmetric.xml` | [f450-paired-pitch.csv](../simulations/mujoco/replays/f450-paired-pitch.csv) |

Bản ZIP chứa đủ tám tệp tại `experiments/raw/archive/mujoco-paired-f450-20261212.zip`. Mã SHA-256 là `abb372303f39719bdb55188bab1191510c1b0580b9caf4a908e2af1532b3ff1d`. `make report-plots` có thể đọc bản ZIP trực tiếp khi không có thư mục phiên.

Cả bốn lượt dùng MuJoCo 3.17.0 và mã mô hình, bộ điều khiển tại commit `c7a94fd`. Hai cặp dùng cùng điều kiện ban đầu, bộ điều khiển và [chuỗi nhiễu BMI160](../simulations/mujoco/bmi160-stationary-noise.npz). Đã đối chiếu 2.293 bản ghi lệnh theo thời gian cho mỗi cặp. Mỗi lượt có 550 mẫu góc từ bộ ước lượng và MuJoCo trên cùng mốc thời gian trong đoạn khảo sát.

## Chạy lại

Chạy từ gốc repo. Dùng thư mục đầu ra mới để lưu kết quả chạy lại.

```sh
cmake -S simulations/controller_bridge -B build/controller_bridge
cmake --build build/controller_bridge

output=$(mktemp -d /tmp/f450-paired.XXXXXX)
for axis in roll pitch; do
  for model in f450 f450-asymmetric; do
    uv run --locked --no-dev --group simulation python -m simulations.mujoco.run_f450 \
      build/controller_bridge/libdrone_control.so --headless --log-state \
      --replay "simulations/mujoco/replays/f450-paired-$axis.csv" \
      --model "simulations/mujoco/models/$model.xml" --duration-us 8000000 \
      --session-dir "$output/$model-$axis"
  done
done
```

## Dữ liệu trước khi chạy đối chứng

Các phiên cũ ở `experiments/raw/mujoco/` và bản `experiments/raw.zip`. Bốn phiên mô phỏng từng dùng trong Chương 4 là `udp-20261208-230620-407395`, `udp-20261208-212152-2811457`, `udp-20261209-020956-1522591` và `udp-20261209-025900-1823509`.
