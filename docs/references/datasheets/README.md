# Datasheet linh kiện

| Linh kiện | PDF gốc |
| --- | --- |
| STM32F103RC | [DS_stm32f103rc.pdf](./DS_stm32f103rc.pdf) |
| BMI160 | [bst-bmi160-ds000.pdf](./bst-bmi160-ds000.pdf) |
| BMI270 | [bst-bmi270-ds000.pdf](./bst-bmi270-ds000.pdf) |

Chạy `make sync-datasheets` từ gốc repository để tạo Markdown và ảnh nhúng trong `datasheets_md/`.

Mỗi PDF có một thư mục con chứa Markdown chia theo trang và ảnh nhúng. `.pdf-sync.json` là trạng thái đồng bộ cục bộ, được Git bỏ qua và ẩn trong VS Code; giữ tệp trên máy để script nhận biết thay đổi và bảo vệ nội dung đã sửa tay. Nếu thiếu manifest, script giữ nguyên thư mục đã có (`KEEP`). Thêm ghi chú vào tệp riêng nếu muốn tiếp tục đồng bộ tự động.

Bản trích xuất giữ văn bản theo bố cục trang; bảng thông số, sơ đồ vector và công thức cần đối chiếu PDF gốc. Xem [hướng dẫn công cụ](../../../tools/README.md) để biết các tùy chọn.
