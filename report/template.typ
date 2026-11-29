// Mẫu trình bày báo cáo đồ án — theo bố cục báo cáo N09_WLAN (bản LaTeX cũ).
// Chỉ sửa file này khi muốn đổi kiểu trình bày; nội dung nằm trong main.typ và chapters/.

// Ghi chú việc còn thiếu: hiện chữ đỏ để dễ dò trước khi nộp (tìm "TODO").
#let todo(body) = text(fill: red.darken(15%), weight: "bold")[[TODO: #body]]

// Khung giữ chỗ cho hình chưa có (thay bằng image(...) khi có ảnh thật).
#let placeholder(label, height: 5cm) = rect(
  width: 100%,
  height: height,
  stroke: (paint: luma(150), dash: "dashed"),
  align(center + horizon, text(fill: luma(110), style: "italic", label)),
)

#let project(
  course: "",
  kind: "BÁO CÁO ĐỒ ÁN THỰC HÀNH",
  title: "",
  subtitle: "",
  group: "",
  class: "",
  members: (),
  lecturer: "",
  place-date: "",
  short-title: "",
  body,
) = {
  set document(title: title, author: members.map(m => m.name))

  // ---- Chữ và đoạn ----
  // Times New Roman nếu máy có; Linux thường không có thì dùng Liberation Serif
  // (cùng kích thước chữ với Times) hoặc TeX Gyre Termes (font của báo cáo cũ).
  set text(
    lang: "vi",
    font: ("Times New Roman", "Liberation Serif", "TeX Gyre Termes"),
    size: 12pt,
  )
  set par(justify: true, leading: 0.75em, spacing: 1.1em, first-line-indent: 1.2em)
  show raw: set text(font: ("DejaVu Sans Mono", "Liberation Mono"), size: 9.5pt)
  show raw.where(block: true): block.with(
    width: 100%,
    fill: luma(246),
    inset: 8pt,
    radius: 3pt,
  )

  // ---- Đề mục ----
  set heading(numbering: "1.1.")
  show heading: set block(above: 1.5em, below: 0.9em)
  show heading.where(level: 1): set text(size: 14pt)
  show heading.where(level: 2): set text(size: 12.5pt)
  show heading.where(level: 1): it => {
    // Đánh số hình/bảng lại từ đầu mỗi chương: Hình 2.1, Bảng 3.2, ...
    counter(figure.where(kind: image)).update(0)
    counter(figure.where(kind: table)).update(0)
    counter(figure.where(kind: raw)).update(0)
    it
  }

  // ---- Hình, bảng ----
  set figure(numbering: n => numbering("1.1", counter(heading).get().first(), n))
  show figure.where(kind: image): set figure(supplement: [Hình])
  show figure.where(kind: table): set figure(supplement: [Bảng])
  show figure.where(kind: raw): set figure(supplement: [Đoạn mã])
  show figure.where(kind: table): set figure.caption(position: top)
  show figure.caption: set text(size: 11pt)
  show figure.caption: it => {
    let body = if it.numbering == none { it.body } else {
      context [*#it.supplement #it.counter.display(it.numbering):* #it.body]
    }
    // Chú thích đặt trên bảng phải dính vào bảng, không nằm lẻ cuối trang.
    if it.position == top { block(sticky: true, body) } else { body }
  }
  show figure: set block(breakable: true)
  // Hình không được tách ảnh và chú thích sang hai trang.
  show figure.where(kind: image): set block(breakable: false)
  set table(
    stroke: (x: none, y: 0.4pt + luma(170)),
    inset: (x: 6pt, y: 5pt),
    align: left + horizon,
  )
  show table.cell.where(y: 0): strong
  // Không cắt một dòng bảng sang hai trang (tránh nửa dòng lẻ loi sau hình nổi).
  set table.cell(breakable: false)
  show table: set par(justify: false)
  show table: set text(size: 11pt)

  // ---- Mục lục ----
  show outline.entry.where(level: 1): set text(weight: "bold")
  show outline.entry.where(level: 1): set block(above: 0.6em)
  show outline.entry: set block(below: 0.3em)

  // ---- Trang ----
  set page(
    paper: "a4",
    margin: (top: 2.5cm, bottom: 2.5cm, left: 3cm, right: 2cm),
    numbering: "i",
    header: {
      set text(size: 10pt, style: "italic")
      grid(columns: (1fr, 1fr), align: (left, right), short-title, course)
      v(-0.55em)
      line(length: 100%, stroke: 0.4pt)
    },
  )

  // ---- Trang bìa ----
  page(header: none, numbering: none)[
    #set align(center)
    #set par(first-line-indent: 0pt, justify: false)
    ĐẠI HỌC QUỐC GIA THÀNH PHỐ HỒ CHÍ MINH \
    *TRƯỜNG ĐẠI HỌC KHOA HỌC TỰ NHIÊN* \
    *KHOA CÔNG NGHỆ THÔNG TIN*
    #v(-0.3em)
    #line(length: 30%, stroke: 0.6pt)

    #v(1fr)
    #text(size: 13pt, kind) \
    Học phần: #course

    #v(2em)
    #text(size: 20pt, weight: "bold", upper(title)) \
    #v(0.3em)
    #subtitle

    #v(2.5em)
    #text(size: 13pt, weight: "bold")[Nhóm #group – Lớp #class]
    #v(0.5em)
    #table(
      columns: 3,
      stroke: none,
      align: left,
      inset: (x: 10pt, y: 4pt),
      table.hline(stroke: 0.8pt),
      table.header([STT], [MSSV], [Họ và tên]),
      table.hline(stroke: 0.4pt),
      ..members
        .enumerate()
        .map(((i, m)) => (
          str(i + 1),
          m.id,
          [#m.name#if m.at("leader", default: false) [ (Trưởng nhóm)]],
        ))
        .flatten(),
      table.hline(stroke: 0.8pt),
    )

    #v(1fr)
    #text(size: 13pt)[Giảng viên hướng dẫn: #lecturer]
    #v(2em)
    #text(size: 13pt, place-date)
  ]

  body
}

// `#show: main-matter` ngay trước Chương 1: sang trang mới, đánh số 1, 2, 3...
#let main-matter(body) = {
  set page(numbering: "1")
  counter(page).update(1)
  body
}

// `#show: appendix` trước phụ lục: đề mục thành "A.", hình/bảng thành "A.1".
#let appendix(body) = {
  counter(heading).update(0)
  set heading(numbering: "A.1.", supplement: [Phụ lục])
  set figure(numbering: n => numbering("A.1", counter(heading).get().first(), n))
  body
}
