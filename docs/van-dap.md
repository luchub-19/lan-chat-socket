# LAN Chat — Ngân hàng câu hỏi vấn đáp

Mỗi thành viên phải trả lời được mọi câu, kể cả câu về module không phải của mình. Gợi ý trả lời chỉ là ý chính: hãy tự nói lại bằng lời của mình và chỉ được đoạn code tương ứng.

## 1. TCP, UDP và socket cơ bản

| Câu hỏi | Gợi ý trả lời | Xem ở đâu |
| --- | --- | --- |
| TCP khác UDP thế nào? | TCP: có kết nối (bắt tay 3 bước), tin cậy, đúng thứ tự, là dòng byte không có ranh giới. UDP: không kết nối, có thể mất/đảo gói, mỗi lần gửi là một datagram riêng có ranh giới | — |
| Tại sao discovery dùng UDP mà chat dùng TCP? | Discovery cần gửi cho tất cả mà không biết trước ai (broadcast, chỉ UDP làm được), mất một gói cũng không sao vì 3 giây sau gửi lại. Chat và file không được mất byte nào nên cần TCP | `discovery.py`, `chat.py` |
| Broadcast là gì? Địa chỉ `255.255.255.255` nghĩa là gì? | Gửi một gói tới mọi máy trong cùng mạng con. `255.255.255.255` là broadcast giới hạn, chỉ trong mạng LAN hiện tại, router không chuyển ra ngoài | `discovery.py` |
| `SO_BROADCAST`, `SO_REUSEADDR` dùng để làm gì? | `SO_BROADCAST`: hệ điều hành mới cho gửi tới địa chỉ broadcast. `SO_REUSEADDR`/`SO_REUSEPORT`: cho nhiều tiến trình cùng `bind` cổng 9999, cần khi chạy nhiều bản trên một máy | `discovery.py` |
| Một peer vừa là server vừa là client nghĩa là sao? | Nó luôn có socket `listen()`/`accept()` chờ người khác gọi tới, đồng thời có thể `connect()` tới người khác khi gõ `/chat` | `chat.py` |
| `bind`, `listen`, `accept`, `connect` làm gì? | `bind`: gắn socket vào IP + cổng. `listen`: bắt đầu chờ kết nối. `accept`: lấy một kết nối đã bắt tay xong, trả về socket mới riêng cho kết nối đó. `connect`: phía client khởi động bắt tay 3 bước | `chat.py` |
| Sao `accept()` trả về socket mới? | Socket lắng nghe chỉ để nhận kết nối mới; mỗi kết nối đã thiết lập có socket riêng để nhiều người nói chuyện song song | `chat.py` |
| Tại sao cần tin `HI` sau khi kết nối? | Bên nhận chỉ thấy IP và cổng nguồn ngẫu nhiên của bên gọi, không biết đó là ai và cổng lắng nghe của họ là gì. `HI` cho biết tên, cổng và mục đích (chat/file) | `protocol.py` |

## 2. Framing và giao thức

| Câu hỏi | Gợi ý trả lời | Xem ở đâu |
| --- | --- | --- |
| Tại sao TCP cần framing mà UDP thì không? | TCP là dòng byte: hai lần `send()` có thể đến dính nhau hoặc một lần `send()` đến thành nhiều mảnh. UDP giữ ranh giới: mỗi `recvfrom()` nhận đúng một datagram | `protocol.py` |
| `recv(1024)` có chắc nhận đủ 1024 byte không? | Không. Nó trả về từ 1 đến 1024 byte tùy dữ liệu đã đến, hoặc `b""` khi bên kia đóng. Vì vậy phải lặp đến khi đủ | `recv_exact` |
| Giải thích hàm `recv_exact` | Tạo buffer rỗng; lặp: `recv(n - đã có)`, nếu `b""` thì ném lỗi đóng kết nối, ngược lại nối vào buffer; dừng khi đủ n byte | `protocol.py` |
| Tại sao độ dài tính bằng byte, không phải số ký tự? | `recv` làm việc với byte. Tiếng Việt trong UTF-8 có ký tự 2–3 byte ("Chào" = 4 ký tự, 6 byte); dùng số ký tự thì đọc thiếu hoặc lố sang frame sau | `send_frame` |
| Mô tả giao thức của nhóm | Header một dòng kết thúc `\n`, các trường cách bằng `\|`, sau đó là đúng N byte payload. Các loại frame: `HI`, `MSG`, `FILE`, `BYE` |  |
| Nếu nội dung tin nhắn chứa `\|` hoặc `\n` thì sao? | Không sao: nội dung nằm trong payload, được đọc theo độ dài chứ không theo ký tự phân cách. Chỉ header mới không được chứa `\n` |  |
| Tại sao `sendall()` thay vì `send()`? | `send()` có thể chỉ gửi được một phần dữ liệu và trả về số byte đã gửi; `sendall()` tự lặp đến khi gửi hết | `send_frame` |
| Gửi file lớn thế nào mà không tốn RAM? | Đọc và gửi theo khối 64 KB, bên nhận ghi từng khối vào file; không bao giờ đọc cả file vào bộ nhớ | `filetransfer.py` |

## 3. Thread và lock

| Câu hỏi | Gợi ý trả lời | Xem ở đâu |
| --- | --- | --- |
| Tại sao cần nhiều thread? | `input()`, `recv()`, `recvfrom()`, `accept()` đều chặn (blocking): chờ đến khi có dữ liệu. Một thread chỉ chờ được một thứ, nên mỗi việc chờ cần một thread riêng | Đặc tả mục 1 |
| Kể tên các thread và mỗi cái chờ gì | Main (bàn phím), broadcaster (bộ hẹn 3 giây), listener (gói UDP), reaper (kiểm tra mỗi giây), acceptor (kết nối mới), receiver (socket của một kết nối), file sender (không chờ, chỉ gửi) | Sơ đồ đặc tả mục 1 |
| Race condition là gì? Cho ví dụ trong project | Hai thread cùng đọc/ghi một dữ liệu và kết quả phụ thuộc thứ tự chạy. Ví dụ: reaper đang xóa peer khỏi `peers` đúng lúc `/list` đang duyệt `peers` → lỗi "dictionary changed size during iteration" | `state.py` |
| Lock giải quyết thế nào? | Chỉ một thread được giữ lock tại một thời điểm; thread khác phải chờ. Mọi truy cập `peers`, `connections`, `history`, `unread`, `current` đều nằm trong `with lock:` | `state.py` |
| Tại sao không gọi `send()` khi đang giữ lock? | `send()` có thể chặn nếu mạng chậm; trong lúc đó mọi thread khác cần lock đều bị treo theo | Đặc tả mục 4 |
| Tại sao in ra màn hình cũng cần khóa? | Hai thread cùng in thì chữ bị chen lẫn vào nhau và dòng đang gõ bị vỡ | `ui.show()` |
| `prompt_toolkit` với `patch_stdout()` làm gì? | Giữ dòng nhập luôn ở cuối; khi có thread khác in, nó xóa dòng nhập, in nội dung lên trên rồi vẽ lại dòng đang gõ | `ui.py` |
| `daemon=True` nghĩa là gì? | Thread daemon tự kết thúc khi thread chính thoát, nên `/quit` không bị treo vì còn thread đang chờ `recv()` | `lanchat.py` |
| Có cách nào khác thread không? | `select`/`poll`: một thread theo dõi nhiều socket cùng lúc, xử lý socket nào có dữ liệu. Đề cho phép cả hai; nhóm chọn thread vì dễ viết và dễ đọc hơn **\[cập nhật nếu nhóm đổi\]** | — |

## 4. Xử lý lỗi

| Câu hỏi | Gợi ý trả lời | Xem ở đâu |
| --- | --- | --- |
| Làm sao biết bên kia đã ngắt kết nối? | Đóng bình thường: `recv()` trả `b""`. Crash hoặc rút mạng đột ngột: thường gặp `ConnectionResetError`, hoặc không có tín hiệu gì cho đến khi gửi thử | `chat.py` |
| Rút dây mạng một máy thì máy kia biết khi nào? | TCP có thể không báo ngay vì không có gói nào đến. Phía UDP sẽ phát hiện sau tối đa 10 giây khi không còn nhận `HELLO` | `discovery.py` |
| Tại sao timeout là 10 giây mà không phải 3 giây? | UDP có thể mất gói; chờ khoảng 3 chu kỳ để một hai gói bị mất không làm peer bị báo offline nhầm | `discovery.py` |
| Gửi file đứt giữa chừng thì sao? | Bên nhận biết vì nhận chưa đủ `size` byte mà kết nối đã đóng → báo lỗi và xóa file `.part`, để không bao giờ để lại file hỏng trông như file đúng | `filetransfer.py` |
| Tại sao ghi vào `.part` rồi mới đổi tên? | Người dùng chỉ thấy file hoàn chỉnh trong `downloads/`; file dở có tên khác nên dễ nhận ra và xóa | `filetransfer.py` |
| `/chat` tới người vừa offline thì sao? | `connect()` báo `ConnectionRefusedError` hoặc hết timeout 5 giây → báo lỗi, chương trình vẫn chạy | `chat.py` |
| Lỗi trong một thread receiver có làm sập chương trình không? | Không: vòng lặp của mỗi thread bọc trong `try/except`; lỗi chỉ kết thúc thread của kết nối đó và được báo ra màn hình | `chat.py` |

## 5. Wireshark

| Câu hỏi | Gợi ý trả lời | Xem ở đâu |
| --- | --- | --- |
| Lọc gói của project thế nào? | `udp.port == 9999` cho discovery; `tcp.port == 5000` cho chat và file | Ảnh trong báo cáo |
| Chỉ ra gói UDP broadcast | Địa chỉ đích `255.255.255.255`, cổng 9999, lặp lại mỗi khoảng 3 giây, phần data đọc được `HELLO\|...` |  |
| Chỉ ra bắt tay 3 bước | `SYN` (client → server), `SYN, ACK` (server → client), `ACK` (client → server); xảy ra khi gõ `/chat` | Ảnh trong báo cáo |
| Đóng kết nối trên Wireshark trông thế nào? | Các gói `FIN`/`ACK` khi `/leave` (đóng bình thường), hoặc `RST` khi chương trình bị tắt ngang | Tự bắt khi test |
| Tìm tin nhắn `MSG` trong Wireshark | Dùng *Follow TCP Stream*: thấy header `MSG\|<len>` và nội dung dạng text, vì nhóm không mã hóa |  |
| Tại sao bắt gói trên cùng một máy khó hơn? | Gói đi qua giao diện loopback chứ không qua card mạng; phải chọn đúng interface (`lo` trên Linux, *Npcap Loopback* trên Windows) | — |

## 6. Thiết kế của nhóm

Những câu "tại sao nhóm làm vậy". Cập nhật gợi ý trả lời sau buổi kick-off khi các quyết định đã chốt.

| Câu hỏi | Gợi ý trả lời | Xem ở đâu |
| --- | --- | --- |
| Tại sao gửi file trên kết nối TCP riêng? | Nếu chung kết nối chat, trong lúc đang đẩy hàng MB dữ liệu file thì tin nhắn phải xếp hàng chờ. Kết nối riêng giúp chat không bị chặn; đề cho phép từ bản cập nhật 09/11 | Đặc tả mục 3 |
| Tại sao định danh peer bằng `(ip, tcp_port)` mà không bằng tên? | Tên có thể trùng; nhiều bản chạy trên một máy có cùng IP nhưng khác cổng | Đặc tả mục 2 |
| Hai người cùng `/chat` nhau một lúc thì sao? | Theo quyết định của nhóm **\[điền sau kick-off\]** | `chat.py` |
| Tại sao chọn Python và `prompt_toolkit`? | Socket API gốc của Python đủ đáp ứng yêu cầu dùng native socket; `prompt_toolkit` xử lý việc vẽ lại dòng nhập và chạy được cả Windows lẫn Linux, còn cách đọc từng phím bằng `msvcrt` chỉ chạy trên Windows | `ui.py` |
| Unread hoạt động thế nào? | Tin từ người không phải `current` được thêm vào `history` và `unread += 1`; khi `/chat` sang người đó thì in các tin chưa đọc và đặt `unread = 0` | `chat.py` |
| Nếu làm lại, nhóm sẽ cải tiến gì? | Ví dụ: mã hóa tin nhắn (TLS), xác nhận nhận file bằng checksum, chat nhóm. Mỗi người chuẩn bị một ý của riêng mình | — |

## 7. Câu hỏi bổ sung

Mỗi người thêm câu hỏi từ module của mình trong lúc làm, và các câu không trả lời được ở buổi teach-back. Ghi tên người thêm để cả nhóm biết hỏi ai.

| Câu hỏi | Gợi ý trả lời | Xem ở đâu | Người thêm |
| --- | --- | --- | --- |
|  |  |  | Khánh |
|  |  |  | Tuấn |
|  |  |  | Vũ |
