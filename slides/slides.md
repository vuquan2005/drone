---
theme: default
title: Nghiên cứu, thiết kế bộ điều khiển cân bằng Quadrotor
favicon: /media/haui.png
lang: vi
colorSchema: light
layout: cover
class: ceremony campus
transition: fade
fonts:
  provider: none
---

<img class="brand" src="/media/haui.png" alt="Logo Đại học Công nghiệp Hà Nội" />

<div class="institution">
  <p>Đại học Công nghiệp Hà Nội</p>
  <p>Trường Cơ khí - Ô tô · Khoa Cơ điện tử</p>
</div>

# Lễ bảo vệ<br>đồ án tốt nghiệp

<p class="degree">Công nghệ kỹ thuật cơ điện tử</p>
<p class="date">Hà Nội, ngày 25 tháng 12 năm 2026</p>

---

layout: cover
class: ceremony title-slide
---

<img class="brand" src="/media/haui.png" alt="Logo Đại học Công nghiệp Hà Nội" />

<p class="section">Đề tài</p>

# Nghiên cứu, thiết kế bộ điều khiển cân bằng Quadrotor

<p class="advisor">Giảng viên hướng dẫn · TS. Phạm Tiến Hùng</p>

<div class="students">
  <p><strong>Nguyễn Hữu Lâm Khang</strong><span>2023603639</span></p>
  <p><strong>Nguyễn Văn Nam</strong><span>2023604296</span></p>
  <p><strong>Vũ Viết Quân</strong><span>2023603547</span></p>
</div>

---

class: presentation-reference agenda-slide
---

# Nội dung<br>thuyết trình

<ol class="agenda">
  <li><span aria-hidden="true"></span>I. Tổng quan đề tài</li>
  <li><span aria-hidden="true"></span>II. Cơ sở lý thuyết và điều khiển</li>
  <li><span aria-hidden="true"></span>III. Thiết kế hệ thống</li>
  <li><span aria-hidden="true"></span>IV. Thực nghiệm và đánh giá</li>
  <li><span aria-hidden="true"></span>V. Kết luận, hạn chế và hướng phát triển</li>
</ol>

---

class: presentation-reference goals-slide
---

<p class="section">I. Tổng quan đề tài</p>

# Mục tiêu nghiên cứu

<ul class="goals">
  <li><img src="./assets/presentation/goal-quadrotor.png" alt="" /><span>Nghiên cứu, thiết kế bộ điều khiển cân bằng quadrotor nhằm ổn định<br>góc roll và pitch gần tư thế nằm ngang.</span></li>
  <li><img src="./assets/presentation/goal-tracking.png" alt="" /><span>Giảm sai lệch giữa góc mong muốn và góc phản hồi.</span></li>
  <li><img src="./assets/presentation/goal-oscillation.png" alt="" /><span>Hạn chế dao động của thân máy bay khi điều chỉnh tư thế.</span></li>
  <li><img src="./assets/presentation/goal-recovery.png" alt="" /><span>Đưa máy bay trở lại tư thế mong muốn sau khi chịu nhiễu.</span></li>
</ul>

---

class: presentation-reference thrust-slide
---

<p class="section">II. Cơ sở lý thuyết và điều khiển</p>

# 1. Nguyên lý tạo lực đẩy và mômen

<div class="columns thrust">
<div class="thrust-figure">
<figure>
  <img src="./assets/report/body-axes.png" alt="Bốn rôto nhìn từ trên cùng các trục thân" />
  <figcaption>Hệ trục thân và chiều quay của bốn rôto</figcaption>
</figure>

<p class="key"><var>fᵢ</var> là lực đẩy của rôto <var>i</var> (N).<br><var>c<sub>T</sub></var> là hệ số lực đẩy (N·s²/rad²).<br><var>Ωᵢ</var> là tốc độ góc của rôto <var>i</var> (rad/s).<br><var>x<sub>B</sub>, y<sub>B</sub>, z<sub>B</sub></var> lần lượt hướng trước, phải, xuống.</p>

</div>
<div>

Trong miền làm việc gần tĩnh, lực đẩy của mỗi rôto<br>tỉ lệ với bình phương tốc độ quay theo hệ thức $f_i = c_T\Omega_i^2$.

Khi lực đẩy ở hai phía của một trục khác nhau, các mômen quanh trục đó không còn triệt tiêu nhau.

| Mômen            | Nguyên lý tạo mômen                                                                                                           |
| ---------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| Roll ($\tau_x$)  | Chênh lệch lực đẩy giữa bên trái (3, 4) và bên phải (1, 2) làm máy bay nghiêng sang bên.                                      |
| Pitch ($\tau_y$) | Chênh lệch lực đẩy giữa phía trước (1, 4) và phía sau (2, 3) làm máy bay chúc hoặc ngóc mũi.                                  |
| Yaw ($\tau_z$)   | Hai cặp rôto (1, 3) và (2, 4) quay ngược chiều nhau. Chênh lệch mômen phản lực giữa hai cặp làm máy bay quay quanh trục đứng. |

</div>
</div>

---

<p class="section">II. Cơ sở lý thuyết và điều khiển</p>

# Mô hình động lực học của roll và pitch

<div class="columns theory">
<div>

Mô hình được tuyến tính hóa quanh trạng thái bay treo với góc nghiêng và vận tốc góc nhỏ.

$$
\begin{aligned}
J_x\ddot{\phi} &= \tau_x + d_x \\
J_y\ddot{\theta} &= \tau_y + d_y
\end{aligned}
$$

<ul class="key">
  <li><var>φ, θ</var> · góc roll, pitch (rad)</li>
  <li><var>φ̈, θ̈</var> · gia tốc góc (rad/s²)</li>
  <li><var>Jₓ, Jᵧ</var> · mômen quán tính (kg·m²)</li>
  <li><var>τₓ, τᵧ</var> · mômen điều khiển (N·m)</li>
  <li><var>dₓ, dᵧ</var> · mômen nhiễu (N·m)</li>
</ul>

<p class="takeaway">Với cùng mômen, trục có mômen quán tính lớn hơn sẽ thay đổi vận tốc góc chậm hơn.</p>

</div>
<figure>
  <img src="./assets/report/body-axes.png" alt="Hệ trục thân của quadrotor" />
  <figcaption>Hai trục điều khiển <var>x<sub>B</sub></var> và <var>y<sub>B</sub></var>.</figcaption>
</figure>
</div>

---

<p class="section">II. Cơ sở lý thuyết và điều khiển</p>

# Cấu trúc điều khiển xếp tầng

<figure class="diagram cascade">
  <img src="./assets/report/cascade.png" alt="Các vòng tư thế, vận tốc góc và đường phản hồi của quadrotor" />
</figure>

| Thành phần             | Chức năng                                                      |
| ---------------------- | -------------------------------------------------------------- |
| Vòng tư thế            | Tính vận tốc góc đặt từ sai lệch tư thế.                       |
| Vòng vận tốc góc       | Tính mômen yêu cầu từ vận tốc góc đặt và vận tốc góc phản hồi. |
| Động lực học quadrotor | Mô tả sự thay đổi góc và vận tốc góc dưới tác dụng của mômen.  |
| Đo và ước lượng        | Cung cấp góc và vận tốc góc phản hồi cho hai vòng.             |

<!--
φd, θd là góc đặt và φ̂, θ̂ là góc ước lượng của roll và pitch (rad).
eα là vectơ sai lệch tư thế (rad).
pd, qd là vận tốc góc đặt và p̂, q̂ là vận tốc góc phản hồi (rad/s).
eν là vectơ sai lệch vận tốc góc (rad/s).
τx*, τy* là mômen yêu cầu quanh trục x, y (N·m).
y = (φ, θ, p, q) gồm góc roll, pitch và vận tốc góc quanh hai trục x, y.
-->

---

class: presentation-reference equipment-slide
---

<p class="section">III. Thiết kế hệ thống</p>

# 1. Lựa chọn thiết bị cho hệ thống

| STT | Tên thiết bị            | Mã hiệu / thông số      |
| --- | ----------------------- | ----------------------- |
| 1   | Khung quadrotor         | F450, đường chéo 450 mm |
| 2   | Động cơ không chổi than | A2212/10T 1400 KV       |
| 3   | Cánh quạt hai lá        | 9 inch, 2 CW và 2 CCW   |
| 4   | Bộ điều tốc             | ESC 30 A                |
| 5   | Pin LiPo                | 3S1P, 11,1 V, 5200 mAh  |
| 6   | Vi điều khiển           | STM32F103VET6           |
| 7   | Cảm biến quán tính      | BMI160                  |
| 8   | Tay điều khiển          | T20 V2                  |
| 9   | Bộ thu tín hiệu         | ExpressLRS Nano 2,4 GHz |

---

<p class="section">III. Thiết kế hệ thống</p>

# Cấu trúc hệ thống điện

<figure class="hero-figure system">
  <img src="./assets/report/electrical-system.png" alt="Khối nguồn cấp cho khối điều khiển và khối cơ cấu chấp hành. Khối điều khiển gửi PWM tới cơ cấu chấp hành." />
</figure>

---

<p class="section">III. Thiết kế hệ thống</p>

<script setup>
import powerBlock from '../report/figures/ch03/electrical/power-block.png?url'
import controlBlock from '../report/figures/ch03/electrical/control-block.png?url'
import actuatorBlock from '../report/figures/ch03/electrical/actuator-block.png?url'
</script>

# Sơ đồ nguyên lý mạch điện

<div class="columns three schematics">
<figure>
  <div class="power-images">
    <div><img :src="powerBlock" alt="Ngõ vào pin LiPo" /></div>
    <div><img :src="powerBlock" alt="Tụ lọc ở đường nguồn 5 V" /></div>
  </div>
  <figcaption>Khối nguồn</figcaption>
</figure>
<figure>
  <img :src="controlBlock" alt="Sơ đồ nguyên lý khối điều khiển" />
  <figcaption>Khối điều khiển</figcaption>
</figure>
<figure>
  <img :src="actuatorBlock" alt="Sơ đồ kết nối bốn ESC và động cơ" />
  <figcaption>Khối cơ cấu chấp hành</figcaption>
</figure>
</div>

---

<p class="section">III. Thiết kế hệ thống</p>

<script setup>
import controlPcb from '../report/figures/ch03/electrical/control-pcb-render.png?url'
import controlAssembly from '../report/figures/ch03/assembly/bodieukhien.jpg?url'
</script>

# Thiết kế mạch in và lắp ráp cụm điều khiển

<div class="columns gallery">
<figure>
  <img :src="controlPcb" alt="Mặt trên PCB điều khiển dựng bằng KiCad" />
  <figcaption>Mặt trên PCB điều khiển · Mô hình 3D KiCad</figcaption>
</figure>
<figure>
  <img :src="controlAssembly" alt="Cụm điều khiển thực tế trên bo mạch lỗ" />
  <figcaption>Cụm điều khiển trên bo mạch lỗ</figcaption>
</figure>
</div>

---

<p class="section">III. Thiết kế hệ thống</p>

# Vòng vận tốc góc và phản hồi bão hòa

<figure class="diagram loops">
  <img src="./assets/report/rate-loop.png" alt="Vòng PID vận tốc góc với bộ lọc nhánh D và phản hồi mômen còn thiếu" />
</figure>

- Vòng vận tốc góc tính mômen yêu cầu từ sai lệch vận tốc góc.
- Bộ lọc thông thấp ở nhánh D giảm nhiễu do phép vi phân khuếch đại.
- Bộ điều khiển dừng tích phân nếu bước cập nhật làm tăng mức bão hòa.

<!--
ωd, ωf là vận tốc góc đặt và vận tốc góc đã lọc (rad/s). Sai lệch e = ωd − ωf.
Δt là thời gian giữa hai lần cập nhật liên tiếp (s).
Δωf/Δt là gia tốc góc trước lọc nhánh D. df là gia tốc góc sau lọc (rad/s²).
sat(·) giới hạn mômen yêu cầu.
τ* là mômen yêu cầu (N·m). T* là tổng lực đẩy yêu cầu (N).
fa là vectơ lực đẩy sau phân bổ (N).
rτ,k−1 là mômen còn thiếu ở mẫu trước (N·m), với k là chỉ số mẫu hiện tại.
-->

---

<p class="section">III. Thiết kế hệ thống</p>

# Vòng tư thế

<figure class="diagram loops">
  <img src="./assets/report/attitude-loop.png" alt="Sơ đồ ước lượng tư thế và liên kết giữa vòng tư thế với vòng vận tốc góc" />
</figure>

- Bộ lọc bù ước lượng tư thế từ dữ liệu của cảm biến BMI160.
- Vòng tư thế nhân hai thành phần của vectơ sai lệch nghiêng với hệ số tỉ lệ.
- Vòng vận tốc góc nhận vận tốc góc đặt đã giới hạn trên từng trục.

<!--
φd, θd là góc roll và pitch đặt (rad).
etilt,xy là sai lệch nghiêng theo hai trục. KP,góc là hệ số tỉ lệ vòng tư thế (s⁻¹).
ωd,xy và ωd,z là vận tốc góc đặt trên các trục roll, pitch, yaw (rad/s).
τ* là vectơ mômen yêu cầu (N·m).
a là gia tốc (m/s²), ω là vận tốc góc (rad/s).
Chỉ số m, B, f chỉ dữ liệu đo, dữ liệu đã đổi về hệ trục thân và dữ liệu sau lọc.
q là quaternion biểu diễn tư thế.
-->

---

<p class="section">III. Thiết kế hệ thống</p>

# Lưu đồ thuật toán điều khiển

<div class="columns gallery flowcharts">
<figure>
  <img src="./assets/report/imu-flow.png" alt="Lưu đồ xử lý mẫu IMU và ước lượng tư thế" />
  <figcaption>Xử lý mẫu IMU và ước lượng tư thế</figcaption>
</figure>
<figure>
  <img src="./assets/report/control-flow.png" alt="Lưu đồ tính toán điều khiển và cập nhật PWM" />
  <figcaption>Tính toán điều khiển và cập nhật PWM</figcaption>
</figure>
</div>

---

<p class="section">III. Thiết kế hệ thống</p>

<script setup>
import assembledQuadrotor from '../report/figures/ch03/assembly/sanphamhoanthien.jpg?url'
</script>

# Tích hợp mô hình quadrotor

<figure class="hero-figure aircraft">
  <img :src="assembledQuadrotor" alt="Quadrotor F450 sau khi lắp ráp, bên cạnh tay điều khiển" />
  <figcaption>Quadrotor F450 sau khi lắp ráp</figcaption>
</figure>

---

<p class="section">IV. Thực nghiệm và đánh giá</p>

# Phương pháp thực nghiệm

<p class="lead">Ghi lại góc đặt và góc ước lượng trong quá trình thử. So sánh hai đường góc theo thời gian và dùng RMSE để định lượng sai lệch.</p>

<div class="equation-card">

$$
\mathrm{RMSE} = \sqrt{\frac{1}{N} \sum_{i=1}^{N} (y_i - r_i)^2}
$$

<p><var>N</var> là số mẫu, <var>yᵢ</var> là góc ước lượng và <var>rᵢ</var> là góc đặt tại mẫu thứ <var>i</var>.</p>
</div>

---

<p class="section">IV. Thực nghiệm và đánh giá</p>

# Video thực nghiệm

<SlidevVideo controls autoreset="slide" preload="metadata" poster="/media/flight-poster.png" class="flight-video">
  <source src="/media/flight.mp4" type="video/mp4">
</SlidevVideo>

---

<p class="section">IV. Thực nghiệm và đánh giá</p>

# Đáp ứng roll và pitch khi thay đổi góc đặt

<div class="columns results">
<figure>
  <img src="./assets/report/flight-response.png" alt="Góc roll, góc pitch, tín hiệu điều khiển bốn động cơ và mức ga trong đoạn bay 10 giây" />
</figure>
<div class="result-summary">
  <h2>RMSE góc</h2>
  <p>Roll <strong>3,49°</strong></p>
  <p>Pitch <strong>2,47°</strong></p>
  <p class="takeaway">Cả hai góc ước lượng trở về gần 0° ở cuối đoạn bay 10 giây.</p>
</div>
</div>

<!--
Đồ thị và hai giá trị RMSE lấy từ báo cáo, mục Đánh giá kết quả và hạn chế.
Hai ô trên lần lượt là góc roll và pitch, gồm góc ước lượng và góc đặt.
Ô dưới biểu diễn tín hiệu điều khiển chuẩn hóa của bốn động cơ và mức ga.
-->

---

<p class="section">V. Kết luận</p>

# Kết quả, hạn chế và hướng phát triển

<div class="columns three findings">
<section>

## Kết quả đạt được

- Xây dựng mô hình toán học và mô phỏng quadrotor.
- Thiết kế, chế tạo và tích hợp phần cứng.
- Phát triển phần mềm nhúng và thuật toán điều khiển cân bằng.
- Thực nghiệm giữ cân bằng và bám góc đặt.

</section>
<section>

## Hạn chế

- Đáp ứng còn hạn chế khi thay đổi tư thế nhanh.
- Khả năng chống nhiễu và thích nghi với môi trường chưa được đánh giá đầy đủ.
- Điều kiện và phạm vi thử nghiệm còn giới hạn.
- Hệ thống còn phụ thuộc vào người vận hành.

</section>
<section>

## Hướng phát triển

- Cải tiến thuật toán để nâng cao độ ổn định và khả năng đáp ứng.
- Tối ưu phần cứng để tăng độ tin cậy.
- Thử nghiệm với nhiều điều kiện môi trường và tải trọng.
- Phát triển chức năng giữ độ cao, giữ vị trí và bay tự động.

</section>
</div>

---

layout: cover
class: ceremony campus
---

<img class="brand" src="/media/haui.png" alt="Logo Đại học Công nghiệp Hà Nội" />

<div class="institution">
  <p>Trường Cơ khí - Ô tô · Khoa Cơ điện tử</p>
</div>

# Cảm ơn quý hội đồng<br>đã chú ý lắng nghe!
