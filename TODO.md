# Tiến độ đồ án Quadrotor

Theo [phiếu giao đề tài](docs/phieu-giao-de-tai.md). Tiến độ được rà soát ngày 09/12/2026.

## Mục tiêu đề tài

- [x] Nghiên cứu nguyên lý hoạt động, mô hình động lực học và các yếu tố ảnh hưởng đến độ ổn định bay của Quadrotor. [Chương 2](report/chapters/02_background.tex).
- [x] Hoàn thiện, tích hợp hệ thống phần cứng bộ điều khiển bay (vi điều khiển, cảm biến góc nghiêng, khối điều khiển động cơ) trên mô hình Quadrotor. [Chương 3](report/chapters/03_system_design.tex).
- [x] Nghiên cứu, xây dựng thuật toán xử lý tín hiệu cảm biến và phương pháp điều khiển giúp Quadrotor giữ cân bằng ổn định. [Bộ lọc Mahony](report/chapters/background/03_estimation.tex) và [bộ điều khiển P–PID](report/chapters/background/04_control.tex).
- [ ] Lập trình firmware, thử nghiệm và đánh giá khả năng giữ thăng bằng của hệ thống thông qua dữ liệu bay thực tế.

## Kết quả dự kiến

- [ ] **Thuyết minh:** báo cáo tích hợp phần cứng, quá trình xây dựng thuật toán xử lý cảm biến, phương pháp điều khiển cân bằng và kết quả thực nghiệm.
- [x] **Bản vẽ:** sơ đồ mạch điện bộ điều khiển bay tự thiết kế, sơ đồ kết nối cảm biến – động cơ.
- [ ] Lưu đồ thuật toán xử lý tín hiệu và điều khiển cân bằng.
- [ ] **Mô hình sản phẩm:** Quadrotor giữ thăng bằng ổn định sử dụng bộ điều khiển tự phát triển, có dữ liệu bay và video thực nghiệm minh chứng.

## Nội dung thực hiện

### 1. Nghiên cứu cơ sở lý thuyết

- [x] Trình bày nguyên lý hoạt động của Quadrotor và vai trò của lực đẩy, mômen do các động cơ tạo ra. [Nguyên lý cân bằng](report/chapters/background/01_principle.tex).
- [x] Xác định các hệ tọa độ và xây dựng mô hình động lực học của Quadrotor. [Mô hình động lực học roll và pitch](report/chapters/background/02_dynamics.tex).
- [x] Phân tích các yếu tố ảnh hưởng đến độ ổn định bay. [Luật điều khiển](report/chapters/background/04_control.tex) và [xử lý bão hòa](report/chapters/background/05_allocation.tex).

### 2. Hoàn thiện và tích hợp phần cứng

- [x] Hoàn thiện sơ đồ mạch điện của bộ điều khiển bay tự thiết kế.
- [x] Hoàn thiện sơ đồ kết nối vi điều khiển, cảm biến góc nghiêng và khối điều khiển động cơ.
- [x] Lắp ráp và kiểm tra sự hoạt động của các khối phần cứng trên mô hình Quadrotor.

### 3. Xây dựng thuật toán xử lý tín hiệu và điều khiển cân bằng

- [x] Xây dựng phương pháp lọc tín hiệu cảm biến và ước lượng góc nghiêng.
- [x] Xây dựng phương pháp điều khiển cân bằng và phân bổ tín hiệu điều khiển cho các động cơ.
- [ ] Kiểm tra kết quả tính toán trên dữ liệu mẫu và hoàn thiện lưu đồ thuật toán.

### 4. Lập trình bộ điều khiển bay

- [x] Lập trình thu nhận tín hiệu cảm biến, tiếp nhận lệnh điều khiển và phát tín hiệu đến khối điều khiển động cơ.
- [x] Tích hợp thuật toán, kiểm tra chu kỳ điều khiển và hoạt động của các chế độ bảo đảm an toàn.
- [x] Nạp chương trình vào vi điều khiển và kiểm tra hoạt động trên mô hình hoặc bộ gá thử nghiệm.

### 5. Thử nghiệm trên mô hình Quadrotor

- [ ] Xác định điều kiện thử nghiệm, đại lượng đo và tiêu chí đánh giá khả năng giữ thăng bằng.
- [x] Thử nghiệm trên bộ gá và hiệu chỉnh các tham số của bộ điều khiển.
- [ ] Tiến hành thử nghiệm bay, ghi lại điều kiện thử nghiệm, thu thập dữ liệu đo và quay video minh chứng.

### 6. Đánh giá kết quả và hoàn thiện hồ sơ đồ án

- [ ] Phân tích dữ liệu bay thực tế và đánh giá khả năng giữ thăng bằng theo các tiêu chí đã xác định.
- [ ] Hoàn thiện thuyết minh về tích hợp phần cứng, xây dựng thuật toán, phương pháp điều khiển và kết quả thực nghiệm.
- [ ] Rà soát thuyết minh, bản vẽ, lưu đồ, mô hình sản phẩm, dữ liệu bay và video thực nghiệm trước khi bàn giao.
