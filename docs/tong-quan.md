# **LAN Chat Socket Project — Tổng quan nhóm**

## **1\. Đồ án là gì**

Nhóm viết một chương trình chat chạy trong terminal, giống "Zalo mini trong mạng LAN" nhưng không có server trung tâm. Ai cũng chạy cùng một file (ví dụ python lanchat.py \--name Khánh). Hạn nộp: CN 29/11/2026. Ngôn ngữ: Python.

Chương trình tự làm 4 việc:

1. Tự tìm những người khác đang chạy chương trình trong cùng mạng Wi-Fi/LAN.  
2. Hiện danh sách ai đang online, kèm trạng thái online/away.  
3. Cho chọn một người để chat, nhắn bao nhiêu dòng cũng được.  
4. Cho gửi file cho người đang chat, có hiện % tiến độ.

### **UDP và TCP: mỗi giao thức một việc**

|  | UDP | TCP |
| :---- | :---- | :---- |
| Ví von | Cái loa phát thanh | Cuộc gọi điện thoại |
| Dùng cho | Tìm nhau \+ trạng thái online/away | Chat \+ gửi file |
| Cách chạy | Cứ 3 giây phát `HELLO\|Khánh` |  |
| Mất gói thì sao | Không sao, 3 giây sau phát lại | Không được mất: TCP đảm bảo đủ byte, đúng thứ tự |

Ai im lặng quá 10 giây (không nhận được HELLO) thì coi như offline, xóa khỏi danh sách và báo lên màn hình. Vì không có server, mỗi chương trình vừa là server (luôn mở cổng TCP chờ người khác gọi tới) vừa là client (chủ động gọi người khác).

### **Các phần khó cần hiểu kỹ**

**Framing (10% điểm).** TCP là dòng byte liên tục, không có ranh giới tin nhắn: gửi "hello" rồi "hi", bên kia có thể nhận "hellohi" dính liền hoặc "hel" rồi "lohi". Vì vậy mỗi tin có header ghi loại và độ dài; bên nhận gọi recv() lặp lại cho đến khi đủ đúng N byte (hàm recv\_exact). Hai bẫy: độ dài tính theo **byte** chứ không phải ký tự ("Chào" \= 4 ký tự nhưng 6 byte UTF-8); và khi ai đó kết nối tới, bên nhận không biết họ là ai, nên nhóm tự thêm tin chào HI\|\<tên\> ngay sau khi kết nối.

**Chat nhiều người (20% điểm).** Đang chat với Vũ mà Tuấn nhắn tới thì tin của Tuấn được lưu lại và báo \[\*\] New message from Tuấn (2 unread). Chương trình phải giữ nhiều kết nối TCP cùng lúc, mỗi người một lịch sử chat và một bộ đếm unread.

**Gõ phím không bị vỡ (15% điểm).** Tin mới đến khi đang gõ dở thì phải xóa dòng input, in tin lên trên, rồi vẽ lại dòng đang gõ. Nhóm dùng thư viện prompt\_toolkit với patch\_stdout(): tự xử lý việc này và chạy được cả Windows lẫn Linux.

**Đa luồng.** Mỗi việc chạy trên một thread riêng: main (bàn phím), UDP broadcaster, UDP listener, TCP acceptor, TCP receiver (mỗi kết nối một cái), file sender (mỗi lần gửi một cái). Dữ liệu dùng chung (danh sách online, lịch sử chat, unread) và việc in ra màn hình phải được bảo vệ bằng Lock.

**Gửi file trên kết nối riêng.** Bản cập nhật đề 09/11 cho phép mỗi kết nối một receiver, nên nhóm mở một kết nối TCP riêng chỉ để gửi file. Chat vẫn chạy bình thường trong lúc gửi.

**Xử lý lỗi (10% điểm).** Peer tắt ngang → báo và quay về prompt, không crash. Chat với người đã offline → báo lỗi. File không tồn tại hoặc gửi dở bị đứt → báo lỗi và xóa file nhận dở. Lệnh sai → hiện help ngắn.

Chi tiết giao thức và interface nằm trong tài liệu *Đặc tả giao thức \+ interface*.

## **2\. Phân công**

Mỗi module có một **owner** (viết code, chịu trách nhiệm chạy được) và một **reviewer cố định** (review mọi PR của module đó, phải tự giải thích lại được logic). Review xoay vòng nên mỗi phần code luôn có ít nhất 2 người hiểu sâu.

| Module | Owner | Reviewer | Việc cụ thể | Điểm liên quan |
| :---- | :---- | :---- | :---- | :---- |
| Giao thức \+ TCP chat | Khánh | Tuấn | Soạn đặc tả giao thức \+ interface; recv\_exact và framing; quản lý nhiều kết nối; /chat, /leave; lịch sử chat và unread; ghép code cuối | 20% \+ 10% |
| UDP discovery \+ gửi file | Tuấn | Vũ | Broadcaster, listener, danh sách online, timeout 10 giây; /list, /status; thông báo online/offline; gửi/nhận file trên kết nối riêng, % tiến độ, downloads/; chụp Wireshark cho báo cáo | 15% \+ 15% |
| Giao diện \+ tài liệu | Vũ | Khánh | Giao diện prompt\_toolkit; bộ phân tích lệnh, /help, /quit; hàm ui.show() có khóa cho mọi thread dùng; README; ghép báo cáo; kịch bản demo | 15% \+ 10% |

Mỗi owner tự xử lý lỗi (10% điểm) trong module của mình. Báo cáo: mỗi người viết phần module mình làm, Vũ ghép lại.

**Việc ai cũng phải tự làm:** milestone 1 (echo TCP client/server, gửi/nhận UDP broadcast, hàm recv\_exact) và tự bắt gói Wireshark ít nhất một lần. Hai việc này là nền tảng chắc chắn bị hỏi khi vấn đáp.

## **3\. Quy trình làm việc**

Nhóm làm chủ yếu online, nên quy trình dựa vào GitHub, check-in Messenger, 1 buổi họp online mỗi tuần và các buổi gặp nhau ở trường. Mục tiêu kép: làm xong đúng hạn, và cả 3 người đều giải thích được mọi phần khi vấn đáp cuối kỳ.

### **Git và PR**

* Nhánh main được bảo vệ: chỉ merge qua PR, cần ít nhất 1 approve của reviewer cố định.  
* Mỗi tính năng một branch, đặt tên theo module: tcp/framing, udp/discovery, ui/commands...  
* Việc cần làm theo dõi bằng GitHub Issues, gắn nhãn milestone (M1–M5) và người phụ trách.  
* Mỗi PR có mục **Giải thích**: đoạn code dùng khái niệm mạng gì, tại sao làm vậy, làm cách khác thì hỏng chỗ nào.  
* Reviewer chỉ approve khi tự giải thích lại được logic, không phải chỉ thấy code chạy.

### **Nhịp làm việc**

* **Check-in Messenger mỗi tối** trong nhóm chat: hôm nay làm gì, mai làm gì, đang vướng gì. Vướng quá nửa ngày thì báo ngay, không ngồi im.  
* **Họp online 1 buổi/tuần (\~60 phút):** sync tiến độ, chốt quyết định còn mở, demo và teach-back. Lịch: CN 15/11 (kick-off), CN 22/11, T7 28/11.  
* **Gặp ở trường theo lịch học chung:** cả nhóm học chung lớp nên tận dụng khoảng trống giữa các tiết để test trên nhiều laptop thật. Mang laptop đã cài sẵn code, dùng hotspot điện thoại vì Wi-Fi trường có thể chặn broadcast; trên Windows nhớ cho Python qua Firewall.  
* **Thứ Tư, thứ Bảy, Chủ nhật** không có lớp chung: đây là thời gian code chính.

### **Đảm bảo cả nhóm hiểu (cho vấn đáp)**

* **Teach-back:** ở buổi họp online hằng tuần, owner trình bày module của mình 10 phút; hai người còn lại hỏi như giáo viên vấn đáp. Câu nào không trả lời được thì ghi vào ngân hàng câu hỏi và tìm hiểu.  
* **Test chéo:** giai đoạn cuối, mỗi người test và tìm lỗi module không phải của mình.  
* **Ngân hàng câu hỏi vấn đáp:** tài liệu riêng, mỗi người thêm câu hỏi từ module mình trong lúc làm.  
* **Vấn đáp thử (T7 28/11):** mỗi người bị hỏi về module không phải của mình.

## **4\. Timeline**

Mọi tính năng phải chạy được trước T3 24/11. Mỗi tuần 1 buổi họp online (CN 15/11, CN 22/11, T7 28/11); các buổi test nhiều máy và checkpoint làm trực tiếp ở trường, xếp vào khoảng trống của lịch học chung.

| Thứ | Lớp học chung | Khoảng trống dùng được |
| :---- | :---- | :---- |
| T2 | PE 1 (7:30–11:10), Tư duy tính toán (13:30–17:10) | Trưa 11:10–13:30, sau 17:10 |
| T3 | KTĐC (7:30–11:10), Mạng máy tính (13:30–17:10) | Trưa 11:10–13:30, sau 17:10 |
| T4 | Không có | Tự code |
| T5 | Vi tích phân 2 (7:30–11:10), VTP2 thực hành (13:30–15:30) | Trưa 11:10–13:30, sau 15:30 |
| T6 | Tư duy tính toán thực hành (7:30–9:30) | Sau 9:30 |
| T7, CN | Không có | Họp online, tự code |

![timeline 13/11 – 29/11 · 3 mốc kiểm tra][image1]

timeline 13/11 – 29/11 · 3 mốc kiểm tra

Điều kiện qua mỗi mốc kiểm tra:

* **CN 15/11, online (kick-off):** ai cũng demo được milestone 1 của mình; giao thức và interface đã chốt.  
* **T3 17/11, ở trường (trưa):** chạy udp\_broadcast\_demo.py trên 3 laptop qua hotspot, xác nhận mạng và firewall ổn trước khi code discovery thật.  
* **T5 19/11, ở trường (sau 15:30) — checkpoint 1:** thấy nhau trên 2 máy, hiện online/offline đúng; 2 người chat qua lại được.  
* **CN 22/11, online:** teach-back cả 3 module, chốt việc tuần cuối.  
* **T3 24/11, ở trường (trưa hoặc sau 17:10) — checkpoint 2:** gửi file trong lúc vẫn chat; chat nhiều người có unread.  
* **T5 26/11, ở trường (sau 15:30):** test tắt ngang, mất mạng; mỗi người tự bắt Wireshark một lần.  
* **T7 28/11, online:** khóa code, vấn đáp thử, tập demo, hoàn thiện báo cáo.

Nếu một buổi ở trường không gặp được, dời sang khoảng trống gần nhất trong bảng trên; checkpoint không dời quá 1 ngày.

## **5\. Nộp bài và chấm điểm**

Phải nộp 4 thứ trước CN 29/11/2026:

1. Source code \+ README (cách cài, chạy, test).  
2. Báo cáo 5–10 trang: kiến trúc, mô hình thread, định dạng giao thức, khó khăn và cách giải quyết.  
3. Ảnh chụp Wireshark: gói UDP broadcast và bắt tay 3 bước của TCP, kèm giải thích ngắn.  
4. Demo trực tiếp 10 phút trên ít nhất 2 máy.

| Tiêu chí | Điểm | Module phụ trách |
| :---- | :---- | :---- |
| TCP chat (gửi/nhận bất cứ lúc nào, nhiều peer) | 20 | Khánh |
| UDP discovery, danh sách online, status | 15 | Tuấn |
| Gửi file có tiến độ, lưu đúng | 15 | Tuấn |
| Giao diện console không bị vỡ khi tin đến | 15 | Vũ |
| Thiết kế giao thức và framing | 10 | Khánh |
| Xử lý lỗi và ổn định | 10 | Cả nhóm |
| Báo cáo | 10 | Vũ ghép, cả nhóm viết |
| Demo và chất lượng code | 5 | Cả nhóm |
| **Tổng** | **100** |  |

[image1]: img/timeline.png