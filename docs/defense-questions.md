# Câu hỏi ôn bảo vệ đồ án quadrotor

## 1. Vì sao dùng hai vòng thay vì một PID góc?

Dù mục tiêu cuối cùng là giữ cân bằng góc, PID góc đơn cấp buộc mọi yếu tố đều đi chung qua một nhịp điều khiển và một bộ tham số. Tách thành P-PID cho phép cô lập phần bù mô-men lệch/nhiễu ở vòng trong tốc độ góc (nhanh hơn, ít trễ hơn), còn vòng ngoài chỉ tập trung đưa góc về giá trị đặt. Nhờ đó giữ cân bằng vững hơn, ít vọt lố hơn khi có nhiễu và giảm ảnh hưởng lẫn nhau giữa các hệ số khi tuning hơn.
Tách ra cũng giúp việc giới hạn tốc độ góc dễ dàng hơn cũng như tránh việc bão hòa cơ cấu chấp hành.

Ngoài ra việc tách thành 2 vòng còn có thể tạo thành 2 chế độ bay riêng biệt là chế độ cân bằng và chế độ bay nhào lộn.

## 2. Vì sao vòng tư thế chỉ dùng P, còn vòng vận tốc góc dùng I và D?

**Trả lời khi bảo vệ.** Vòng ngoài chỉ cần yêu cầu một vận tốc quay đưa thân về góc đặt. Trên một trục, gần tư thế cân bằng, nếu vòng trong bám đủ nhanh và lệnh chưa chạm giới hạn thì $\dot\theta\approx\omega_d=K_{\mathrm{góc}}(\theta_d-\theta)$. Với góc đặt cố định, $\dot e_\theta\approx-K_{\mathrm{góc}}e_\theta$. Sai lệch góc giảm dần vì thân tiếp tục quay về phía góc đặt và quay chậm dần khi đến gần.

- **D ở vòng góc.** Vì đạo hàm của vận tốc góc là gia tốc góc, mà vòng trong chính là vòng tốc độ góc nên khi thêm phần tử d vào vòng ngoài điều này có thể làm khuếch đại nhiễu không cần thiết hoặc gây giật hoặc đáp ứng quá mức.
- **I ở vòng góc.** P đã đủ để biến sai số góc thành vấn tốc góc hướng về góc đặt. Thêm I vào vòng ngoài sai số góc tích lũy có thể làm cho đầu ra bộ điều khiển khác không dù góc đã tới góc đặt, điều này tạo ra dao động không cần thiết, khiến hệ thống mất ổn định. Điều này là không đáng đánh đổi.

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
