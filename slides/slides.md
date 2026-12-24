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

Đề tài của nhóm em là “Nghiên cứu, thiết kế bộ điều khiển cân bằng Quadrotor”, do Tiến sĩ Phạm Tiến Hùng hướng dẫn. Nhóm gồm Nguyễn Hữu Lâm Khang, Nguyễn Văn Nam và Vũ Viết Quân. Nhóm em đã phát triển bộ điều khiển cân bằng Quadroto tích hợp trên STM32 trên khung F450 và đánh giá bằng dữ liệu thu được trong lúc bay.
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

Trước hết, nhóm em sẽ trình bày cách quadrotor giữ cân bằng. Tiếp theo là cách nhóm đưa bộ điều khiển lên mô hình thực tế. Ở phần cuối, nhóm sẽ chiếu video và dùng dữ liệu bay để đánh giá kết quả.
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

Khi người lái đưa cần điều khiển về giữa, nhóm muốn thân máy trở về gần tư thế nằm ngang. Để làm được việc đó, bộ điều khiển phải xử lý hai góc. Roll là góc nghiêng sang trái hoặc phải. Pitch là góc chúc hoặc ngóc mũi. Khi người lái gạt cần hoặc thân máy bị lệch, bộ điều khiển cần đưa hai góc về giá trị mong muốn và hạn chế dao động trong lúc hiệu chỉnh. Vậy bốn rôto tạo ra chuyển động hiệu chỉnh đó như thế nào?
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

*Chỉ hai phía trái và phải, rồi chỉ hai phía trước và sau trên hình.*

Ví dụ, nếu thay đổi lực đẩy bên trái so với bên phải, ta tạo được mômen làm thân máy nghiêng sang một bên. Với pitch, ta làm tương tự giữa phía trước và phía sau để máy chúc hoặc ngóc mũi. Trong mô hình gần tĩnh, lực đẩy của mỗi rôto tỉ lệ với bình phương tốc độ quay. Riêng chuyển động yaw quanh trục đứng đến từ chênh lệch mômen phản lực của hai cặp rôto quay ngược chiều. Phần tiếp theo xét mômen quanh hai trục roll và pitch.
-->

---

<p class="section">II. Cơ sở lý thuyết và điều khiển</p>

# 2. Mô hình động lực học phục vụ điều khiển roll và pitch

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

Nhóm xét vùng gần trạng thái bay treo, khi góc nghiêng và vận tốc góc đều nhỏ. Khi đó, ta có thể dùng hai phương trình trên slide để mô tả gần đúng chuyển động roll và pitch. Tổng mômen điều khiển và mômen nhiễu làm thay đổi vận tốc góc. Với cùng một mômen, trục có quán tính lớn hơn sẽ thay đổi vận tốc góc chậm hơn. Để đưa hai góc này vào vòng phản hồi, nhóm ước lượng tư thế từ dữ liệu IMU.
-->

---

<p class="section">II. Cơ sở lý thuyết và điều khiển</p>

# 3. Ước lượng tư thế bằng bộ lọc bù phi tuyến Mahony

<div class="columns diagram-with-key">
<figure class="diagram">
  <img src="./assets/report/mahony-filter.png" alt="Bộ lọc Mahony dùng sai lệch hướng xuống để hiệu chỉnh vận tốc góc và cập nhật quaternion" />
  <figcaption>Sơ đồ bộ lọc bù phi tuyến Mahony</figcaption>
</figure>
<ul class="key">
  <li><var>ω<sub>c</sub></var> là vận tốc góc đã bù lệch tĩnh (rad/s).</li>
  <li><var>ω<sub>o</sub></var> là vận tốc góc sau hiệu chỉnh (rad/s).</li>
  <li><var>v<sub>a</sub></var>, <var>v̂<sub>a</sub></var> là hướng xuống suy ra từ gia tốc kế và hướng xuống dự đoán trong hệ thân.</li>
  <li><var>w<sub>a</sub></var> là trọng số của gia tốc kế, từ 0 đến 1.</li>
  <li><var>e</var> là vectơ sai lệch hướng có trọng số.</li>
  <li><var>k<sub>P</sub></var>, <var>k<sub>I</sub></var> là hệ số tỉ lệ (s⁻¹) và tích phân (s⁻²).</li>
  <li><var>b̂<sub>r</sub></var> là độ lệch dư ước lượng (rad/s).</li>
  <li><var>q̂</var> là quaternion tư thế ước lượng.</li>
  <li><var>R̂</var> là ma trận quay từ hệ thân sang NED.</li>
  <li><var>e<sub>3</sub></var> là vectơ đơn vị hướng xuống trong hệ NED.</li>
</ul>
</div>

- Dùng gia tốc kế chỉnh vận tốc góc khi số đo đủ tin cậy.
- Tích phân vận tốc góc đã hiệu chỉnh để cập nhật tư thế.

<!--
**Thời lượng gợi ý · 30 giây**

Con quay đo vận tốc góc để theo dõi thay đổi tư thế. Bộ lọc so sánh hướng xuống dự đoán từ quaternion hiện tại với hướng suy ra từ gia tốc kế. Khi gia tốc kế cho mẫu đủ tin cậy, sai lệch giữa hai hướng được dùng để hiệu chỉnh vận tốc góc và ước lượng độ lệch dư. Sau đó bộ lọc dùng vận tốc góc đã hiệu chỉnh để cập nhật quaternion. Hai vòng điều khiển sử dụng góc và vận tốc góc phản hồi từ khối đo và ước lượng.
-->

---

<p class="section">II. Cơ sở lý thuyết và điều khiển</p>

# 4. Cấu trúc điều khiển xếp tầng

<div class="columns diagram-with-key">
<figure class="diagram">
  <img src="./assets/report/cascade.png" alt="Các vòng tư thế, vận tốc góc và đường phản hồi của quadrotor" />
  <figcaption>Sơ đồ nguyên lý điều khiển xếp tầng cho roll và pitch</figcaption>
</figure>
<ul class="key">
  <li><var>φ<sub>d</sub>, θ<sub>d</sub></var> và <var>φ̂, θ̂</var> là góc đặt và góc ước lượng của roll và pitch (rad).</li>
  <li><var>e<sub>α</sub></var> là vectơ sai lệch tư thế (rad).</li>
  <li><var>p<sub>d</sub>, q<sub>d</sub></var> và <var>p̂, q̂</var> là vận tốc góc đặt và phản hồi (rad/s).</li>
  <li><var>e<sub>ν</sub></var> là vectơ sai lệch vận tốc góc (rad/s).</li>
  <li><var>τ<sub>x</sub>*, τ<sub>y</sub>*</var> là mômen yêu cầu quanh trục x, y (N·m).</li>
  <li><var>y = (φ, θ, p, q)</var> gồm góc roll, pitch và vận tốc góc quanh trục x, y.</li>
</ul>
</div>

| Thành phần             | Chức năng                                                      |
| ---------------------- | -------------------------------------------------------------- |
| Vòng tư thế            | Tính vận tốc góc đặt từ sai lệch tư thế.                       |
| Vòng vận tốc góc       | Tính mômen yêu cầu từ vận tốc góc đặt và vận tốc góc phản hồi. |
| Động lực học quadrotor | Mô tả sự thay đổi góc và vận tốc góc dưới tác dụng của mômen.  |
| Đo và ước lượng        | Cung cấp góc và vận tốc góc phản hồi cho hai vòng.             |

<!--
**Thời lượng gợi ý · 40 giây**

*Chỉ lần lượt góc đặt, hai vòng điều khiển và đường phản hồi.*

Giả sử người lái muốn máy nghiêng sang phải. Vòng ngoài so sánh tư thế mong muốn với tư thế ước lượng, rồi tính xem máy cần quay nhanh đến mức nào. Vòng trong lấy tốc độ quay yêu cầu đó, so với tốc độ quay đo được và tính mức hiệu chỉnh cho động cơ. Khi thân máy tiến gần góc đặt, vòng ngoài giảm tốc độ quay yêu cầu. Chẳng hạn, khi người lái đưa góc đặt về không, hai vòng phối hợp để kéo máy về gần tư thế nằm ngang và giảm tốc độ quay khi máy tiến gần tư thế đó.

-->

---

class: presentation-reference chapter-slide
---

<p class="chapter-number">Chương III</p>

# Thiết kế hệ thống

<img class="chapter-photo" src="./assets/presentation/chapter-campus.png" alt="Khuôn viên Đại học Công nghiệp Hà Nội" />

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
Đầu tiên đến với phần lựa chọn thiết bị cho hệ thống
-->

---

<p class="section">III. Thiết kế hệ thống</p>

# 2.1. Cấu trúc hệ thống điện

<figure class="hero-figure system">
  <img src="./assets/report/electrical-system.png" alt="Khối nguồn cấp cho khối điều khiển và khối cơ cấu chấp hành. Khối điều khiển gửi PWM tới cơ cấu chấp hành." />
  <figcaption>Sơ đồ khối hệ thống điện</figcaption>
</figure>

<!--
**Thời lượng gợi ý · 25 giây**

*Chỉ đường cấp điện trước và đường PWM sau.*

Từ pin, điện được cấp cho phần công suất để chạy động cơ và cho phần điều khiển để xử lý dữ liệu. Khi chương trình tính xong tín hiệu điều khiển, tín hiệu điều khiển được gửi đến ESC qua PWM. ESC sẽ điều khiển trực tiếp động cơ
-->

---

<p class="section">III. Thiết kế hệ thống</p>

<script setup>
import powerBlock from '../report/figures/ch03/electrical/power-block.png?url'
import controlBlock from '../report/figures/ch03/electrical/control-block.png?url'
import actuatorBlock from '../report/figures/ch03/electrical/actuator-block.png?url'
</script>

# 2.2. Sơ đồ nguyên lý mạch điện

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

*Chỉ ba hình từ trái sang phải.*

Ở bên trái là khối nguồn. Đây là pin LIPO 3S nguồn cấp chính của hệ thống. Đây BUS 5V được lấy từ chân BEC trên ESC, trên bus có tụ nguồn cho khối điều khiển. Nguồn 3.3V được cấp qua IC ổn áp LDO trên bo mạch STM32.
Ở giữa là khối điều khiển. STM32 đọc cảm biến qua SPI và nhận tín hiệu từ bộ thu ELRS qua UART. Bên dưới là một cầu phân áp được dùng để đo điện áp còn lại của pin, bên cạnh là 2 đèn led nhỏ dùng để bảo trạng thái.
Bên phải là phần chấp hành. Mỗi ESC nhận một kênh PWM và điều khiển ba pha của động cơ tương ứng.
-->

---

<p class="section">III. Thiết kế hệ thống</p>

<script setup>
import controlPcb from '../report/figures/ch03/electrical/control-pcb-render.png?url'
import controlAssembly from '../report/figures/ch03/assembly/bodieukhien.jpg?url'
</script>

# 2.3. Thiết kế mạch in và lắp ráp cụm điều khiển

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

Đây là bo mạch PCB mà nhóm đã thiết kế, tuy nhiên để tăng tốc quá trình phát triển nhóm đã sử dụng bo mạch đục lỗ và hàn các linh kiện lên đó.
-->

---

<p class="section">III. Thiết kế hệ thống</p>

# 3.1. Vòng vận tốc góc và phản hồi bão hòa

<div class="columns diagram-with-key">
<figure class="diagram">
  <img src="./assets/report/rate-loop.png" alt="Vòng PID vận tốc góc với bộ lọc nhánh D và phản hồi mômen còn thiếu" />
  <figcaption>Sơ đồ vòng vận tốc góc</figcaption>
</figure>
<ul class="key">
  <li><var>ω<sub>d</sub>, ω<sub>f</sub></var> là vận tốc góc đặt và đã lọc (rad/s). Sai lệch <var>e = ω<sub>d</sub> − ω<sub>f</sub></var>.</li>
  <li><var>Δt</var> là thời gian giữa hai lần cập nhật (s).</li>
  <li><var>Δω<sub>f</sub>/Δt</var> và <var>d<sub>f</sub></var> là gia tốc góc trước và sau lọc nhánh D (rad/s²).</li>
  <li><var>sat(·)</var> giới hạn mômen yêu cầu.</li>
  <li><var>τ*</var> là mômen yêu cầu (N·m). <var>T*</var> là tổng lực đẩy yêu cầu (N).</li>
  <li><var>f<sub>a</sub></var> là vectơ lực đẩy sau phân bổ (N).</li>
  <li><var>r<sub>τ,k−1</sub></var> là mômen còn thiếu (N·m) ở mẫu trước mẫu hiện tại <var>k</var>.</li>
</ul>
</div>

- Vòng vận tốc góc tính mômen yêu cầu từ sai lệch vận tốc góc.
- Bộ lọc thông thấp ở nhánh D giảm nhiễu do phép vi phân khuếch đại.
- Bộ điều khiển dừng tích phân nếu bước cập nhật làm tăng mức bão hòa.

<!--
**Thời lượng gợi ý · 40 giây**

Ở vòng trong, bộ PID lấy chênh lệch giữa vận tốc góc đặt và vận tốc góc phản hồi để tính mức hiệu chỉnh. Hai thành phần P và I dùng sai lệch này.
Vì thành phần D nhạy cảm với nhiễu nên nhóm đã bổ sung thêm một bộ lọc thông thấp để hạn chế ảnh hưởng.
Khi đầu ra đã chạm giới hạn, hoặc bộ phân bổ báo thiếu mômen ở mẫu trước, phần tích phân được giữ lại nếu cập nhật tiếp sẽ làm bão hòa nặng hơn. Nhờ vậy, sai lệch trong lúc đã hết khả năng hiệu chỉnh sẽ ít làm phần tích phân tích lũy thêm.
-->

---

<p class="section">III. Thiết kế hệ thống</p>

# 3.2. Vòng tư thế

<div class="columns diagram-with-key">
<figure class="diagram">
  <img src="./assets/report/attitude-loop.png" alt="Sơ đồ ước lượng tư thế và liên kết giữa vòng tư thế với vòng vận tốc góc" />
  <figcaption>Sơ đồ vòng tư thế và liên kết với vòng vận tốc góc</figcaption>
</figure>
<ul class="key">
  <li><var>φ<sub>d</sub>, θ<sub>d</sub></var> là góc roll và pitch đặt (rad).</li>
  <li><var>e<sub>tilt,xy</sub></var> là sai lệch nghiêng theo hai trục.</li>
  <li><var>K<sub>P,góc</sub></var> là hệ số tỉ lệ của vòng tư thế (s⁻¹).</li>
  <li><var>ω<sub>d,xy</sub>, ω<sub>d,z</sub></var> là vận tốc góc đặt trên các trục roll, pitch và yaw (rad/s).</li>
  <li><var>τ*</var> là vectơ mômen yêu cầu (N·m).</li>
  <li><var>a</var> là gia tốc (m/s²), <var>ω</var> là vận tốc góc (rad/s).</li>
  <li>Chỉ số <var>m, B, f</var> chỉ dữ liệu đo, dữ liệu trong hệ trục thân và dữ liệu sau lọc.</li>
  <li><var>q</var> là quaternion biểu diễn tư thế.</li>
</ul>
</div>

- Bộ lọc bù ước lượng tư thế từ dữ liệu của cảm biến BMI160.
- Vòng tư thế nhân hai thành phần của vectơ sai lệch nghiêng với hệ số tỉ lệ.
- Vòng vận tốc góc nhận vận tốc góc đặt đã giới hạn trên từng trục.

<!--
**Thời lượng gợi ý · 35 giây**

Vòng ngoài cần biết thân máy đang nghiêng theo hướng nào. Bộ lọc bù dùng con quay của BMI160 để theo dõi những thay đổi nhanh của tư thế. Khi mẫu gia tốc phù hợp để suy ra hướng trọng lực, bộ lọc dùng thêm gia tốc kế để hiệu chỉnh độ trôi. Từ tư thế ước lượng, vòng ngoài tính sai lệch hướng nghiêng so với tư thế đặt. Hai thành phần sai lệch tương ứng với roll và pitch được nhân với hệ số tỉ lệ và giới hạn trước khi chuyển xuống vòng trong.

-->

---

<p class="section">III. Thiết kế hệ thống</p>

# 4. Lưu đồ thuật toán điều khiển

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

*Chỉ lưu đồ xử lý IMU, sau đó chuyển sang lưu đồ cập nhật PWM.*

Bên trái là đường phản hồi. Firmware kiểm tra mẫu BMI160, đổi đơn vị, quy dữ liệu về hệ trục thân, rồi hiệu chuẩn và lọc để có tư thế ước lượng cùng vận tốc góc. Bên phải là đường điều khiển. Sau khi kiểm tra dữ liệu phản hồi và tín hiệu bộ thu, firmware tính vận tốc góc đặt và mức hiệu chỉnh. Bộ phân bổ Quad X kết hợp mức hiệu chỉnh với mức ga để tính mức điều khiển cho từng động cơ. Cuối cùng, firmware kiểm tra điều kiện cho phép chạy động cơ rồi mới cập nhật tín hiệu PWM gửi đến các ESC.
-->

---

<p class="section">III. Thiết kế hệ thống</p>

<script setup>
import assembledQuadrotor from '../report/figures/ch03/assembly/sanphamhoanthien.jpg?url'
</script>

# 5. Tích hợp và hoàn thiện mô hình quadrotor

<figure class="hero-figure aircraft">
  <img :src="assembledQuadrotor" alt="Quadrotor F450 sau khi lắp ráp, bên cạnh tay điều khiển" />
  <figcaption>Quadrotor F450 sau khi lắp ráp</figcaption>
</figure>

<!--
**Thời lượng gợi ý · 15 giây**

Đây là mô hình F450 sau khi lắp ráp. Khi bay, người lái dùng tay điều khiển để thay đổi hướng nghiêng và mức ga, còn STM32 hiệu chỉnh tư thế và ghi lại dữ liệu. Sau đây là cách nhóm dùng dữ liệu đó để đánh giá.
-->

---

class: presentation-reference chapter-slide
---

<p class="chapter-number">Chương IV</p>

# Thực nghiệm và đánh giá

<img class="chapter-photo" src="./assets/presentation/chapter-campus.png" alt="Khuôn viên Đại học Công nghiệp Hà Nội" />

---

<p class="section">IV. Thực nghiệm và đánh giá</p>

# Video thực nghiệm

<SlidevVideo controls autoreset="slide" preload="metadata" poster="/media/flight-poster.png" class="flight-video">
  <source src="/media/flight.mp4" type="video/mp4">
</SlidevVideo>

<!--
**Thời lượng gợi ý · 10 giây dẫn và 1 phút 50 giây chiếu**

Sau đây là video bay thử của mô hình F450. Mời quý thầy cô quan sát góc nghiêng của thân máy khi máy bay di chuyển.

*Bấm phát sau câu dẫn. Khi video kết thúc, chuyển sang đồ thị. Nếu video gặp lỗi phát, có thể nói “Em xin chuyển sang đồ thị để trình bày dữ liệu ghi được trong lượt bay thử”, rồi sang trang tiếp theo.*
-->

---

<p class="section">IV. Thực nghiệm và đánh giá</p>

# Đáp ứng góc roll và pitch khi thay đổi góc đặt

<div class="columns results">
<figure>
  <img src="./assets/presentation/roll-response.png" alt="Góc roll đặt và ước lượng trong đoạn bay 10 giây, đơn vị độ" />
  <figcaption>RMSE = 3,49°</figcaption>
</figure>
<figure>
  <img src="./assets/presentation/pitch-response.png" alt="Góc pitch đặt và ước lượng trong đoạn bay 10 giây, đơn vị độ" />
  <figcaption>RMSE = 2,47°</figcaption>
</figure>
</div>

<p class="takeaway">Cả hai góc ước lượng đều trở về gần 0° ở cuối đoạn bay 10 giây.</p>

<!--
**Thời lượng gợi ý · 55 giây**

*Chỉ đoạn đổi góc đặt và đoạn cuối trên hai đồ thị.*

Đây là đoạn 10 giây trong một lượt bay. Góc đặt pitch thay đổi trước, sau đó đến roll. Góc ước lượng đi theo xu hướng của góc đặt, nhưng hai đường cách nhau rõ hơn khi góc đặt thay đổi nhanh. Ở cuối đoạn, góc đặt trở về 0 độ và góc ước lượng của cả hai trục cũng về gần 0 độ.

Nhóm tính RMSE bằng cách lấy căn bậc hai của trung bình bình phương sai lệch giữa góc ước lượng và góc đặt tại từng mẫu. Tính trên đoạn 10 giây này, RMSE của roll là 3,49 độ và pitch là 2,47 độ. Ở đoạn giữ cân bằng 3 giây của cùng lượt bay, các giá trị tương ứng là 0,50 độ và 0,47 độ. Hai đoạn cho thấy mức lệch quan sát được khi giữ tư thế và khi người lái thay đổi góc đặt.

**Ghi chú tham khảo**

Hai đồ thị lấy từ trang 20 của PDF thuyết trình. Các giá trị RMSE có trong mục Đánh giá kết quả và hạn chế của báo cáo.
-->

---

# V. Kết luận, hạn chế và hướng phát triển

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

Nhóm em đã xây dựng mô hình toán và mô phỏng, tích hợp phần cứng, lập trình bộ điều khiển STM32 và thử bay trên khung F450. Trong lượt bay được trình bày, dữ liệu cho thấy mô hình giữ được tư thế gần nằm ngang và phản hồi khi người lái thay đổi góc đặt.

Khi góc đặt thay đổi nhanh, độ lệch còn rõ. Dữ liệu hiện có cũng mới phản ánh một phạm vi thử nghiệm giới hạn, còn mức ga khi bay do người lái điều khiển. Hướng tiếp theo là cải thiện đáp ứng, tăng độ tin cậy của phần cứng và thử thêm với các điều kiện môi trường, tải trọng khác nhau. Sau đó, nhóm có thể phát triển chức năng giữ độ cao, giữ vị trí và bay tự động.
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

**Câu hỏi để tập phản biện**

**RMSE trên slide có phải sai số so với tư thế thật của máy bay không?**

Nhóm em tính RMSE giữa góc đặt và góc ước lượng từ BMI160. Để xác định sai số so với tư thế thật, nhóm cần thêm một phép đo tư thế độc lập đồng bộ với nhật ký bay.

**Vì sao RMSE của đoạn đổi góc đặt lớn hơn đoạn giữ cân bằng?**

Khi góc đặt thay đổi nhanh, thân máy cần thời gian để thay đổi tư thế. Trên đồ thị, hai đường tách nhau rõ ở các đoạn đó. Các giá trị trên slide mô tả hai đoạn cụ thể trong cùng lượt bay.

**Mạch trong hình KiCad và cụm đã dùng để bay có quan hệ thế nào?**

Hình KiCad là thiết kế bo đế. Bản dùng để bay thử là cụm được hàn trên bo mạch lỗ theo sơ đồ nguyên lý của nhóm.

**Máy có tự giữ độ cao không?**

Trong lượt thử này, người lái điều khiển mức ga. Thuật toán nhóm trình bày điều khiển tư thế roll và pitch. Giữ độ cao là phần nhóm đề xuất phát triển tiếp.
-->
