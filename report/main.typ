// Báo cáo đồ án Socket — LAN Chat & File Sharing
// Biên dịch:  typst compile report/main.typ        (ra report/main.pdf)
// Xem trực tiếp khi viết:  typst watch report/main.typ
#import "template.typ": *

#let members = (
  (id: "25127076", name: "Nguyễn Quốc Khánh",
   email: "nqkhanh2510@clc.fitus.edu.vn", module: "Giao thức + TCP chat", share: "100 %",
   sign: "images/sign-khanh.png"),
  (id: "25127542", name: "Đàm Anh Tuấn",
   email: "datuan2535@clc.fitus.edu.vn", module: "UDP discovery + gửi file", share: "100 %",
   sign: "images/sign-tuan.png"),
  (id: "25127555", name: "Đỗ Tấn Hoàng Vũ",
   email: "dthvu2518@clc.fitus.edu.vn", module: "Giao diện + tài liệu", share: "100 %",
   sign: "images/sign-vu.png"),
)

#show: project.with(
  course: "CTT105 – Mạng máy tính",
  kind: "BÁO CÁO ĐỒ ÁN THỰC HÀNH",
  title: "LAN Chat & File Sharing",
  subtitle: [Đồ án Socket – Lập trình ứng dụng với TCP và UDP],
  group: "09",
  class: "25C04",
  members: members,
  lecturer: "Chung Thùy Linh",
  place-date: "Thành phố Hồ Chí Minh, ngày 29 tháng 11 năm 2026",
  short-title: "Đồ án LAN Chat – Nhóm 09",
)

// ================= Phần đầu (đánh số i, ii, iii...) =================

#heading(numbering: none)[Thông tin nhóm và phân công]

#align(center)[*Bảng A.* Thành viên, phân công và tỷ lệ đóng góp (có chữ ký xác nhận)]
#table(
  columns: (auto, 1.5fr, auto, 1.4fr, auto, 1.3fr),
  align: (center, left, left, left, center, center),
  [STT], [Họ và tên], [MSSV], [Phụ trách], [Tỷ lệ], [Chữ ký],
  ..members
    .enumerate()
    .map(((i, m)) => (str(i + 1), m.name, m.id, m.module, m.share,
      if "sign" in m { image(m.sign, width: 100%) } else { v(1.4cm) }))
    .flatten(),
)

#v(1em)
#align(center)[*Bảng B.* Thông tin nộp kèm]
#grid(
  columns: (auto, 1fr),
  column-gutter: 1.5em,
  row-gutter: 0.8em,
  [*Mã nguồn*], [#link("https://github.com/luchub-19/lan-chat-socket")],
  [*Chạy thử*], [Xem `README.md` và @pl-cai-dat],
)

#pagebreak()
#outline(title: "Mục lục", depth: 2)
#outline(title: "Danh mục hình ảnh", target: figure.where(kind: image))
#outline(title: "Danh mục bảng", target: figure.where(kind: table))

// ================= Nội dung chính (đánh số 1, 2, 3...) =================
// Đề yêu cầu 5–10 trang: kiến trúc, mô hình thread, định dạng giao thức,
// khó khăn và cách giải quyết, kèm ảnh Wireshark (UDP broadcast + bắt tay 3 bước).
#show: main-matter

#include "chapters/01-gioi-thieu.typ"
#include "chapters/02-kien-truc.typ"
#include "chapters/03-luong.typ"
#include "chapters/04-giao-thuc.typ"
#include "chapters/05-chuc-nang.typ"
#include "chapters/06-wireshark.typ"
#include "chapters/07-kho-khan.typ"
#include "chapters/08-ket-luan.typ"

#bibliography("refs.bib", title: "Tài liệu tham khảo", style: "ieee", full: true)

#show: appendix
#include "chapters/phu-luc.typ"
