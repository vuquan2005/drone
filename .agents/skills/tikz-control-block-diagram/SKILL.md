---
name: tikz-control-block-diagram
description: Quy tắc vẽ sơ đồ khối hệ thống điều khiển (SISO, SIMO, MISO, MIMO, có nhiễu, phản hồi) bằng TikZ. Dùng khi người dùng yêu cầu vẽ/sửa sơ đồ khối, block diagram, bộ điều khiển, hàm truyền, vòng phản hồi, hệ đa biến bằng LaTeX/TikZ hoặc gói schemabloc.
---

# Skill: Vẽ sơ đồ khối điều khiển bằng TikZ

## 1. Nguyên tắc làm việc

1. Mặc định dùng **TikZ thuần với style tự định nghĩa** (mục 3). Chỉ dùng `schemabloc` khi người dùng yêu cầu rõ; khi đó không đoán tên macro, hãy dựa vào tài liệu gói (`texdoc schemabloc`) hoặc hỏi người dùng phiên bản.
2. Trước khi vẽ, xác định: các tín hiệu (vào, ra, sai lệch, điều khiển, nhiễu), các khối, các bộ cộng và dấu của từng nhánh, các điểm rẽ nhánh, hệ là SISO hay MIMO.
3. Vẽ theo thứ tự: đường thuận, rẽ nhánh, đường phản hồi, nhiễu, nhãn và dấu.
4. Luôn đặt tên node có nghĩa (`C`, `G`, `H`, `e`, `br`) để sửa hình dễ.
5. Cuối cùng chạy checklist (mục 8) và trả về code biên dịch được, kèm danh sách `\usepackage`/`\usetikzlibrary` cần thiết.

## 2. Quy tắc bố cục

1. Tín hiệu chảy **trái sang phải**: đầu vào bên trái, đầu ra bên phải.
2. **Đường thuận** nằm ngang ở hàng trên; **đường phản hồi** ở hàng dưới, chảy phải sang trái.
3. Chỉ dùng đoạn **ngang hoặc dọc** (`--` thẳng hàng, `-|`, `|-`). Không vẽ đường chéo.
4. Căn thẳng các khối cùng hàng và ưu tiên bố cục thoáng. Dùng chiều rộng sẵn có để tăng khoảng trống quanh nhãn, bộ cộng và các đoạn rẽ. Với các tuyến tín hiệu song song, tăng khoảng cách giữa hàng nếu nhãn hoặc mũi tên nằm sát nhau.
5. Nhãn tín hiệu đặt **phía trên** mũi tên ngang, **bên trái/phải** mũi tên dọc, không đè lên đường.
6. Hạn chế giao cắt. Giao cắt **không** có chấm. Chấm đen chỉ đặt ở chỗ **rẽ nhánh thật sự**.
7. Mọi mũi tên có đầu mũi tên đúng chiều truyền tín hiệu.

## 3. Style chuẩn (preamble)

```latex
\usepackage{tikz}
\usetikzlibrary{arrows.meta, positioning, calc}

\tikzset{
  block/.style  = {draw, thick, rectangle, minimum height=2.2em, minimum width=3.6em},
  sum/.style    = {draw, thick, circle, inner sep=0pt, minimum size=0.6cm},
  branch/.style = {circle, fill, inner sep=0pt, minimum size=3pt},
  sig/.style    = {thick, -{Latex[length=2.5mm]}},          % tín hiệu vô hướng
  vsig/.style   = {line width=1.6pt, -{Latex[length=3mm]}}, % tín hiệu vector (MIMO)
  sgn/.style    = {font=\scriptsize}                        % dấu +/- ở bộ cộng
}
```

## 4. Quy tắc phần tử

| Phần tử                                           | Hình vẽ                                      | Ghi chú                                               |
| ------------------------------------------------- | -------------------------------------------- | ----------------------------------------------------- |
| Khối (bộ điều khiển, đối tượng, cảm biến, bộ lọc) | Hình chữ nhật (`block`)                      | Bên trong ghi hàm truyền, ví dụ `$C(s)$`              |
| Bộ cộng / trừ                                     | Hình tròn nhỏ (`sum`)                        | Dấu `+`/`-` ghi gần đầu mũi tên vào, cỡ `\scriptsize` |
| Điểm rẽ nhánh                                     | Chấm đen (`branch`)                          | Một vào, nhiều ra, cùng giá trị                       |
| Tín hiệu                                          | Mũi tên (`sig`)                              | Nhãn bên trên hoặc bên cạnh                           |
| Khối phi tuyến (bão hòa, relay, vùng chết)        | Chữ nhật, vẽ đặc tính bên trong hoặc ghi tên | Ghi rõ tên khối                                       |
| Tín hiệu vector                                   | Mũi tên dày (`vsig`), nhãn in đậm            | Tùy chọn: gạch chéo `/` kèm số kênh                   |

## 5. Quy tắc vị trí tín hiệu

- Tham chiếu $r$ (hoặc $w$, $y_d$): vào bộ cộng sai lệch từ **bên trái**.
- Sai lệch $e = r - y_m$: ra khỏi bộ cộng, vào bộ điều khiển.
- Tín hiệu điều khiển $u$: ra khỏi bộ điều khiển.
- **Nhiễu tải/nhiễu đầu vào $d$**: qua bộ cộng ở đầu vào hoặc đầu ra đối tượng, vào từ **phía trên**.
- **Nhiễu đo $n$**: qua bộ cộng sau cảm biến trên nhánh phản hồi, vào từ **phía dưới**.
- Đầu ra $y$: lấy sau đối tượng, rẽ nhánh (chấm đen) để vừa ra ngoài vừa quay về phản hồi.
- Phản hồi âm: ghi dấu `$-$` ở đầu mũi tên phản hồi vào bộ cộng sai lệch.

## 6. Quy ước ký hiệu

| Ký hiệu      | Ý nghĩa                         |
| ------------ | ------------------------------- |
| $r$ / $R(s)$ | Tín hiệu đặt (tham chiếu)       |
| $e$ / $E(s)$ | Sai lệch                        |
| $u$ / $U(s)$ | Tín hiệu điều khiển             |
| $y$ / $Y(s)$ | Đầu ra                          |
| $y_m$        | Đầu ra đo được (sau cảm biến)   |
| $d$          | Nhiễu tác động lên hệ (tải)     |
| $n$          | Nhiễu đo                        |
| $C(s)$       | Bộ điều khiển                   |
| $G(s)$       | Đối tượng                       |
| $H(s)$       | Cảm biến / khâu phản hồi        |
| $F(s)$       | Bộ lọc tiền xử lý (prefilter)   |
| $D(s)$       | Bộ khử ghép (decoupler), nếu có |

- Chữ thường cho miền thời gian, chữ hoa kèm $(s)$ cho miền Laplace. **Giữ một kiểu thống nhất trong toàn hình.**
- Vector/ma trận in đậm: $\mathbf{u}$, $\mathbf{y}$, $\mathbf{G}(s)$.
- Tên trong hình phải khớp với tên trong phương trình của bài.

## 7. Quy tắc SISO, SIMO, MISO, MIMO

### Tín hiệu vector

1. Dùng mũi tên dày (`vsig`) và nhãn in đậm; có thể thêm `/` kèm số kênh.
2. Ma trận truyền $\mathbf{G}(s)$ cỡ $p \times m$ ($p$ đầu ra, $m$ đầu vào); ghi kích thước trong chú thích hình.

### Hai cách vẽ MIMO

- _Rút gọn_: một khối $\mathbf{G}(s)$, mũi tên dày vào/ra. Dùng khi phân tích tổng thể.
- _Khai triển_: vẽ từng $G_{ij}(s)$. Dùng khi cần thấy ghép chéo.

### Khai triển MIMO

1. Chỉ số $G_{ij}$: $i$ là **đầu ra**, $j$ là **đầu vào**.
2. Mỗi đầu vào $u_j$ rẽ nhánh (chấm đen) tới các $G_{1j}, G_{2j}, \dots$
3. Mỗi đầu ra $y_i$ có **một bộ cộng** gom $G_{i1}, G_{i2}, \dots$
4. Các nhánh ghép chéo ($i \ne j$) vẽ **nét đứt** (`dashed`) để phân biệt với đường chính.
5. Bộ điều khiển MIMO: khối $\mathbf{C}(s)$ dạng ma trận, hoặc khai triển như đối tượng. Bộ khử ghép $D(s)$ đặt giữa $\mathbf{C}$ và $\mathbf{G}$.
6. Phản hồi MIMO: dùng mũi tên dày cho cả vòng; bộ cộng sai lệch cũng là bộ cộng vector (có thể vẽ bằng ký hiệu bộ cộng thường, ghi chú vector).

**MISO**: mỗi đầu vào qua khối $G_i(s)$ riêng, tất cả vào **một bộ cộng**, ra $y$.
**SIMO**: một đầu vào rẽ nhánh (chấm đen) tới nhiều khối $G_i(s)$, mỗi khối cho một đầu ra $y_i$.

## 8. Checklist trước khi trả kết quả

- [ ] Mũi tên đúng chiều. Ghi nhãn các tín hiệu được dùng trong phần mô tả hoặc phương trình.
- [ ] Có dấu `+`/`-` ở **mọi** bộ cộng. Chừa khoảng trắng giữa dấu và đầu mũi tên ở kích thước xuất cuối cùng.
- [ ] Chấm đen chỉ ở chỗ rẽ nhánh. Nếu hai đường nét đứt giao nhau và dễ bị đọc thành điểm nối, chừa một khe nhỏ trên một đường tại giao điểm.
- [ ] Nhiễu $d$ vào từ trên, nhiễu đo $n$ vào từ dưới.
- [ ] Tín hiệu vector: mũi tên dày, nhãn in đậm, nhất quán.
- [ ] Không có đường chéo; các khối cùng hàng thẳng hàng.
- [ ] Ký hiệu khớp với phần phương trình trong bài.
- [ ] Nạp các thư viện TikZ và style mà hình sử dụng.

## 9. Mẫu code

Mỗi tệp dưới đây là một tài liệu LaTeX độc lập. Dùng `xelatex <tệp>.tex` để xem riêng hoặc đưa phần `tikzpicture` và các thư viện, style liên quan vào tài liệu đích.

- [SISO có nhiễu ở đầu vào và nhiễu đo](references/siso-disturbances.tex)
- [MISO với hai đầu vào](references/miso.tex)
- [MIMO rút gọn](references/mimo-compact.tex)
- [MIMO 2×2 khai triển với ghép chéo](references/mimo-expanded.tex)

## 10. Lỗi thường gặp và cách tránh

| Lỗi                         | Cách tránh                                           |
| --------------------------- | ---------------------------------------------------- |
| Chấm đen ở chỗ giao cắt     | Chỉ dùng `branch` khi tín hiệu thực sự rẽ nhánh      |
| Thiếu dấu `+`/`-` ở bộ cộng | Kiểm tra từng bộ cộng, đủ số dấu bằng số mũi tên vào |
| Nhãn đè lên đường           | Dùng `above`, `right`, `pos=` để dời nhãn            |
| Khối lệch hàng              | Dùng `right=... of`, không đặt tọa độ tay lẫn lộn    |
| Đường chéo                  | Chuyển sang `-\|` hoặc `\|-`                         |
| Trộn ký hiệu hoa/thường     | Chọn một kiểu cho cả hình                            |
| Nhầm chỉ số $G_{ij}$        | $i$ = đầu ra, $j$ = đầu vào                          |
