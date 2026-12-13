# Chỉ mục dữ liệu mô phỏng MuJoCo

## Đối chiếu hai mô hình với PID chung trong Chương 4

Bốn lượt đối chiếu dùng IMU mô phỏng không cộng nhiễu BMI160 (`--ideal-imu`), MuJoCo 3.17.0 và cùng hệ số vòng vận tốc góc trên cả ba trục. Mỗi phiên có 550 mẫu góc từ 2 s đến trước 7,5 s. Tại bước lệnh đầu tiên từ 2,5 s đến trước 3,5 s, nội suy tuyến tính giữa hai mẫu góc MuJoCo liên tiếp tại lần đầu vượt mỗi ngưỡng 1,2° và 10,8°. Thời gian tăng là hiệu hai thời điểm này. Góc lớn nhất cũng lấy trong khoảng này.

Bản lưu cục bộ là `experiments/raw/archive/mujoco-common-pid-ideal-imu-20261213.zip` với SHA-256 `2bae1fe4a00348e9556a93a51f7a1c0d00837fe45c1d6baed1c97138ca668a7b`. Nếu chưa có bản lưu, chạy từ gốc repo để tạo các phiên trong thư mục tạm và vẽ lại bốn đồ thị. Các nhóm dữ liệu khác vẫn lấy từ `experiments/`.

```sh
cmake -S simulations/controller_bridge -B build/controller_bridge
cmake --build build/controller_bridge
output=$(mktemp -d /tmp/common-pid.XXXXXX)
for axis in roll pitch; do
  for model in f450 f450-asymmetric; do
    uv run --locked --no-dev --group simulation python -m simulations.mujoco.run_f450 build/controller_bridge/libdrone_control.so \
      --headless --ideal-imu --log-state --duration-us 8000000 --mahony 0.25 0 0.10 \
      --replay "simulations/mujoco/replays/f450-paired-$axis.csv" \
      --model "simulations/mujoco/models/$model.xml" --attitude-kp 5.5 \
      --rate-kp 0.15 0.15 0.15 --rate-ki 0.485 0.485 0.485 --rate-kd 0.0025 0.0025 0.0025 \
      --session-dir "$output/raw/mujoco/common-pid-ideal-imu-20261213/$model-$axis"
  done
done
mkdir -p experiments/raw/archive
archive="$PWD/experiments/raw/archive/mujoco-common-pid-ideal-imu-20261213.zip"
(cd "$output" && zip -q "$output/sessions.zip" raw/mujoco/common-pid-ideal-imu-20261213/*/telemetry.*)
cp -n "$output/sessions.zip" "$archive"
make report-plots
```

## Dữ liệu hiệu chỉnh và các lượt khảo sát trước đây

Mọi chỉ số dùng khoảng từ 2 s đến trước 7,5 s. Các đường dẫn phiên trong bảng tính từ `experiments/raw/mujoco/`. Lệnh `make report-plots` đọc được dữ liệu từ thư mục phiên hoặc bản ZIP tương ứng trong `experiments/raw/archive/`.

| Phép thử                           | Thư mục phiên                                                  | Tham số thay đổi                                                                    |
| ---------------------------------- | -------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| Vòng vận tốc, lệnh rad/s trực tiếp | `rate-sweep-20261212/{kp}-{roll,pitch}`                        | $K_P$ roll và pitch dùng chung, từ 0,05 đến 0,70 s/rad                              |
| Phát lại cùng IMU cho Mahony       | `tuning-f450-20261212/mahony/{roll,pitch}`                     | $K_P$ bằng 0,25, 1 và 2 s⁻¹. `config-1.csv` đến `config-3.csv` tương ứng ba giá trị |
| Vòng tư thế trên mô hình lý tưởng  | `attitude-common-kp-20261212/{low,baseline,high}-{roll,pitch}` | $K_P$ vòng tư thế bằng 3, 4,14 và 5,5 s⁻¹                                           |
| Đối chứng mô hình không lý tưởng   | `attitude-common-kp-20261212/asymmetric-{roll,pitch}`          | Cùng cấu hình với `high-{roll,pitch}`                                               |

Các phiên vòng vận tốc và vòng tư thế lưu `telemetry.csv` cùng `telemetry.json`. Hai thư mục Mahony lưu IMU sạch trong `imu.csv`, IMU có nhiễu trong `imu-noisy.csv` và góc tham chiếu trong `telemetry.csv`. Các hệ số và thứ tự tệp được ghi trong `comparison.json`. Mỗi lượt vòng vận tốc có 1.650 mẫu dùng tính RMSE. Các lượt vòng tư thế và Mahony có 550 mẫu góc.

Phép quét dải hệ số vòng vận tốc dùng tám giá trị tuyệt đối 0,05, 0,10, 0,15, 0,20, 0,25, 0,35, 0,50 và 0,70 s/rad. Hai trục roll và pitch dùng cùng hệ số ở mỗi mức, với hai lượt replay riêng. Dữ liệu nằm dưới `experiments/raw/mujoco/rate-sweep-20261212/` (16 phiên). Bản ZIP `experiments/raw/archive/mujoco-rate-sweep-20261212.zip` chứa đủ 32 tệp, SHA-256 `a468c03928914dca9ead0df58d78ebad3ee33c6c2c76a93095c76951fe80b2f0`.

Tám lượt vòng tư thế dùng `Kp` vòng trong 0,15 s/rad chung cho roll và pitch. Bản ZIP `mujoco-attitude-common-kp-20261212.zip` chứa 16 tệp, SHA-256 `8cc91466285c3998cd45b3ffbc818bcfdb8b370c6d523f5110b183496ccb1831`.

Bản ZIP `mujoco-tuning-f450-20261212.zip` chứa các lượt phát lại Mahony và các lượt khảo sát vòng vận tốc, vòng tư thế dùng hệ số roll/pitch riêng trước khi chuyển sang hệ số chung. Bản ZIP có 46 tệp, SHA-256 `8f9409570fc5a8ed3591d84d97bf2b605fb6d777c556cafc26e76f7f4d3892a3`.

### Tái lập dữ liệu hiệu chỉnh

Chạy từ gốc repo. Khối lệnh tạo phiên mới trong thư mục tạm.

```sh
cmake -S simulations/controller_bridge -B build/controller_bridge
cmake --build build/controller_bridge
uv sync --locked --no-dev --group simulation --group rtt --group plots

output=$(mktemp -d /tmp/f450-tuning.XXXXXX)
lib=build/controller_bridge/libdrone_control.so
replay=simulations/mujoco/replays
noise=experiments/processed/telemetry-selection/lpf-offline/telemetry_20261203_133805/imu_raw_20261203_133805.csv
run() {
  uv run --no-sync python -m simulations.mujoco.run_f450 "$lib" \
    --headless --log-state --duration-us 8000000 "$@"
}

for axis in roll pitch; do
  for kp in 0.05 0.10 0.15 0.20 0.25 0.35 0.50 0.70; do
    run --replay "$replay/f450-rate-$axis.csv" --mahony 0.25 0 0.10 \
      --rate-kp "$kp" "$kp" 0.154 --session-dir "$output/rate-sweep-20261212/$kp-$axis"
  done

  QT_QPA_PLATFORM=offscreen uv run --no-sync python -m simulations.mujoco.compare_mahony \
    "$lib" "$output/mahony/$axis" --replay "$replay/f450-paired-$axis.csv" \
    --duration-us 8000000 --stationary-imu "$noise" \
    --config 0.25 0 0.10 --config 1 0 0.10 --config 2 0 0.10

  for case in low baseline high asymmetric; do
    model=f450
    case "$case" in
      low) kp=3 ;;
      baseline) kp=4.14 ;;
      high) kp=5.5 ;;
      asymmetric) kp=5.5; model=f450-asymmetric ;;
    esac
    run --replay "$replay/f450-paired-$axis.csv" --model "simulations/mujoco/models/$model.xml" \
      --rate-kp 0.15 0.15 0.154 --mahony 0.25 0 0.10 \
      --attitude-kp "$kp" --session-dir "$output/attitude-common-kp-20261212/$case-$axis"
  done
done
```

## Các phiên đối chứng trước khi hiệu chỉnh

Thư mục phiên nằm dưới `experiments/raw/mujoco/paired-f450-20261212/`. Mỗi phiên có `telemetry.csv` và `telemetry.json`. Đoạn đối chiếu dùng segment 1, từ 2 s đến trước 7,5 s.

| Thư mục phiên    | Mô hình               | Replay                                                                       |
| ---------------- | --------------------- | ---------------------------------------------------------------------------- |
| `ideal-roll`     | `f450.xml`            | [f450-paired-roll.csv](../simulations/mujoco/replays/f450-paired-roll.csv)   |
| `nonideal-roll`  | `f450-asymmetric.xml` | [f450-paired-roll.csv](../simulations/mujoco/replays/f450-paired-roll.csv)   |
| `ideal-pitch`    | `f450.xml`            | [f450-paired-pitch.csv](../simulations/mujoco/replays/f450-paired-pitch.csv) |
| `nonideal-pitch` | `f450-asymmetric.xml` | [f450-paired-pitch.csv](../simulations/mujoco/replays/f450-paired-pitch.csv) |

Bản ZIP chứa đủ tám tệp tại `experiments/raw/archive/mujoco-paired-f450-20261212.zip`. Mã SHA-256 là `abb372303f39719bdb55188bab1191510c1b0580b9caf4a908e2af1532b3ff1d`.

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
