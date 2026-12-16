# Hướng dẫn viết và chỉnh sửa báo cáo đồ án

Áp dụng cho nội dung và tài nguyên trong `report/`. Đây là báo cáo đồ án cơ điện tử bằng tiếng Việt, biên soạn bằng LaTeX. Ưu tiên nội dung cơ bản, mạch lạc, nhất quán.

## Cấu trúc

```text
report/
├── main.tex          # Điều phối thứ tự các phần của báo cáo
├── metadata.tex      # Thông tin đề tài, giảng viên và sinh viên
├── frontmatter/      # Bìa, mở đầu, cảm ơn và các danh mục
├── chapters/         # Năm chương theo số thứ tự, kèm các mục con của Chương 2 và 3
├── appendices/       # Phụ lục
├── figures/          # Hình và sơ đồ theo chương, phụ lục và bìa
├── bibliography/     # Tài liệu được trích dẫn trong báo cáo
├── styles/           # Định dạng và các lệnh dùng chung
├── latexmkrc         # Cấu hình biên dịch
└── .chktexrc         # Quy tắc kiểm tra LaTeX
```

## Nguyên tắc

- Viết nội dung trong từng chương; thêm hoặc bớt chương tại `main.tex`.
- Sửa thông tin bìa trong `metadata.tex`.
- Dùng tên file tiếng Anh, chữ thường, không có khoảng trắng và đường dẫn tương đối.
- Lưu nguồn trích dẫn trong `bibliography/references.bib`. Khi lấy nguồn từ [thư viện nghiên cứu](../docs/references/papers/references.bib), giữ nguyên khóa BibTeX và cập nhật thông tin nhất quán ở cả hai nơi.

## Văn phong và mức độ chi tiết

- Trong báo cáo, hạn chế lặp “nhóm”, “chúng tôi”, “chúng em” ở các phần kỹ thuật. Ưu tiên đặt hệ thống, phép thử, đại lượng hoặc kết quả làm chủ ngữ để câu đi thẳng vào nội dung. Có thể tự xưng trong Lời cảm ơn hoặc khi cần nêu rõ vai trò của nhóm.
- Giải thích thuật ngữ và chữ viết tắt khi xuất hiện lần đầu. Khi giới thiệu công thức hoặc chỉ số, nêu ý nghĩa của đại lượng, ký hiệu, đơn vị và quy ước cần để đọc kết quả.
- Khi chỉnh văn phong hoặc dịch, giữ nguyên ý kỹ thuật, số liệu, công thức và trích dẫn. Nếu thiếu số liệu hoặc nguồn để hỗ trợ kết luận, chỉ rõ chỗ cần bổ sung khi bàn giao cho người dùng thay vì đưa vào nội dung báo cáo.
- Không dùng đoạn văn liên kết để giải thích, hạn chế nhắc đến các phần khác của báo cáo.
- Dùng bảng cho thông số và so sánh, hình tikz cho cấu tạo và sơ đồ.
- Không đưa lịch sử trao đổi, phương án đã bỏ, lời nhắc cho người viết hoặc hướng dẫn thao tác vào phần nội dung chính.
- Tránh giọng ghi chú kỹ thuật: không liên tục viết “cần kiểm tra”, “chưa xác nhận”, “không được xem là…”. Nêu giới hạn có ảnh hưởng đến kết luận một lần, tại đúng chỗ.
- Không đưa tên tệp, tên hàm, tên biến nội bộ, đoạn trích mã nguồn hoặc lệnh chạy firmware và mô phỏng vào nội dung chính. Trình bày chức năng, luồng xử lý, thuật toán và các thông số ảnh hưởng đến kết quả bằng sơ đồ, công thức, mã giả hoặc bảng tùy nội dung.
- Không trích dẫn các file README, CHANGELOG, hướng dẫn sử dụng hoặc tài liệu nội bộ của dự án. Chỉ trích dẫn các nguồn công khai, có thể truy cập và kiểm chứng.
- Không sử dụng dấu ';'. chỉ dùng dấu '.' và dấu ','
- Dùng -- và - đúng cách, không dùng bừa bãi.

## Bảng thông số và hình minh họa

- Mọi bảng dữ liệu trong nội dung báo cáo phải có viền ngoài và đường kẻ ngang, dọc phân cách các ô. Dùng môi trường `thesistable` trong `styles/thesis.sty` khi thêm hoặc sửa bảng. Quy tắc này áp dụng cho bảng thông số, bảng so sánh và bảng kết quả, còn trang bìa và các danh mục đầu báo cáo dùng bố cục riêng.
- Dùng `\begin{thesistable}{}` cho bảng hai cột mặc định, hoặc truyền `colspec` để chọn số cột, độ rộng và cách căn. Xem [bảng thông số STM32](chapters/system-design/control-hardware.tex) để lấy mẫu. Nếu bảng cần trải qua nhiều trang, giữ viền và đường phân ô ở mỗi trang, đồng thời lặp hàng tiêu đề.
- Đặt `\caption` trên bảng và `\label` ngay sau `\caption`. Khi xem PDF, kiểm tra cả viền và đường phân ô, chữ tràn ô, ngắt trang và vị trí chú thích.
- Trước khi thay hoặc chỉnh ảnh, đối chiếu nội dung liên quan trong báo cáo: đoạn mô tả, chú thích, tham chiếu, quy ước trục, chiều quay, ký hiệu, thông số và công thức sử dụng hình. Ảnh thay thế phải thể hiện đủ thông tin cần thiết và nhất quán với các nội dung này; cập nhật phần liên quan khi cần.
- Dùng ảnh trong `figures/chXX/` ở đúng phần mô tả thiết bị. Giữ nguyên tỉ lệ, cắt lề trắng khi cần và không che mất nội dung ảnh.
- Kích thước ảnh phải đủ để nhận biết linh kiện ở khổ A4. Có thể bắt đầu khoảng 0,4–0,6 chiều rộng dòng cho ảnh thiết bị, rồi điều chỉnh theo phần vật thể thực sự nhìn thấy và độ phân giải.
- Có thể đặt hai ảnh liên quan cạnh nhau, như cell pin và BMS. Sơ đồ phải có chữ đọc được ở kích thước in.
- Dùng tham chiếu tự động; không ghi cứng số hình, số bảng hoặc số công thức trong nguồn LaTeX.

## Đồ thị dữ liệu Chương 4

- Ghi nhãn trục bằng ký hiệu nhất quán với nội dung báo cáo, kèm đơn vị trong ngoặc khi đại lượng có đơn vị. Ví dụ dùng `t (s)`, `φ (°)` và `p (rad/s)`. Với đại lượng chuẩn hóa như `u_f`, chỉ ghi ký hiệu.
- Dùng chú giải trong hình để phân biệt các đường bằng ký hiệu ngắn gọn. Giữ màu và kiểu nét nhất quán cho cùng vai trò tín hiệu. Nếu các ô dùng cùng một nhóm đường, có thể dùng chung chú giải.
- Bỏ tiêu đề trong PDF đồ thị. Đặt tên hình và điều kiện thử trong `\caption` của LaTeX bên dưới hình. Viết nhận xét, số liệu nổi bật và giải thích kết quả trong đoạn văn đi kèm.
- Chỉnh phiên dữ liệu, segment, khoảng cắt và bố cục ghép hình trong [`plot_report.py`](../tools/rtt/plot_report.py). Chỉnh quy ước màu và kiểu nét dùng chung trong [`plot_session.py`](../tools/rtt/plot_session.py). CLI của file này dùng để xem một phiên riêng. Xem cú pháp trong [hướng dẫn công cụ](../tools/README.md#vẽ-một-phiên-dữ-liệu).
- Chạy `make report-plots` từ gốc repo để tái tạo các PDF vector trong `report/figures/ch04/{imu,simulation,gimbal,flight}/`. Sửa đồ thị ở mã nguồn và tạo lại PDF từ dữ liệu gốc trong `experiments/`.
- Khi đổi phiên hoặc khoảng cắt, đối chiếu lại mốc thời gian, đơn vị trục và các số liệu được dẫn trong phần đánh giá. Sau khi tạo lại hình, biên dịch báo cáo và xem các trang bị ảnh hưởng để kiểm tra nhãn trục, chú giải và khả năng phân biệt các đường.

## Bố cục và phạm vi sửa

- Giữ định dạng của mẫu trong `styles/thesis.sty`; chỉ đổi định dạng chung khi công việc thực sự cần hoặc người dùng yêu cầu.
- Tập trung cơ sở lý thuyết ở Chương 2, tính toán và thiết kế ở Chương 3, kết quả cùng đánh giá ở Chương 4; hạn chế lặp nội dung giữa các chương.
- Kết luận tóm tắt kết quả đạt được, không kể lại toàn bộ quá trình thực hiện.
- Giữ các file riêng theo cấu trúc hiện có; dùng `\input`/`\include` thay vì dồn mọi nội dung vào `main.tex`.
- Tôn trọng thay đổi của người dùng và các file họ đã thêm hoặc xóa. Chỉ sửa trong phạm vi công việc hiện tại.

## Đối chiếu nội dung giữa các chương

- Khi viết hoặc sửa một mục, đọc các phần mà mục đó dựa vào. Đối chiếu thuật ngữ tiếng Việt và tiếng Anh, chữ viết tắt, ký hiệu, hệ trục, dấu và đơn vị giữa nội dung, công thức, hình và bảng.
- Giữ trình tự nghiên cứu, thiết kế, chế tạo và đánh giá. Khi giới thiệu đề tài hoặc dẫn sang phần sau, nêu mục tiêu, chức năng và phạm vi. Trình bày lựa chọn, thông số thiết kế và kết quả tại mục có đủ căn cứ để giải thích chúng. Chẳng hạn, Chương 1 có thể nêu chức năng của khối đo và điều khiển, còn mã linh kiện xuất hiện ở mục tính chọn trong Chương 3. Chương 2 giải thích nguyên lý điều khiển, còn chu kỳ lấy mẫu của hệ thống được trình bày cùng thiết kế ở Chương 3. Nếu đã khảo sát và có căn cứ ngay trong Chương 1, có thể chốt cấu hình quadrotor tại mục đó.
- Trong Chương 3, giải thích các lựa chọn chính theo mạch yêu cầu, căn cứ tính chọn và quyết định thiết kế.
- Phân biệt thông số từ datasheet, giá trị tính toán và số đo thực nghiệm. Trong Chương 4, trình bày điều kiện thử, quan sát và số đo trước khi đưa ra nhận định. Khi so sánh kết quả, ghi rõ mốc so sánh và chỉ số. Giới hạn kết luận theo điều kiện đã kiểm chứng, chẳng hạn điều kiện thử trên gimbal. Dùng dữ liệu bay để hỗ trợ nhận định về bay.

## Kiểm tra trước khi bàn giao

- Với thay đổi nội dung LaTeX, bảng, hình hoặc định dạng, biên dịch từ thư mục `report/` bằng `latexmk main.tex`.
- Nếu cần chạy trực tiếp để chẩn đoán, dùng XeLaTeX và BibTeX theo cấu hình trong `latexmkrc`; chạy đủ lượt để ổn định tham chiếu và mục lục.
- Kiểm tra PDF bằng hình ảnh ở các trang bị ảnh hưởng và trang liền kề. Đặc biệt xem kích thước ảnh, chú thích, bảng, ngắt trang, khoảng trắng và chữ tràn.
- Không chỉ dựa vào việc biên dịch thành công. Không để tham chiếu hoặc trích dẫn chưa xác định trong phần vừa sửa.
- Bản PDF sinh tại `build/main.pdf`; giữ file build trong thư mục đang được Git bỏ qua.
- Nếu bản Markdown đối chiếu vẫn còn trong workspace và thuộc phạm vi công việc, đồng bộ với nội dung báo cáo. Không tự tạo lại file người dùng đã xóa.
- Trước khi commit, xem `git status` và `git diff` để rà thay đổi chưa stage. Sau khi stage, xem `git diff --cached` và chạy `git diff --cached --check`. Chỉ đưa vào commit các thay đổi thuộc phạm vi công việc.

## Biên dịch

Từ thư mục gốc dự án:

```sh
make report
```
