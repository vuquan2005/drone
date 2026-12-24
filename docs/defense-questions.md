# Câu hỏi ôn bảo vệ đồ án quadrotor

## 1. Vì sao dùng hai vòng thay vì một PID góc?

Dù mục tiêu cuối cùng là giữ cân bằng góc, PID góc đơn cấp buộc mọi yếu tố đều đi chung qua một nhịp điều khiển và một bộ tham số. Tách thành P-PID cho phép cô lập phần bù mô-men lệch/nhiễu ở vòng trong tốc độ góc (nhanh hơn, ít trễ hơn), còn vòng ngoài chỉ tập trung đưa góc về giá trị đặt. Nhờ đó giữ cân bằng vững hơn, ít vọt lố hơn khi có nhiễu và giảm ảnh hưởng lẫn nhau giữa các hệ số khi tuning hơn.
Tách ra cũng giúp việc giới hạn tốc độ góc dễ dàng hơn cũng như tránh việc bão hòa cơ cấu chấp hành.

Ngoài ra việc tách thành 2 vòng còn có thể tạo thành 2 chế độ bay riêng biệt là chế độ cân bằng và chế độ bay nhào lộn.

## 2. Vì sao vòng tư thế chỉ dùng P, còn vòng vận tốc góc dùng I và D?

**Trả lời khi bảo vệ.** Vòng ngoài chỉ cần yêu cầu một vận tốc quay đưa thân về góc đặt. Trên một trục, gần tư thế cân bằng, nếu vòng trong bám đủ nhanh và lệnh chưa chạm giới hạn thì $\dot\theta\approx\omega_d=K_{\mathrm{góc}}(\theta_d-\theta)$. Với góc đặt cố định, $\dot e_\theta\approx-K_{\mathrm{góc}}e_\theta$. Sai lệch góc giảm dần vì thân tiếp tục quay về phía góc đặt và quay chậm dần khi đến gần.

- **D ở vòng góc.** Gần cân bằng trên một trục, với góc đặt cố định, đạo hàm sai số góc xấp xỉ âm vận tốc góc. Thêm D ở đây tạo thêm phản hồi vận tốc. Đạo hàm vận tốc ở vòng trong mới là gia tốc góc. Nếu lấy D trên sai số, bước nhảy góc đặt còn có thể làm lệnh tốc độ tăng đột ngột.
- **I ở vòng góc.** Trong mô hình trên, P đã đưa sai số góc về không. Vòng trong có I để bù mô-men lệch hằng trong khả năng cơ cấu chấp hành. Thêm I vòng ngoài cần xét lại ổn định và chống tích lũy khi lệnh tốc độ bị giới hạn.

Trong cấu hình bay đã báo cáo, vòng tư thế áp dụng cho roll và pitch. Yaw nhận vận tốc góc đặt từ tay điều khiển và dùng PI với $K_D=0$. [Hệ số điều khiển khi bay](../report/chapters/04_evaluation.tex#L189)

## 3. Vì sao gyro đã lọc mà nhánh D vẫn cần LPF?

**Trả lời khi bảo vệ.** LPF gyro 50 Hz làm sạch tín hiệu vận tốc góc dùng chung. Nhánh D lấy hiệu giữa hai mẫu vận tốc rồi chia cho thời gian giữa hai mẫu. Vì phép đạo hàm nhạy với dao động nhanh, nhiễu còn sót có thể tạo ra gia tốc góc giả và làm lệnh động cơ dao động. Thêm LPF riêng cho D giúp giảm tác động đó mà vẫn giữ phản hồi P và I ở mức lọc gyro ban đầu.

## 4. Lọc 10 ms có làm mất tác dụng của D vì chậm năm chu kỳ không?

**Trả lời khi bảo vệ.** D giúp chỉnh đáp ứng quá độ bằng cách phản ứng khi vận tốc góc đang thay đổi. Lọc làm tác động D nhỏ hơn và trễ pha hơn ở tần số cao. Với chuyển động có tần số đủ thấp, D vẫn phản ứng với xu hướng tăng hoặc giảm của vận tốc góc.

**10 ms là hằng số thời gian, còn đầu ra lọc bắt đầu thay đổi ngay ở lần cập nhật đầu tiên có giá trị sai phân mới.** Mỗi mẫu, LPF tiến một phần $\alpha=\Delta t/(\tau_D+\Delta t)$ của khoảng cách từ giá trị lọc hiện tại đến giá trị sai phân mới. Nếu $\Delta t=2$ ms thì $\alpha\approx17\%$. Với chu kỳ danh định hiện tại là 2,5 ms ở 400 Hz thì $\alpha=20\%$. Cách nói “năm chu kỳ” đến từ phép chia $10/2$ theo ngưỡng cập nhật 2 ms của phiên bản trước. Firmware dùng thời gian thực giữa hai mẫu điều khiển trong phép tính. [Lịch vòng trong hiện tại](../firmware/drone/App/Src/app.c#L29) · [Thời gian giữa mẫu](../firmware/drone/Control/Src/flight_rate.c#L56) · [Cách cập nhật bộ lọc](../firmware/drone/Control/Src/rate_controller.c#L48)

## 5. Cơ sở nào để chọn 10 ms?

**Trả lời khi bảo vệ.** Chọn hằng số thời gian bằng cách cân bằng hai yêu cầu. Trong dải chuyển động cần D tác động, bộ lọc cần giữ đủ biên độ và hạn chế trễ pha. Trong dải nhiễu và rung, bộ lọc cần suy giảm đủ để lệnh D không dao động mạnh. Chọn hệ số cần đáp ứng cả 2 yêu cầu trên.

## 6. Đầu ra của vòng P và vòng PID có đơn vị gì? Lệnh động cơ được chuẩn hóa ở đâu?

**Trả lời khi bảo vệ.** Vòng P bên ngoài xuất tốc độ góc đặt theo $\mathrm{rad/s}$, cùng đơn vị với tốc độ góc đo. PID vòng trong chuyển sai lệch tốc độ góc thành lệnh hiệu chỉnh có dấu, không thứ nguyên và cùng thang cùng mức quy đổi với lệnh ga. Mixer phối hợp ga và các hiệu chỉnh roll, pitch, yaw để tạo lệnh lực đẩy chuẩn hóa trong khoảng $[0,1]$ cho từng động cơ. Sau đó firmware ánh xạ từng lệnh sang độ rộng xung PWM gửi đến ESC.

**Vì sao chọn lệnh hiệu chỉnh chuẩn hóa?** Cách này cho phép tinh chỉnh thực nghiệm với ít phụ thuộc vào mô hình lực đẩy. Nếu PID xuất mô-men theo $\mathrm{N\,m}$, bộ phân bổ dùng hình học khung để tính lực đẩy yêu cầu cho từng động cơ từ mô-men và lực nâng tổng. Sau đó firmware cần đặc tính lực đẩy của từng cụm động cơ, ESC và cánh quạt để chọn xung PWM phù hợp.

- **Điện áp pin thay đổi.** Khi pin cạn hoặc sụt áp lúc tăng ga, cùng một xung PWM có thể cho tốc độ quay và lực đẩy thấp hơn. Ở điện áp thấp, lực đẩy yêu cầu có thể vượt khả năng của động cơ ngay cả khi lệnh đã đạt tối đa.
- **Bốn cụm động cơ có thể cho lực đẩy khác nhau.** Sai khác giữa động cơ, ESC và cánh quạt khiến cùng một xung PWM có thể tạo lực đẩy khác nhau giữa các cụm. Nếu dùng chung một đường đặc tính, sai lệch lực đẩy giữa hai bên có thể tạo mô-men roll hoặc pitch ngoài yêu cầu.

Muốn quy đổi mô-men đủ chính xác, có thể phải đo từng cụm trên bệ thử ở nhiều mức lệnh và điện áp dưới tải. Trong khi với lệnh chuẩn hóa, vòng PID có thể bù một phần sai lệch dựa trên phản hồi tốc độ góc khi động cơ còn khả năng tăng hoặc giảm lực đẩy. Ảnh hưởng của pin và độ chênh giữa các cụm vẫn thể hiện trong đáp ứng thực tế.

**Các hệ số PID có đơn vị gì khi đầu ra không thứ nguyên?** Trong firmware, $K_p$ có đơn vị $\mathrm{s/rad}$, $K_i$ có đơn vị $\mathrm{rad}^{-1}$ và $K_d$ có đơn vị $\mathrm{s^2/rad}$. Ví dụ, $K_p=0{,}04\,\mathrm{s/rad}$ nhân với sai lệch $2\,\mathrm{rad/s}$ cho ra thành phần hiệu chỉnh P bằng $0{,}08$ trên thang chuẩn hóa.

## Mô hình động lực học và tính điều khiển được

### 9. Hệ của em có điều khiển được và quan sát được không?

### 10. Tại sao dùng ba bộ PID độc lập khi phương trình động lực học có liên kết giữa các trục?

## Cảm biến và ước lượng tư thế

### 11. Không có từ kế thì tại sao vẫn giữ được roll và pitch?

### 12. Gia tốc kế đo được độ lớn gần bằng g có đảm bảo xác định đúng hướng trọng lực không?

## Thiết kế và hiệu chỉnh bộ điều khiển

### 13. Cơ sở khoa học nào để lựa chọn các hệ số PID này?

### 14. Tại sao chọn tần số như vậy cho 2 vòng điều khiển?

Keys: Tần số cắt, Dự trữ pha, Độ trễ, Dự trữ biên, Bộ lọc thông thấp, Bão hòa cơ cấu chấp hành.

### 15. Tăng hệ số P vòng ngoài có luôn làm hệ đáp ứng tốt hơn không?

Giả sử hàm truyền kín từ tốc độ đặt đến tốc độ thực là $1/(Ts+1)$, với $T>0$. Ghép thêm khâu tích phân từ tốc độ sang góc và phản hồi P hệ số $K_a$ cho phương trình đặc trưng

$$
Ts^2+s+K_a=0,\qquad
\omega_n=\sqrt{K_a/T},\qquad
\zeta=\frac{1}{2\sqrt{TK_a}}.
$$

Tăng $K_a$ làm tăng tần số riêng nhưng giảm hệ số tắt dần. Với $K_a=4{,}14$ và $T>1/(4K_a)\approx60{,}4$ ms, hai cực trở thành phức liên hợp. Chúng vẫn ở nửa mặt phẳng trái. Muốn biết máy thật nằm ở đâu cần nhận dạng vòng trong. Hằng số lọc D 10 ms không đại diện cho $T$.

### 16. Nếu bỏ I vòng trong, drone có thể giữ đúng góc khi trọng tâm bị lệch không?

Khi trọng tâm lệch tạo mômen hằng, bỏ I có thể để lại sai số góc xác lập. Gọi $K_a$ là hệ số P góc và $K_P$ là hệ số P vòng tốc độ. Với nhiễu mômen hằng $d$ trong $J\dot p=bu+d$, ở trạng thái xác lập $p=0$ và D bằng không. Nếu chỉ còn P ở vòng tốc độ thì $bK_PK_a e_\phi+d=0$. Máy có thể đứng yên tại một góc lệch. Khi có I, thành phần này có thể duy trì $u=-d/b$ ngay cả khi sai số bằng không, miễn hệ ổn định và đủ biên điều khiển. Nếu cảm biến góc lệch, I không tự phân biệt được góc thật với góc đo.

### 17. Thành phần D có thực sự làm tăng hệ số tắt dần trong mô hình của em không?

Trong mô hình một trục ở câu 8, giả sử D lấy trên vận tốc đo và bỏ qua bộ lọc D. Tách vòng trong, đa thức là $(J+bK_D)s^2+bK_Ps+bK_I$. Khi giữ P và I cố định, tăng D làm tăng hệ số của $s^2$, khiến $\zeta=bK_P/(2\sqrt{(J+bK_D)bK_I})$ giảm. Vì vậy không thể mặc định cứ thêm D là giảm vọt lố. Khi xét thêm động cơ và lọc D, cần lập lại mô hình và so đáp ứng cùng mức nhiễu lệnh động cơ.

### 18. Nếu tối ưu PID bằng GA, em xây dựng hàm mục tiêu thế nào?

Có thể tối thiểu hóa tổng có trọng số của ba đại lượng đã chuẩn hóa gồm RMSE góc thật trong mô phỏng, RMS biến thiên lệnh động cơ giữa hai mẫu cùng chu kỳ và tỉ lệ mẫu thiếu mômen sau phân bổ. Loại nghiệm mất ổn định. Sau khi chọn hệ số, thử trên chuỗi lệnh, độ trễ và tải chưa dùng khi tối ưu. Để đánh giá rung thực tế cần đối chiếu với gyro hoặc tốc độ rôto.

**Tối ưu bằng GA có phải là điều khiển thích nghi không?** Chọn một lần rồi nạp hệ số cố định là tối ưu ngoại tuyến. Em dùng PID cố định làm cơ sở đo đáp ứng trên máy thật. Nếu muốn chuyển sang luật thích nghi trực tuyến, em cần chỉ rõ tham số nào thay đổi, tín hiệu dùng để cập nhật và cách ngăn nhiễu hoặc bão hòa làm hệ số trôi. Dữ liệu hiện có chưa đủ kết luận phương án nào tốt hơn.

### 19. Tại sao không dùng điều khiển trượt, LQR hoặc PID thích nghi?

P–PID cho phép kiểm tra riêng vòng tốc độ, giới hạn lệnh và dùng trực tiếp phản hồi gyro. Với điều khiển trượt, cần xét biên bất định và dao động lệnh do chuyển mạch. Với LQR, cần mô hình trạng thái quanh điểm làm việc, trạng thái đo hoặc ước lượng được và trọng số phạt. PID thích nghi cần luật cập nhật cùng cách xử lý nhiễu và bão hòa. Muốn khẳng định phương án nào tốt hơn phải so trên cùng điều kiện thử.

### 20. Tại sao không sử dụng bộ điều khiển thích nghi L1?

Mục tiêu của em là kiểm chứng giữ cân bằng bằng bộ điều khiển tự phát triển. Với L1, em cần xác định mô hình danh định, dạng bất định cần ước lượng và chọn bộ lọc giới hạn băng thông lệnh bù phù hợp với trễ động cơ. Hiện trễ này chưa được nhận dạng. Để đánh giá lợi ích, em sẽ so cùng cấu hình máy, cùng thay đổi tải và nhiễu, đo sai số bám, thời gian phục hồi và mức bão hòa. Chưa có thử nghiệm để xếp hạng hai phương án.

## Ổn định và ảnh hưởng của độ trễ

### 21. Em đã chứng minh tính ổn định của hệ kín chưa?

Em chưa chứng minh ổn định cho toàn bộ hệ thực. Em có thể dùng Routh để tìm điều kiện ổn định cho mô hình tuyến tính một trục và dùng Lyapunov để phân tích vòng góc khi vòng tốc độ bám lý tưởng. Cả hai cách đều có giả thiết cần kiểm tra trước khi áp dụng cho máy thật.

Trong [đoạn bay giữ cân bằng](../report/chapters/04_evaluation.tex#L207), góc ước lượng duy trì gần góc đặt trong 3 s. Kết quả này chỉ phản ánh đáp ứng ở điều kiện đã thử.

### 22. Hai vòng điều khiển ổn định khi xét riêng có đảm bảo toàn hệ ổn định không? Chứng minh bằng tiêu chuẩn Routh

Không. Khi ghép vòng, phải xét các cực của toàn hệ.

Xét roll gần cân bằng, $\dot\phi=p$, $J\dot p=bu$, với $J$ là mômen quán tính và $b>0$ là độ dốc mômen theo lệnh hiệu chỉnh chuẩn hóa tại điểm làm việc. Bỏ qua lọc, trễ và bão hòa. Đặt $p_d=K_a(\phi_d-\phi)$, $u=(K_P+K_I/s)(p_d-p)-K_Dsp$ trong miền Laplace. D lấy trên tín hiệu đo nên không nhân với $p_d$.

Cho $\phi_d=0$, thay $p=s\phi$ và nhân với $s$ để khử mẫu. Đa thức đặc trưng là

$$
(J+bK_D)s^3+bK_Ps^2+b(K_I+K_PK_a)s+bK_IK_a.
$$

Với các hệ số $a_3,a_2,a_1,a_0$ theo thứ tự trên, cột đầu bảng Routh là $a_3$, $a_2$, $(a_2a_1-a_3a_0)/a_2$, $a_0$. Khi mọi hệ số dương vẫn phải kiểm tra $a_2a_1>a_3a_0$. Chưa biết $J/b$ thì chỉ nhìn bảng PID bay chưa đủ kết luận. Kết quả này chỉ áp dụng cho mô hình tuyến tính đã giả thiết.

### 23. Em hãy xây dựng hàm Lyapunov cho vòng điều khiển góc

Xét một trục, góc đặt cố định, luật P tuyến tính có giới hạn và vòng trong bám tức thời. Khi đó $\dot e=-\operatorname{sat}_{[-r_m,r_m]}(K_a e)$ với $r_m>0$. Chọn $V=e^2/2$, ta có $\dot V=-e\operatorname{sat}_{[-r_m,r_m]}(K_a e)<0$ khi $e\ne0$ và $K_a>0$. Với luật này, sai số hội tụ về 0. Khi lệnh bị giới hạn, độ lớn sai số giảm đều rồi mới giảm theo hàm mũ. Nếu động cơ bão hòa khiến tốc độ thực không bám lệnh, đẳng thức đầu tiên không còn được bảo đảm.

### 24. Độ trễ tính toán ảnh hưởng thế nào đến dự trữ pha?

Trễ thuần nhân hàm truyền vòng hở với $e^{-sL}$. Tại tần số cắt biên độ $f_c$, pha giảm $360f_cL$ độ. Ví dụ nếu $f_c=20$ Hz thì thêm 2 ms làm mất 14,4°. Đây là ví dụ giả định. Để báo dự trữ pha thực cần xác định vòng đang xét và đo hoặc nhận dạng đáp ứng tần số quanh điểm làm việc.

### 25. Khi thông số đối tượng thay đổi, bộ điều khiển còn ổn định không?

Điều đó phụ thuộc vào mức thay đổi của đối tượng. Với mô hình ở câu 22, xét trường hợp mômen quán tính tăng hoặc hiệu lực điều khiển giảm.

Chia điều kiện Routh cho $b^2K_IK_a>0$ để được

$$
\frac{J}{b}<\frac{K_P}{K_a}+\frac{K_P^2}{K_I}-K_D.
$$

Thay hệ số roll khi bay, vế phải xấp xỉ $0{,}0385\,\mathrm{s^2/rad}$. Nếu $b$ giảm trong khi $J$ giữ nguyên thì $J/b$ tăng, tiến gần biên ổn định nếu ban đầu hệ ổn định. Đây là ngưỡng của mô hình câu 22. Muốn suy ra mức điện áp cụ thể phải đo độ dốc mômen theo lệnh quanh từng điểm làm việc và xét thêm trễ động cơ.

## Động cơ, phân bổ lực và bão hòa

### 26. Em có đo tốc độ động cơ thực tế không? Làm sao biết lực đẩy đúng với yêu cầu?

Trong dữ liệu bay ở Chương 4, em có lệnh động cơ chuẩn hóa, chưa có số đo RPM hoặc lực từng động cơ để xác nhận trực tiếp. Bám góc tốt chỉ cho thấy hệ tạo được tác động quay phù hợp trong đoạn thử. Để kiểm tra lực, em sẽ đo đồng bộ PWM, điện áp dưới tải, RPM và lực bằng cảm biến lực trên bệ thử cho từng cụm ESC, động cơ và cánh. Khi bay, dùng đường đặc tính đó chỉ cho ước lượng vì dòng khí có thể khác trên bệ.

### 27. Nếu thay đổi cánh quạt thì phải chỉnh lại những tham số nào?

Đo lại quan hệ PWM–RPM, hệ số lực đẩy $k_f$ và hệ số mômen phản lực $k_m$ trong mô hình $F=k_f\Omega^2$, $Q=k_m\Omega^2$ với $\Omega$ tính bằng rad/s. Kiểm tra lực cực đại, ga treo, trễ tăng giảm tốc và phổ rung. Nếu dùng phân bổ theo lực, tỉ số $k_m/k_f$ ảnh hưởng trực tiếp đến hàng yaw. Với mixer chuẩn hóa, dùng kết quả đo để kiểm tra lại đáp ứng vòng tốc độ và lọc trước khi chỉnh vòng góc.

### 28. Khi trọng tâm thay đổi, ma trận phân bổ lực có còn đúng không?

Nếu trọng tâm dịch $\Delta\mathbf r$ trong hệ thân, vectơ từ trọng tâm mới đến rôto là $\mathbf r_i'=\mathbf r_i-\Delta\mathbf r$. Mômen do lực đẩy trở thành $\mathbf r_i'\times\mathbf F_i$. Dịch ngang làm thay đổi các hệ số roll hoặc pitch, nên bốn lực bằng nhau có thể tạo mômen lệch. Dịch dọc theo phương lực đẩy không đổi tích có hướng này. Phân bố khối lượng mới vẫn có thể làm đổi mômen quán tính.

### 29. Khi đang nghiêng −20° rồi đặt +20°, vòng nào sẽ bão hòa trước?

Vòng ngoài giới hạn lệnh tốc độ ngay khi tính góc đặt mới. Theo [công thức sai lệch nghiêng](../report/chapters/system-design/controller-design.tex), khi chỉ thay đổi roll từ $-20°$ sang $+20°$, sai số góc là $40°$. Lệnh trước giới hạn là $4{,}14\times2\sin(20°)\approx2{,}83$ rad/s, vượt mức 1,512 rad/s. Để biết vòng tốc độ hoặc động cơ có chạm biên cùng lúc hay đã chạm biên từ trước, cần xem log của chúng.

### 30. Tại sao PID chưa bão hòa mà vẫn cần chống tích lũy tích phân?

Nhiều trục cùng dùng bốn động cơ. Một lệnh roll riêng lẻ khả thi có thể thiếu biên khi ghép với pitch, yaw và ga. Theo [thiết kế phân bổ](../report/chapters/system-design/controller-design.tex), nếu phần mômen thiếu ở mẫu trước là $r_\tau=\tau^*-\tau_a>0$ thì chặn bước $\Delta I>0$, vẫn cho phép bước âm nếu thỏa các giới hạn khác. $\tau_a$ được tính từ mô hình phân bổ, không phải số đo mômen thực.

## Ngoại lực, chẩn đoán và sự cố động cơ

### 31. Nếu drone chịu ngoại lực đột ngột, hệ thống phản ứng thế nào?

Nếu xung lực lệch tâm gây quay, gyro đo được biến thiên vận tốc góc. Ngay cả khi góc chưa lệch nhiều, vòng tốc độ đã có thể tạo lệnh mômen ngược chiều quay. Khi thân nghiêng, vòng ngoài đặt tốc độ quay đưa thân về góc đặt. Nếu mômen nhiễu kéo dài, I có thể duy trì mức bù trong giới hạn động cơ.

**Nếu lực đi qua trọng tâm thì sao?** Lực qua trọng tâm không tạo mômen quanh trọng tâm. Trong mô hình lý tưởng, máy có thể giữ góc gần bằng không mà vẫn trôi ngang. Bộ điều khiển thiếu phản hồi vị trí và vận tốc ngang để đưa máy về chỗ cũ. Nếu lực tác dụng lệch tâm, còn có mômen $\mathbf r\times\mathbf F$ làm thay đổi tốc độ quay. Bộ điều khiển tư thế có thể chống phần quay trong giới hạn lực đẩy. Gia tốc ngang cũng có thể làm sai hướng nghiêng ước lượng như ở câu 12.

### 32. Làm sao phân biệt nhiễu cảm biến, nhiễu ngoại lực và suy giảm hiệu suất động cơ?

Đầu tiên đồng bộ các tín hiệu. Nếu gyro báo quay nhưng phép đo tư thế độc lập đủ nhanh không ghi nhận chuyển động tương ứng, kiểm tra rung và nhiễu đo. Nếu thân thực sự quay, so RPM từng rôto với mức dự kiến theo PWM và điện áp. Sai lệch kéo dài ở một cụm là lý do để kiểm tra cụm đó trên bệ. Nếu các cụm vẫn cho lực dự kiến mà chuyển động thay đổi đúng lúc tác dụng lực đã biết, có cơ sở quy cho ngoại lực. Với log hiện tại, các dấu hiệu riêng lẻ chưa đủ xác định duy nhất nguyên nhân.

**Vì sao chỉ nhìn gyro và PWM thì khó kết luận?** Bỏ qua liên kết trục, ta có $J_x\dot p=\tau_{x,\mathrm{nom}}+\Delta\tau_{x,\mathrm{motor}}+\tau_{x,\mathrm{ext}}$. Sau khi trừ mômen dự kiến, hai nguồn vẫn có thể tạo cùng tổng mômen dư. PWM chỉ cho biết lệnh gửi đi. Cần thêm thông tin như tốc độ từng rôto đồng bộ với lệnh, điện áp dưới tải và đặc tính lực đẩy. Ngay cả khi RPM bình thường, cánh biến dạng vẫn có thể tạo lực đẩy khác dự kiến.

### 33. Nếu một động cơ suy giảm 20% lực đẩy thì PID có bù được không?

I có thể bù một phần mômen lệch kéo dài nếu còn biên điều khiển. Để kiểm tra khả năng giữ treo, cần tìm bốn lực đẩy thỏa tổng lực nâng bằng trọng lượng và ba mômen bằng không trong giới hạn mới, có xét thay đổi mômen phản lực. Nếu không có nghiệm khả thi, tăng I không thể tạo thêm lực đẩy. Giảm 20% lực ở một mức lệnh chưa đủ xác định lực tối đa mới.

Giả sử tại cùng lệnh, lực còn 80% trên toàn dải. Muốn lấy lại lực cũ $F$, cần chọn mức lệnh mà động cơ khỏe sẽ tạo $F/0{,}8=1{,}25F$. Ví dụ đang cần 4 N thì phải tìm mức tương ứng 5 N trên đường đặc tính cũ. Không thể suy ra cứ tăng PWM 25%. Vòng tốc độ phản ứng với sai lệch quay, còn tổng lực nâng có thể giảm dù tư thế đã phục hồi.

### 34. Nếu drone mất một động cơ thì còn điều khiển được những bậc tự do nào?

Ba rôto còn lại cho tối đa ba đầu vào độc lập tức thời. Không thể tùy ý đặt đồng thời tổng lực và cả ba mômen. Một hướng điều khiển khi có sự cố là bỏ yêu cầu giữ hướng yaw, ưu tiên tổng lực và hướng lực đẩy. Ngay cả khi ma trận rút gọn đủ hạng, lực từng rôto phải không âm và dưới giới hạn. Vì vậy chưa thể kết luận máy giữ được độ cao, roll và pitch ổn định bằng thuật toán hiện tại.

### 35. Em đánh giá khả năng tự phục hồi sau nhiễu bằng phương pháp nào?

Em sẽ giữ góc đặt cố định, tác dụng nhiễu có cường độ và thời gian biết trước rồi lặp lại cùng điều kiện. Trong MuJoCo, giữ lệnh ngang rồi đặt xung mômen quanh trục roll của thân, ví dụ 0,02 N·m trong 0,10 s. Xung lượng góc là 0,002 N·m·s. Đo đỉnh lệch, thời gian từ khi hết xung đến khi góc trở lại và duy trì trong dải ±1° ít nhất 0,5 s, cùng thời gian thiếu mômen. Trên bộ gá, đo lực và cánh tay đòn để ước lượng xung tương ứng. Các con số trên là ví dụ thiết kế phép thử. Ma sát và ràng buộc của gá giới hạn khả năng suy rộng sang bay tự do.

## Mô phỏng và đánh giá dữ liệu bay

### 36. Vì sao mô phỏng bỏ qua động lực học động cơ?

Mô hình hiện tại đặt lực trực tiếp tại bốn vị trí rôto, nhờ đó có thể khảo sát vòng điều khiển thân với giả thiết lực đáp ứng tức thời. Báo cáo chưa có phép đo chứng minh trễ động cơ đủ nhỏ. Nếu xấp xỉ đáp ứng lực bằng $1/(1+T_m s)$ quanh điểm treo, tại tần số góc $\omega$ khâu này gây trễ pha $\arctan(\omega T_m)$. Em sẽ đo đáp ứng lực với bước lệnh nhỏ tăng và giảm, nhận dạng $T_m$ rồi chạy lại cùng bộ hệ số và chuỗi lệnh để so độ vọt lố và thời gian xác lập.

### 37. Tại sao mô phỏng không lý tưởng lại có RMSE pitch thấp hơn mô phỏng lý tưởng?

Trong lượt pitch, RMSE giảm từ 4,15° xuống 4,02°. Riêng hai giá trị này chưa đủ để xác định nguyên nhân. Một sai lệch ước lượng có thể tình cờ làm giảm sai số bám ở một đoạn lệnh. Cần tách sai số ước lượng khỏi sai số bám góc thật trong MuJoCo, lặp lại với nhiều chuỗi lệnh và thay từng yếu tố. Mô phỏng còn bỏ qua trễ động cơ và lực cản, hệ số bay khác mô phỏng. Chưa thể coi chuyến bay là phép kiểm chứng trực tiếp bộ hệ số mô phỏng.

### 38. RMSE góc roll chỉ 0,50° nhưng RMSE vận tốc góc tới 0,59 rad/s có mâu thuẫn không?

Hai chỉ số dùng hai tín hiệu đặt khác nhau. Dao động nhanh có thể tạo tốc độ lớn dù biên độ góc nhỏ. Ví dụ $\phi=A\sin(2\pi ft)$ cho biên độ tốc độ $2\pi fA$ khi chỉ quay roll. Muốn phân biệt rung gyro với dao động thân cần dữ liệu đồng bộ tốc độ cao và phép đo độc lập. Không suy tần số rung trực tiếp từ tỉ số hai RMSE này.

**Có thể công bố độ chính xác ±0,5° không?** Không. Trong 3 s giữ cân bằng, RMSE roll và pitch là 0,50° và 0,47°, nhưng độ lệch tuyệt đối lớn nhất tương ứng là 1,12° và 1,59°. Cả hai đều so góc ước lượng với góc đặt. Muốn nghiệm thu độ chính xác góc thật cần chuẩn đo độc lập đồng bộ, quy định trước giới hạn sai số, thời gian giữ, tải, mức pin và số lần thử. Hai đoạn 3 s và 10 s cùng chuyến bay còn trùng 0,9 s nên không thể tính thành hai lần thử độc lập.

### 39. Có 18/200 mẫu động cơ chạm biên thì có thể kết luận drone mất điều khiển 9% thời gian không?

9% là tỉ lệ mẫu ghi có ít nhất một lệnh chạm biên. Chạm biên vẫn có thể vừa đủ thực hiện yêu cầu. Để kiểm tra, đối chiếu lệnh trước và sau phân bổ, phần thiếu từng trục, tích phân và sai số tốc độ trên cùng trục thời gian. Muốn quy nguyên nhân đỉnh lệch roll 14,1° tại 8,27 s cho bão hòa cần xem diễn biến trước đỉnh đó.

**Tốc độ ghi có đủ để thấy dao động nhanh không?** Với 200 mẫu trong 10 s, 20 Hz là tốc độ ghi trung bình. Cần kiểm tra dấu thời gian thực thi để biết chu kỳ PID và độ dao động chu kỳ. Nếu lấy mẫu đều 20 Hz, giới hạn Nyquist là 10 Hz. Rung 30 Hz có thể bị gập phổ hoặc bị lọc trước khi ghi. Đồ thị này không đủ loại trừ rung 30 Hz.
