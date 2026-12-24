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

<!--
**Thời lượng gợi ý · 10 giây**

Kính thưa quý thầy cô trong Hội đồng, nhóm em xin phép bắt đầu phần trình bày đồ án tốt nghiệp ngành Công nghệ kỹ thuật cơ điện tử.
-->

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

<!--
**Thời lượng gợi ý · 25 giây**

Đề tài của nhóm em là “Nghiên cứu, thiết kế bộ điều khiển cân bằng Quadrotor”, dưới sự hướng dẫn của Tiến sĩ Phạm Tiến Hùng. Nhóm gồm Nguyễn Hữu Lâm Khang, Nguyễn Văn Nam và Vũ Viết Quân. Trong đồ án này, nhóm xây dựng bộ điều khiển trên STM32, tích hợp lên mô hình bốn rôto và đánh giá bằng dữ liệu bay thực tế.
-->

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

<!--
**Thời lượng gợi ý · 15 giây**

Nhóm em sẽ bắt đầu từ mục tiêu và nguyên lý điều khiển, sau đó trình bày phần cứng và thuật toán. Cuối cùng, nhóm sẽ chiếu video, phân tích dữ liệu bay và nêu những phần cần phát triển tiếp.
-->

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

<!--
**Thời lượng gợi ý · 30 giây**

Nhóm tập trung vào hai góc. Roll là góc nghiêng sang hai bên, còn pitch là góc chúc hoặc ngóc mũi. Khi hai góc đặt bằng không, bộ điều khiển cần duy trì thân máy gần tư thế nằm ngang. Khi người điều khiển đổi góc đặt hoặc có tác động làm thân máy lệch đi, mục tiêu là đưa góc về mức mong muốn và hạn chế dao động trong quá trình hiệu chỉnh. Để làm được việc đó, trước hết cần biết bốn rôto tạo mômen như thế nào.
-->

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

<!--
**Thời lượng gợi ý · 35 giây**

*Chỉ vào sơ đồ bốn rôto khi nói về hai cặp trước–sau và trái–phải.*

Trên hình, các trục thân lần lượt hướng về trước, sang phải và xuống dưới. Trong mô hình gần tĩnh, lực đẩy của một rôto tỉ lệ với bình phương tốc độ quay. Muốn thay đổi roll, ta tạo chênh lệch lực đẩy giữa bên trái và bên phải. Với pitch, ta tạo chênh lệch giữa phía trước và phía sau. Riêng yaw đến từ chênh lệch mômen phản lực của hai cặp rôto quay ngược chiều. Từ các mômen này, ta có thể mô tả thân máy sẽ quay nhanh lên hay chậm đi như thế nào.
-->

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

<!--
**Thời lượng gợi ý · 30 giây**

Nhóm tuyến tính hóa mô hình quanh trạng thái bay treo, khi góc nghiêng và vận tốc góc đều nhỏ. Trong hai phương trình trên slide, tổng mômen điều khiển và mômen nhiễu quyết định gia tốc góc qua mômen quán tính của từng trục. Nghĩa là với cùng mômen, trục có quán tính lớn hơn sẽ thay đổi vận tốc góc chậm hơn. Đây là cơ sở để thiết kế hai vòng phản hồi cho góc và vận tốc góc.
-->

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
**Thời lượng gợi ý · 40 giây**

*Chỉ theo sơ đồ từ góc đặt qua hai vòng, rồi quay lại theo đường phản hồi.*

Giả sử người lái đặt một góc roll sang phải. Vòng tư thế so sánh tư thế đặt với tư thế ước lượng để xác định máy bay cần quay nhanh tới mức nào. Vòng vận tốc góc so sánh tốc độ quay yêu cầu với tốc độ quay phản hồi, rồi tính mức hiệu chỉnh đưa xuống khâu phân bổ cho động cơ. Khi thân máy tiến gần góc đặt, vòng ngoài giảm vận tốc góc yêu cầu. Như vậy, vòng ngoài quyết định cần quay nhanh bao nhiêu, còn vòng trong thực hiện yêu cầu đó qua lực đẩy của bốn rôto.

**Ghi chú tham khảo**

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

<!--
**Thời lượng gợi ý · 25 giây**

Nhóm dùng khung F450 có đường chéo 450 mi-li-mét. Cụm tạo lực đẩy gồm bốn động cơ không chổi than, cánh 9 inch, bốn ESC 30 ampe và pin LiPo 3S. Phần điều khiển dùng STM32F103VET6 để xử lý dữ liệu từ cảm biến BMI160. Lệnh của người lái đi từ tay T20 V2 qua bộ thu ExpressLRS tới STM32.
-->

---

<p class="section">III. Thiết kế hệ thống</p>

# Cấu trúc hệ thống điện

<figure class="hero-figure system">
  <img src="./assets/report/electrical-system.png" alt="Khối nguồn cấp cho khối điều khiển và khối cơ cấu chấp hành. Khối điều khiển gửi PWM tới cơ cấu chấp hành." />
</figure>

<!--
**Thời lượng gợi ý · 25 giây**

*Chỉ đường cấp điện trước, rồi chỉ đường tín hiệu PWM.*

Sơ đồ này có hai đường chính. Về nguồn, pin cấp điện cho bốn ESC và mạch BEC trên một ESC đưa nguồn 5 vôn về cụm điều khiển. Về tín hiệu, STM32 gửi bốn kênh PWM riêng đến bốn ESC. Các khối dùng chung đường GND để tín hiệu có cùng mức tham chiếu. Trang tiếp theo cho thấy các kết nối này trên sơ đồ nguyên lý.
-->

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

<!--
**Thời lượng gợi ý · 30 giây**

Ở khối nguồn bên trái, đường 5 vôn có tụ lọc và DevKit cấp 3,3 vôn cho BMI160. Ở khối điều khiển giữa slide, STM32 đọc cảm biến qua SPI, nhận lệnh từ bộ thu qua UART và lưu nhật ký bay vào bộ nhớ Flash. Ở khối chấp hành bên phải, mỗi ESC nhận một tín hiệu PWM rồi điều khiển ba pha của động cơ tương ứng. Bốn kênh riêng cho phép bộ điều khiển thay đổi lực đẩy theo từng rôto.
-->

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

<!--
**Thời lượng gợi ý · 20 giây**

Hình trái là mô hình 3D của thiết kế bo đế trên KiCad, với vị trí cho DevKit, cảm biến và các đầu nối. Hình phải là cụm điều khiển mà nhóm đã lắp và dùng trong thực nghiệm. Cụm thực tế được hàn trên bo mạch lỗ theo sơ đồ nguyên lý.
-->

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
**Thời lượng gợi ý · 40 giây**

Vòng trong dùng PID. Hai nhánh P và I dựa trên chênh lệch giữa vận tốc góc đặt và vận tốc góc phản hồi. Nhánh D tính từ sự thay đổi của vận tốc góc đo, rồi qua bộ lọc thông thấp để giảm ảnh hưởng của nhiễu do phép vi phân khuếch đại. Khi đầu ra chạm giới hạn hoặc bộ phân bổ báo còn thiếu mômen ở mẫu trước, bộ điều khiển giữ nguyên giá trị tích phân nếu cập nhật tiếp sẽ làm tăng bão hòa. Cách này hạn chế tích lũy trong lúc hệ thống đã chạm giới hạn điều khiển.

**Ghi chú tham khảo**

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
**Thời lượng gợi ý · 35 giây**

Bộ lọc bù dùng con quay của BMI160 để theo dõi thay đổi tư thế. Khi mẫu gia tốc phù hợp để xác định hướng trọng lực, gia tốc kế cung cấp thông tin giúp hiệu chỉnh độ trôi. Vòng tư thế so sánh hướng nghiêng hiện tại với hướng nghiêng mong muốn, lấy hai thành phần sai lệch cho roll và pitch rồi nhân với hệ số tỉ lệ. Vận tốc góc đặt được giới hạn trên từng trục trước khi chuyển xuống vòng PID vừa trình bày.

**Ghi chú tham khảo**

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

<!--
**Thời lượng gợi ý · 40 giây**

*Lần lượt chỉ lưu đồ bên trái và bên phải.*

Bên trái là đường phản hồi. Mẫu BMI160 hợp lệ được đổi đơn vị, đưa về hệ trục thân, hiệu chuẩn và lọc để lấy vận tốc góc và ước lượng tư thế. Bên phải là đường điều khiển. Firmware kiểm tra dữ liệu phản hồi và tín hiệu từ bộ thu, sau đó tính vận tốc góc đặt và mức hiệu chỉnh. Bộ phân bổ Quad X kết hợp mức hiệu chỉnh với mức ga để tính đầu ra cho bốn động cơ. Cuối cùng, firmware kiểm tra điều kiện cho phép chạy động cơ trước khi áp dụng lệnh PWM đã tính.
-->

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

<!--
**Thời lượng gợi ý · 15 giây**

Đây là mô hình F450 sau khi lắp ráp. Cụm điều khiển trên khung nhận lệnh từ tay điều khiển, tự hiệu chỉnh tư thế và ghi dữ liệu trong lúc bay. Nhóm dùng dữ liệu đó để đánh giá khả năng giữ cân bằng và bám góc.
-->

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

<!--
**Thời lượng gợi ý · 30 giây**

Khi bay, nhóm ghi góc đặt và góc ước lượng rồi so sánh hai đường theo thời gian. Để có một con số cho từng trục, nhóm lấy chênh lệch ở mỗi mẫu, bình phương, tính trung bình rồi lấy căn. Kết quả RMSE được tính bằng độ. Trong phép thử này, phản hồi tư thế lấy từ bộ ước lượng trên máy bay. Vì vậy, RMSE biểu thị độ lệch giữa góc ước lượng và góc đặt.
-->

---

<p class="section">IV. Thực nghiệm và đánh giá</p>

# Video thực nghiệm

<SlidevVideo controls autoreset="slide" preload="metadata" poster="/media/flight-poster.png" class="flight-video">
  <source src="/media/flight.mp4" type="video/mp4">
</SlidevVideo>

<!--
**Thời lượng gợi ý · 10 giây lời dẫn + 1 phút 50 giây video**

Sau đây là video bay thử của mô hình. Mời quý thầy cô quan sát tư thế thân máy trong quá trình bay.

*Bấm phát video sau câu dẫn. Khi video kết thúc, chuyển sang đồ thị.*
-->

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
**Thời lượng gợi ý · 55 giây**

*Chỉ hai ô góc phía trên, sau đó chỉ ô tín hiệu động cơ và mức ga phía dưới.*

Đồ thị này là đoạn dữ liệu 10 giây trong một lượt bay. Hai ô trên cho thấy góc đặt và góc ước lượng của roll và pitch. Có thể thấy pitch thay đổi trước, sau đó là roll. Góc ước lượng bám theo xu hướng của góc đặt, đồng thời có những đoạn lệch rõ khi lệnh thay đổi nhanh. Ô dưới cho thấy tín hiệu điều khiển của bốn động cơ thay đổi theo thời gian cùng với mức ga.

Tính trên cả đoạn này, RMSE của roll là 3,49 độ và của pitch là 2,47 độ. Cuối đoạn, khi góc đặt trở về không, cả hai góc ước lượng cũng trở về gần không. Để bổ sung, trong đoạn giữ cân bằng 3 giây của cùng lượt bay, RMSE lần lượt là 0,50 độ cho roll và 0,47 độ cho pitch.

**Ghi chú tham khảo**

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

<!--
**Thời lượng gợi ý · 45 giây**

Qua đồ án, nhóm đã xây dựng mô hình toán và mô phỏng, tích hợp phần cứng, lập trình bộ điều khiển trên STM32 và thử bay trên mô hình F450. Dữ liệu bay cho thấy hệ thống duy trì được tư thế gần nằm ngang và bám theo các thay đổi góc đặt trong lượt thử.

Khi lệnh đổi nhanh, sai lệch còn đáng kể. Khả năng chống nhiễu mới được khảo sát trong phạm vi thử nghiệm hiện có, và mức ga trong lúc bay vẫn do người lái điều khiển. Hướng tiếp theo của nhóm là cải thiện đáp ứng, tăng độ tin cậy của phần cứng và mở rộng thử nghiệm với nhiều điều kiện và tải trọng. Sau đó có thể phát triển thêm chức năng giữ độ cao, giữ vị trí và bay tự động.
-->

---
layout: cover
class: ceremony campus
---

<img class="brand" src="/media/haui.png" alt="Logo Đại học Công nghiệp Hà Nội" />

<div class="institution">
  <p>Trường Cơ khí - Ô tô · Khoa Cơ điện tử</p>
</div>

# Cảm ơn quý hội đồng<br>đã chú ý lắng nghe!

<!--
**Thời lượng gợi ý · 10 giây**

Phần trình bày của nhóm em xin kết thúc tại đây. Nhóm em cảm ơn quý thầy cô đã lắng nghe và xin tiếp nhận câu hỏi của Hội đồng.
-->
