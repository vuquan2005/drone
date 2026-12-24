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

## Mô hình động lực học

### 7. Tại sao dùng ba bộ PID độc lập khi phương trình động lực học có liên kết giữa các trục?

Gần điểm treo, tốc độ quay nhỏ nên các tích liên kết $qr$, $rp$, $pq$ cũng nhỏ. Em dùng PID riêng cho từng trục theo xấp xỉ đó. Khi quay nhanh, liên kết trục có thể ảnh hưởng đáng kể đến đáp ứng. [Mô hình động lực học](../report/chapters/background/dynamics.tex#L59)

## Cảm biến và hiệu chỉnh

### 9. Gia tốc kế đo được độ lớn gần bằng g có đảm bảo xác định đúng hướng trọng lực không?

Không. Chẳng hạn gia tốc ngang $0{,}2g$ cho độ lớn số đo khoảng $1{,}02g$, nhưng hướng suy ra lệch $11{,}3°$. Điều kiện gần $g$ chỉ giúp sàng lọc mẫu. [Phân tích gia tốc kế](../report/chapters/background/estimation.tex#L114)

### 10. Vì sao dùng quaternion để ước lượng tư thế khi đã có góc Euler?

Ở pitch ±90°, biểu diễn Euler ZYX bị kỳ dị (gimbal lock), nên phép đổi từ tốc độ quay đo bởi gyro sang tốc độ biến thiên của các góc Euler mất hiệu lực. Quaternion đơn vị biểu diễn được tư thế qua vùng đó và được chuẩn hóa sau mỗi bước tích phân. Góc Euler vẫn tiện để trình bày roll, pitch và yaw. [Bộ ước lượng tư thế](../report/chapters/background/estimation.tex#L76) · [Động học góc Euler](../report/chapters/background/dynamics.tex#L61)

### 11. Em chọn các hệ số PID như thế nào?

Vòng ngoài tạo tốc độ đặt nên cần vòng trong bám tốc độ đủ nhanh. Khi chỉnh, ưu tiên đáp ứng ít dao động và còn dư biên lệnh động cơ trước khi tăng P vòng góc. Bộ hệ số bay được chọn theo thực nghiệm. Với bộ này, đoạn giữ cân bằng 3 s cho RMSE góc ước lượng 0,50° ở roll và 0,47° ở pitch. Kết quả cho thấy bộ hệ số đáp ứng trong đoạn thử đó. [Kết quả đánh giá](../report/chapters/04_evaluation.tex#L234)

### 12. Tại sao không chạy vòng ngoài và ước lượng tư thế ở tốc độ cao hơn?

**Trả lời khi bảo vệ.** Em chọn chu kỳ lấy mẫu theo băng thông cần điều khiển. Gần tư thế cân bằng, nếu vòng trong bám tốt thì $\dot\theta\approx\omega_d=K_\theta(\theta_d-\theta)$. Vòng tư thế khi đó gần đúng là hệ bậc nhất, có băng thông $K_\theta/(2\pi)\approx0{,}66$ Hz với hệ số khi bay $K_\theta=4{,}14\,\mathrm{s}^{-1}$. Ở 100 Hz, riêng phần trễ do giữ lệnh giữa hai mẫu chỉ làm mất khoảng $1{,}2^\circ$ pha tại tần số này. Tăng lên 400 Hz giảm phần mất pha đó xuống khoảng $0{,}3^\circ$. Lợi ích dự kiến nhỏ với bộ hệ số hiện tại. Muốn tăng băng thông vòng tư thế, em phải xét lại khả năng bám của vòng trong và dự trữ pha khi tính cả động cơ, bộ lọc và các nguồn trễ khác.

**Nếu hỏi riêng về Mahony.** Ước lượng chạy ở 200 Hz và firmware vẫn cộng gia số góc từ từng khoảng mẫu gyro ở 800 Hz. Tăng tần số cập nhật có thể giảm trễ phản hồi tư thế và sai số tích phân quaternion. Tốc độ hiệu chỉnh từ gia tốc kế còn do hệ số Mahony quyết định. Trên một trục, với góc nhỏ và gia tốc kế cho hướng trọng lực đúng, phần sai số do điều kiện đầu giảm theo $\dot e\approx-k_P e$. Giữ $k_P$ thì tăng số lần tính mỗi giây vẫn cho gần cùng tốc độ hiệu chỉnh tính theo giây. Các con số trên là xấp xỉ để giải thích lựa chọn thiết kế. Em chưa đo băng thông thực hoặc thử đối chứng ở tần số cao hơn. [Mô hình hai vòng](../report/chapters/background/control.tex#L50) · [Tích lũy gyro và cập nhật Mahony](../firmware/drone/Control/Src/flight_control.c#L105)

### 13. Nếu bỏ I vòng trong, drone có thể giữ đúng góc khi trọng tâm bị lệch không?

Có thể còn lệch góc. Khi trọng tâm lệch tạo mômen hằng, P cần sai số để duy trì lệnh bù, còn I có thể duy trì lệnh bù khi sai số về 0 nếu hệ ổn định và động cơ còn dư biên.

### 14. Tại sao không dùng điều khiển trượt, LQR hoặc PID thích nghi?

Gần trạng thái treo, liên kết giữa các trục yếu và gyro đo trực tiếp tốc độ quay, nên P–PID phù hợp với bài toán giữ cân bằng. LQR cần mô hình trạng thái đủ sát, điều khiển trượt cần ước lượng biên bất định, còn PID thích nghi cần luật cập nhật tham số. Báo cáo có kết quả bay của P–PID. Muốn kết luận phương án nào tốt hơn cần so trong cùng điều kiện.

### 15. Khi thông số đối tượng thay đổi, bộ điều khiển còn ổn định không?

Ổn định phụ thuộc vào mức thay đổi. Với cùng lệnh, quán tính lớn hơn hoặc mômen động cơ nhỏ hơn làm gia tốc góc giảm, nên đáp ứng vòng trong thay đổi. Muốn xác định giới hạn của bộ PID hiện tại, cần đo lại đáp ứng khi thay tải hoặc điện áp pin. [Mô hình động lực học](../report/chapters/background/dynamics.tex#L59)

## Mô phỏng và thử nghiệm

### 16. Mô phỏng khác máy thật ở điểm nào?

Mô phỏng coi lực đẩy thay đổi ngay khi có lệnh và bỏ qua lực cản khí động. Trên máy thật, rôto cần thời gian để đổi tốc độ. Độ trễ này làm giảm dự trữ pha và có thể khiến đáp ứng dao động hơn so với mô phỏng. [Giới hạn mô phỏng](../report/chapters/04_evaluation.tex#L238)

### 17. Em có đo tốc độ và lực đẩy thực tế của động cơ không?

Có, nhưng chưa hoàn thiện.

### 18. Căn cứ nào để nói drone giữ được cân bằng?

Trong đoạn bay 3 s với góc đặt 0°, RMSE của góc ước lượng roll và pitch lần lượt là 0,50° và 0,47°. Kết quả cho thấy góc ước lượng bám gần góc đặt trong đoạn thử. Em chưa chứng minh ổn định toàn hệ. [Kết quả bay](../report/chapters/04_evaluation.tex#L207)

### 19. RMSE 0,50° có nghĩa là drone luôn giữ góc trong khoảng ±0,5° không?

Không. RMSE gộp độ lệch của cả đoạn bay nên từng mẫu có thể vượt 0,5°. Độ lệch lớn nhất của góc ước lượng so với góc đặt là 1,12° ở roll và 1,59° ở pitch. Muốn biết sai số góc thật, cần phép đo tư thế độc lập. [Kết quả bay](../report/chapters/04_evaluation.tex#L211)

### 20. Drone phản ứng thế nào khi bị tác động từ bên ngoài?

**Trả lời khi bảo vệ.** Một cơn gió có thể vừa làm thân quay vừa đẩy drone đi. Nếu lệch roll hoặc pitch, động cơ tạo mômen hãm quay và đưa thân về góc đặt trong giới hạn lực đẩy. Nếu lệch yaw, hệ kéo tốc độ quay về lệnh tay điều khiển nên thân có thể dừng ở hướng mới. Drone vẫn có thể trôi ngang hoặc đổi độ cao dù góc roll và pitch đã ổn định. Người lái phải chỉnh nghiêng để hãm trôi ngang và chỉnh ga để lấy lại độ cao.

**Minh chứng khi bay.** Trong phiên `32448`, đoạn giữ cân bằng 3 s có RMSE roll và pitch ước lượng lần lượt là $0{,}50^\circ$ và $0{,}47^\circ$. Cùng phiên có một đoạn người lái đổi góc đặt để đánh giá khả năng bám. Mức hồi phục sau gió giật khi bay tự do chưa được định lượng. [Đoạn giữ góc](../report/figures/ch04/flight/experiment-flight.pdf) · [Đoạn đổi góc đặt](../report/figures/ch04/flight/experiment-moving.pdf)

## Động cơ và chẩn đoán

### 21. Mixer ưu tiên lệnh nào khi động cơ chạm giới hạn?

Mixer ưu tiên roll và pitch trước để giữ hướng lực đẩy, sau đó đến yaw, cuối cùng là ga. Nếu riêng roll và pitch đã vượt dải đầu ra, mixer giảm cả hai cùng tỉ lệ. Sau đó nó giữ phần yaw lớn nhất còn khả thi và điều chỉnh ga chung để cả bốn lệnh động cơ nằm trong dải cho phép.

### 22. Nếu thay đổi cánh quạt thì phải chỉnh lại những tham số nào?

Đổi cánh quạt làm thay đổi lực đẩy và mômen phản lực ở cùng tốc độ quay. Quán tính cánh và tải khí động cũng có thể làm đổi tốc độ đáp ứng và mức rung. Vì vậy cần đo lại quan hệ PWM–RPM và lực đẩy, rồi kiểm tra ga treo, bộ lọc và vòng tốc độ trước khi chỉnh vòng góc.

### 23. Khi trọng tâm thay đổi, ma trận phân bổ lực có còn đúng không?

Dịch trọng tâm theo phương ngang làm đổi cánh tay đòn nên bốn lực đẩy bằng nhau có thể tạo mômen roll hoặc pitch. Dịch dọc theo phương lực đẩy giữ nguyên cánh tay đòn đối với lực đó. Phân bố khối lượng mới vẫn có thể làm đổi mômen quán tính.

### 24. Làm sao phân biệt nhiễu cảm biến, nhiễu ngoại lực và suy giảm hiệu suất động cơ?

Ngoại lực và động cơ yếu đều có thể tạo mômen lệch giống nhau, nên chỉ nhìn gyro và lệnh ESC thì chưa đủ. Đo tư thế độc lập để kiểm tra thân có quay thật hay do nhiễu đo. Nếu thân quay thật, đối chiếu RPM, PWM và điện áp dưới tải với đường đặc tính trên bệ, rồi so thời điểm lệch với tác động ngoài nếu biết.

### 25. Nếu một động cơ suy giảm 20% lực đẩy thì PID có bù được không?

PID có thể bù mômen lệch nếu các động cơ còn đủ biên để vừa cân bằng ba mômen vừa nâng đủ trọng lượng. Nếu lực còn 80% trên toàn dải, để lấy lại 4 N cần mức lệnh vốn tạo 5 N trên đường đặc tính cũ. Mức tăng PWM phụ thuộc đường đặc tính đó.

### 26. Nếu drone mất một động cơ thì còn điều khiển được những bậc tự do nào?

Ba rôto còn lại cho tối đa ba đầu vào độc lập, trong khi giữ treo và giữ hướng cần điều khiển tổng lực đẩy cùng ba mômen. Một hướng xử lý là bỏ yêu cầu giữ yaw để ưu tiên tổng lực đẩy và hướng lực đẩy, với điều kiện lực cần thiết nằm trong giới hạn từng rôto. Thuật toán hiện tại chưa được kiểm chứng trong tình huống này.

## Câu hỏi bổ sung

### 27. Giữ cân bằng mà sao drone vẫn trôi?

Khi thân nằm ngang, lực đẩy hướng thẳng đứng nên không tạo gia tốc ngang để triệt vận tốc còn lại. Vì vậy drone có thể giữ đúng góc mà vẫn trôi. Muốn giữ vị trí cần phản hồi vị trí hoặc vận tốc ngang để đặt góc nghiêng hiệu chỉnh. [Nguyên lý bay](../report/chapters/background/principle.tex#L32)
