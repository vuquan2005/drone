# Câu hỏi ôn bảo vệ đồ án quadrotor

### 1. Vì sao vòng tư thế chỉ dùng P?

Vòng ngoài đổi sai lệch góc thành vận tốc góc đặt. Lệch nhiều thì yêu cầu quay nhanh hơn, gần góc đặt thì yêu cầu quay chậm lại. Vòng PID bên trong dùng phản hồi từ con quay hồi chuyển để bám vận tốc góc đặt. I ở vòng ngoài có thể tích lũy sai lệch khi lệnh bị giới hạn, còn D tính từ sai phân góc ước lượng dễ nhạy với nhiễu.

### 2. Vì sao chỉnh vòng vận tốc góc trước?

Vòng tư thế dựa vào khả năng bám lệnh của vòng vận tốc góc. Chỉnh vòng trong trước giúp nhóm đánh giá riêng khả năng bám vận tốc góc rồi mới chọn hệ số P vòng ngoài theo đáp ứng góc.

### 3. Vì sao dùng cả con quay hồi chuyển và gia tốc kế?

Con quay theo dõi chuyển động nhanh nhưng góc tính bằng tích phân có thể bị trôi. Khi mô hình gần tĩnh, gia tốc kế cung cấp tham chiếu trọng lực để bộ lọc Mahony hiệu chỉnh độ nghiêng.

### 4. Thử trên gimbal chứng minh được gì?

Gimbal giúp quan sát khả năng bám góc và phục hồi sau nhiễu trong điều kiện có bộ gá. Nhóm dùng đồ thị từ lượt thử để minh họa. Kết luận về bay tự do cần dữ liệu bay thực tế.

### 5. Phần nào do nhóm tự thực hiện?

Nêu phần việc cụ thể mà nhóm đã làm, chẳng hạn tích hợp cảm biến và bộ điều khiển trên STM32 hoặc thiết kế phép thử. Chuẩn bị một sơ đồ, đoạn mã hoặc đồ thị để minh họa.

**Câu nhóm tự chuẩn bị thêm:** …
