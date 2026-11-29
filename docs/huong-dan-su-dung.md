# Hướng dẫn sử dụng LAN Chat từ cơ bản đến nâng cao

LAN Chat dùng để nhắn tin và gửi file giữa các máy trong cùng mạng LAN, chạy trực tiếp trong terminal. Mỗi máy vừa nhận vừa gửi, không cần dựng một server riêng. Bạn có thể tập trước bằng nhiều cửa sổ terminal trên một máy, rồi chuyển sang demo giữa các máy trong nhóm.

**Cần họp gấp:** làm mục 1, đọc mục 3, tập mục 7 nếu có ba người, rồi dùng kịch bản ở mục 12. Mục tiêu là tự chạy được chương trình, chat hai chiều, gửi một file và xử lý được tình huống không thấy peer.

Quy ước: **peer** là một bản LAN Chat của người khác; **terminal** là cửa sổ chạy Python; **ô nhập** là dòng gõ ở đáy giao diện. Lệnh `python3 ...` hoặc `py ...` chạy ngoài ứng dụng. Lệnh `/chat`, `/send`… gõ trong ứng dụng rồi nhấn `Enter`.

## Mục lục

1. [Thực hành nhanh trong 10 phút](#1-thực-hành-nhanh-trong-10-phút)
2. [Cài đặt và chạy trên mạng LAN](#2-cài-đặt-và-chạy-trên-mạng-lan)
3. [Làm chủ bàn phím và giao diện](#3-làm-chủ-bàn-phím-và-giao-diện)
4. [Chat riêng và chuyển cuộc trò chuyện](#4-chat-riêng-và-chuyển-cuộc-trò-chuyện)
5. [Gửi và nhận file](#5-gửi-và-nhận-file)
6. [Xem lịch sử và quản lý dữ liệu](#6-xem-lịch-sử-và-quản-lý-dữ-liệu)
7. [Gửi cho nhiều người bằng Multi Peer](#7-gửi-cho-nhiều-người-bằng-multi-peer)
8. [Đổi trạng thái và cài đặt](#8-đổi-trạng-thái-và-cài-đặt)
9. [Thao tác nâng cao và giới hạn cần biết](#9-thao-tác-nâng-cao-và-giới-hạn-cần-biết)
10. [Bảng tra lệnh và phím](#10-bảng-tra-lệnh-và-phím)
11. [Xử lý sự cố](#11-xử-lý-sự-cố)
12. [Kịch bản demo trong buổi họp](#12-kịch-bản-demo-trong-buổi-họp)
13. [Bài luyện để thao tác thuần thục](#13-bài-luyện-để-thao-tác-thuần-thục)
14. [Giải thích ngắn khi nhóm hỏi](#14-giải-thích-ngắn-khi-nhóm-hỏi)

## 1 Thực hành nhanh trong 10 phút

### Chuẩn bị

Mở terminal tại thư mục dự án, nơi có `README.md`, `requirements.txt` và thư mục `src`. Dùng terminal tương tác như Windows Terminal, PowerShell hoặc terminal tích hợp của VS Code. Phóng rộng cửa sổ, khoảng 110 cột và 32 dòng sẽ dễ quan sát.

Linux hoặc macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Nếu đã cài đủ thư viện, bỏ qua bước cài. Các terminal mở thêm cần cùng dùng môi trường đã cài thư viện. Trên Linux/macOS, kích hoạt `.venv` ở từng terminal; trên Windows, gọi trực tiếp Python trong `.venv` như bên dưới.

### Phút 1 đến 3 mở hai bản ứng dụng

Mở **hai terminal riêng**, cùng đứng ở thư mục dự án.

| Terminal | Linux hoặc macOS sau khi kích hoạt môi trường | Windows PowerShell |
| --- | --- | --- |
| A | `python src/lanchat.py --name Khanh --port 5001` | `.\.venv\Scripts\python.exe src/lanchat.py --name Khanh --port 5001` |
| B | `python src/lanchat.py --name Tuan --port 5002` | `.\.venv\Scripts\python.exe src/lanchat.py --name Tuan --port 5002` |

Chờ vài giây để hai bản tìm thấy nhau. Nếu chưa thấy, gõ `/reload` trong mỗi bản. **Hai bản trên cùng máy dùng TCP khác cổng nhưng giữ cùng UDP mặc định 9999.**

Chạy chung thư mục phù hợp để tập thao tác nhanh, nhưng hai tiến trình cùng dùng `.chat_data/`, có thể ghi đè dữ liệu lưu của nhau. Muốn kiểm tra lưu lịch sử độc lập, dùng thư mục chạy riêng như mục 9. Khám phá nhiều bản cùng máy cũng phụ thuộc hệ điều hành và việc mạng cho phép broadcast.

### Phút 3 đến 5 chat hai chiều

Ở A, gõ từng dòng và nhấn `Enter`:

```text
/chat Tuan
Chào Tuấn, đây là tin nhắn thử.
```

Ở B:

```text
/chat Khanh
Tuấn đã nhận, thử trả lời tiếng Việt.
```

**Đạt yêu cầu:** hai bên thấy đúng nội dung và đúng người gửi. Nếu `Enter` chỉ mở peer thay vì gửi, đọc quy tắc `Ctrl+B` ở mục 3.

### Phút 5 đến 7 gửi file

Ở A, khi đang chat với Tuan:

```text
/send README.md
```

Ở B, file được nhận tự động. Nhấn `F4` để xem Downloads; bật điều hướng bằng `Ctrl+B` nếu cần, chọn dòng file bằng `↑↓`, nhấn `Enter` để mở thư mục chứa file. Mặc định, file từ Khanh nằm ở `downloads/Khanh/` dưới thư mục chạy của B.

**Đạt yêu cầu:** phía B có thông báo `Received ...`, file tồn tại và mở được. File nhỏ có thể truyền xong quá nhanh để nhìn rõ thanh phần trăm.

### Phút 7 đến 10 trạng thái và lịch sử

1. Trở về `F1`. Kiểm tra đang ở chế độ gõ; nếu prompt có `NAV`, nhấn `Ctrl+B` để tắt.
2. Gõ `/status away`; xem bên kia cập nhật trạng thái. Gõ `/status online` để trở lại.
3. Nhấn `F2` để xem lịch sử. Bật `Ctrl+B` nếu chưa ở điều hướng, dùng `↑↓` chọn peer, `Enter` mở lịch sử.
4. Nhấn `Ctrl+B` để trở về chế độ gõ nếu vẫn còn `NAV`.
5. Gõ `/logs` để xem sự kiện hệ thống.
6. Gõ `/quit` hoặc nhấn `Ctrl+C` khi kết thúc.

## 2 Cài đặt và chạy trên mạng LAN

### Điều kiện chạy

- Python **3.10 trở lên**; thư viện nằm trong `requirements.txt`: `prompt_toolkit` và `psutil`.
- Mỗi người dùng cùng phiên bản source code và kết nối cùng LAN có cho phép các máy giao tiếp với nhau.
- Cho phép chương trình nhận kết nối TCP và gói UDP qua firewall. Với Windows, chọn cho phép Python trên mạng Private khi hộp thoại xuất hiện.
- Tên không rỗng, tối đa 32 ký tự, không có dấu `|` hoặc xuống dòng. Đặt tên khác nhau để dễ chọn đúng người.

Chạy trên mỗi máy, thay tên phù hợp:

```bash
python src/lanchat.py --name "Nguyễn Quốc Khánh"
```

Lệnh trên dùng Python của môi trường đã kích hoạt. Nếu dùng Windows theo cách cài ở mục 1, thay `python` bằng `.\.venv\Scripts\python.exe`; Linux/macOS chưa kích hoạt môi trường thì dùng đường dẫn `.venv/bin/python`.

**Các máy khác nhau được dùng cùng TCP 5000.** Chỉ cần đổi `--port` khi cổng bị chiếm hoặc khi chạy nhiều bản trên cùng máy.

| Tham số | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `--name` | Tên hiển thị, bắt buộc mỗi lần khởi động | Không có |
| `--port` | Cổng TCP nhận chat và file | `5000` |
| `--udp-port` | Cổng UDP để khám phá peer | `9999` |

Ví dụ dùng một bộ cổng riêng cho cả nhóm:

```bash
python src/lanchat.py --name Khanh --port 5101 --udp-port 9988
```

Những người muốn tìm thấy nhau phải dùng cùng `--udp-port 9988`. Không có bước nhập IP server hoặc đăng nhập tài khoản.

## 3 Làm chủ bàn phím và giao diện

### Nhìn màn hình

| Vùng | Công dụng |
| --- | --- |
| Header trên cùng | Bốn tab Chat, History, Settings, Downloads; tên, trạng thái, cổng và chỉ số mạng |
| Online peers bên trái | Danh sách peer, trạng thái, tin gần nhất và số tin chưa đọc |
| Khung chính bên phải | Chat đang mở, System Logs, lịch sử, cài đặt hoặc danh sách file |
| Thanh truyền file | Tiến độ truyền; chỉ xuất hiện khi có dữ liệu truyền để hiển thị |
| Ô nhập dưới cùng | Gõ tin hoặc lệnh bắt đầu bằng `/` |

Chuột dùng để **cuộn chat bằng con lăn**. Chọn peer và chuyển tab bằng bàn phím hoặc lệnh; click chuột không chọn các mục này.

### Quy tắc quan trọng nhất là Ctrl B

Với cấu hình mặc định, có hai chế độ:

| Chế độ | Cách nhận biết | Enter và Space làm gì |
| --- | --- | --- |
| Gõ tin | Không có nhãn `NAV` và không đang chọn Multi-Peer | `Enter` gửi tin hoặc chạy lệnh; `Space` nhập khoảng trắng |
| Điều hướng | Prompt có `NAV` | `↑↓` chọn peer/mục; `Enter` mở mục; `Space` thao tác trên mục khi phù hợp |

Nhấn **`Ctrl+B` để bật hoặc tắt điều hướng**. Mở chat bằng `Enter`, chuyển tab hoặc kết thúc chọn nhiều người **không tự tắt** chế độ này.

**Thói quen cần luyện:** chọn peer → `Enter` mở chat → `Ctrl+B` tắt `NAV` → gõ tin → `Enter` gửi. Khi muốn gõ lệnh cũng kiểm tra điều này, vì `Enter` trong điều hướng sẽ mở mục thay vì chạy lệnh.

Ở chế độ gõ, lệnh vẫn chạy khi đang ở tab History, Settings hoặc Downloads. Chuyển tab không tự đổi người nhận tin; xem lại cuộc chat trước khi gửi nội dung thường.

### Chuyển tab và cuộn

- `F1`: Chat. `F2`: History. `F3` hoặc `Ctrl+P`: Settings. `F4` hoặc `Ctrl+J`: Downloads.
- `PageUp` và `PageDown`: cuộn lịch sử chat, không cần bật `NAV`.
- Khi cuộn lên, tiêu đề có `▲n`; dùng `PageDown` để về cuối xem tin mới.
- `/help`: mở trợ giúp; nhấn `Esc` để đóng. `F1` là về Chat, không phải mở trợ giúp.
- `Ctrl+K`: xóa nội dung đang gõ, hữu ích khi nhập nhầm.

## 4 Chat riêng và chuyển cuộc trò chuyện

### Mở chat bằng lệnh

```text
/list
/chat Tuan
Bạn kiểm tra giúp mình phần gửi file nhé.
```

Tên có khoảng trắng được viết nguyên sau lệnh, không cần dấu nháy:

```text
/chat Đàm Anh Tuấn
```

Cũng có thể dùng `/chat 1`, nhưng số thứ tự phụ thuộc danh sách hiện tại. Khi demo, chọn bằng tên riêng biệt sẽ dễ kiểm soát hơn.

### Mở chat bằng bàn phím

1. Nhấn `F1`.
2. Bật `NAV` bằng `Ctrl+B` nếu chưa bật.
3. `↑↓` chọn peer, `Enter` mở chat.
4. Tắt `NAV` bằng `Ctrl+B`.
5. Gõ nội dung và nhấn `Enter`.

Peer có thể đang `away` mà vẫn nhận tin. Khi có tin ở cuộc trò chuyện khác, sidebar có badge số tin chưa đọc. Chọn lại peer đó để đọc.

### Chuyển người nhận và rời chat

```text
/chat Vu
Vũ kiểm tra giao diện nhé.
/chat Tuan
Tuấn kiểm tra discovery nhé.
```

Chuyển người đang xem vẫn giữ được các kết nối chat khác. Chương trình có thể nhận tin từ nhiều người đồng thời.

| Lệnh | Tác dụng |
| --- | --- |
| `/logs` | Về System Logs, bỏ lựa chọn người nhận; không chủ động đóng các socket chat đã mở |
| `/leave` | Đóng kết nối chat hiện tại và bỏ lựa chọn Multi-Peer; ứng dụng vẫn chạy |
| `/quit` hoặc `Ctrl+C` | Thoát ứng dụng, đóng các kết nối và ghi dữ liệu còn lại |

Mở `/chat` với peer đã offline có thể hiển thị lịch sử lưu. Muốn gửi tiếp, chờ họ online rồi mở lại `/chat <tên>` để có kết nối.

## 5 Gửi và nhận file

### Gửi một file

Trước tiên mở chat với người nhận, rồi dùng:

```text
/chat Tuan
/send README.md
```

Đường dẫn tương đối tính từ **thư mục bạn chạy lệnh Python**, không phải tự động từ thư mục `src`.

Ví dụ đường dẫn tuyệt đối:

```text
/send /home/ban/Documents/bao cao.pdf
```

Windows:

```text
/send C:\Users\Ban\Documents\bao cao.pdf
```

**Không bọc đường dẫn trong dấu nháy.** Bộ phân tích lệnh lấy toàn bộ phần sau `/send ` làm đường dẫn, nên khoảng trắng đã được giữ nguyên; dấu nháy sẽ trở thành một phần tên file. Trong ô lệnh này, nên dùng đường dẫn đầy đủ thay vì `~`, `$HOME` hoặc `%USERPROFILE%` vì chúng không được shell mở rộng.

Mỗi lần `/send` nhận một file, không nhận thư mục hay mẫu `*.pdf`. Muốn gửi thư mục, nén thành ZIP trước, rồi gửi file ZIP.

### Nhận file và kiểm tra kết quả

- Bên nhận **tự nhận file**, không có bước bấm Accept.
- Mặc định file về `downloads/<tên người gửi>/`. Tắt tùy chọn thư mục con theo peer thì file nằm thẳng trong `downloads/`.
- Nếu tên đã có, bản mới được đổi thành dạng `bao cao (1).pdf`, `bao cao (2).pdf`…
- Khi đang nhận, chương trình ghi file `.part`; nhận đủ số byte mới đổi thành tên chính thức. Khi xử lý được lỗi nhận, chương trình xóa phần dở.
- Gửi và nhận chạy nền qua kết nối TCP riêng, có thể tiếp tục chat trong lúc truyền.

Phía gửi hiện `Sent ...`; phía nhận hiện `Received ...`. **Để kết luận demo thành công, kiểm tra file tại máy nhận**, vì phía gửi không có thông báo xác nhận ứng dụng từ bên nhận sau khi lưu file.

### Downloads và popup truyền file

**Downloads** lưu danh sách file đã gửi và đã nhận qua các phiên:

1. Nhấn `F4` hoặc gõ `/downloads`.
2. Bật `NAV` nếu cần.
3. `↑↓` chọn dòng; `Enter` mở thư mục chứa file, phím `o` mở file bằng ứng dụng mặc định.
4. Muốn lọc theo người, dùng `/downloads Tuan` khi ở chế độ gõ. Muốn trở về toàn bộ, dùng `/downloads` không kèm tên.
5. `F1` về Chat; tắt `NAV` trước khi gõ tiếp.

`F7` mở popup các file đang hoặc vừa truyền trong phiên. Trong popup: `↑↓` chọn, `Enter` mở thư mục, `o` mở file, `Esc` hoặc `F7` đóng. Phím `c` hoặc `Delete` ở popup xóa các dòng tiến độ khỏi giao diện phiên; **không hủy truyền, không xóa file trên đĩa**.

### Khi truyền lỗi

Xem `/logs`, kiểm tra file nguồn, kết nối và thư mục đích, sau đó chạy lại `/send`. Bản hiện tại không có lệnh tiếp tục từ vị trí đã ngắt; gửi lại sẽ truyền từ đầu. Để thấy rõ phần trăm khi demo, chuẩn bị file lớn hơn README nhưng vừa đủ cho buổi họp.

## 6 Xem lịch sử và quản lý dữ liệu

### Đọc lại cuộc trò chuyện

```text
/history
/history Tuan
```

Hoặc `F2` → bật `NAV` → `↑↓` chọn peer → `Enter`. Xem được lịch sử của peer offline đã có dữ liệu lưu. `PageUp/PageDown` cuộn nội dung.

### Dữ liệu nằm ở đâu

Các đường dẫn dưới đây tính từ thư mục chạy chương trình:

| Đường dẫn | Nội dung |
| --- | --- |
| `.chat_data/config.json` | Cài đặt giao diện và hành vi người dùng |
| `.chat_data/history.json` | Danh sách peer và lịch sử tin nhắn |
| `.chat_data/transfers.json` | Thông tin các lần gửi và nhận file |
| `downloads/` hoặc thư mục đã cấu hình | File thực tế nhận về |

Mặc định có tự lưu; khi thoát bình thường ứng dụng cũng ghi dữ liệu còn lại. Tắt “Tự động lưu lịch sử” chỉ tắt việc ghi tự động theo sự kiện, **không đồng nghĩa tắt hoàn toàn lưu lịch sử**: `/setting save` và lúc thoát vẫn có thể ghi.

Lịch sử đối tác được nhận diện bằng **IP + TCP port + UDP port**, thay vì chỉ tên hiển thị. Đổi tên mà giữ bộ địa chỉ này thì có thể nối lại lịch sử; đổi IP hoặc cổng có thể làm xuất hiện một peer lịch sử khác. Để demo khôi phục, giữ địa chỉ mạng, cổng và thư mục chạy nhất quán.

### Xóa lịch sử

Xóa một peer cụ thể:

```text
/del Tuan
```

`/del` không tham số áp dụng cho các peer đang được chọn trong Multi-Peer, hoặc peer hiện tại nếu không có lựa chọn nhiều người. `Delete` trong `NAV` cũng xóa theo ngữ cảnh. **Thao tác này chạy ngay, không có bước xác nhận.** Dùng tên rõ ràng khi luyện để tránh xóa nhầm.

Settings → “Lưu trữ & File” → “Xóa toàn bộ lịch sử cục bộ” sẽ xóa lịch sử và metadata truyền file ngay. `Esc`/hủy Settings không khôi phục được hành động này. File đã tải trên đĩa vẫn còn; chỉ mục Downloads có thể mất vì metadata đã bị xóa.

Nếu cần sao lưu, thoát mọi bản đang dùng cùng thư mục dữ liệu trước, rồi sao chép `.chat_data/` cùng thư mục downloads sang nơi khác.

## 7 Gửi cho nhiều người bằng Multi Peer

### Hiểu đúng người nhận

Multi-Peer cho phép chọn nhiều người rồi gửi cùng nội dung qua từng kết nối riêng. Ví dụ A gửi cho B và C: B nhận tin từ A, C nhận tin từ A; tin B trả lời A không tự chuyển sang C. Đây là thao tác gửi nhiều người, không phải phòng nhóm có danh sách thành viên chung.

Để luyện trên một máy, mở thêm terminal C:

```bash
python src/lanchat.py --name Vu --port 5003
```

Dùng cùng môi trường Python và UDP với A, B như mục 1.

### Quy trình gửi một tin cho hai người

1. Ở A, nhấn `F1`, về chế độ gõ.
2. Gõ `/multi`, nhấn `Enter`. Ứng dụng vào chọn nhiều người, tự bật điều hướng, prompt hiện `MULTI`.
3. `↑↓` tới Tuan, nhấn `Space` để tick.
4. `↑↓` tới Vu, nhấn `Space` để tick. Kiểm tra cả hai đã được thêm; peer phải kết nối được mới dùng làm người nhận.
5. Nhấn `Enter` để kết thúc chọn và giữ danh sách người nhận.
6. **Nhấn `Ctrl+B` để tắt `NAV`**, chuyển sang gõ.
7. Gõ `Nhóm mình họp lúc 20 giờ nhé.` rồi `Enter`.
8. Kiểm tra B và C cùng nhận tin đúng một lần.

Sau một lần gửi **tin nhắn thường**, chương trình tự bỏ lựa chọn nhiều người, kể cả lần gửi có lỗi. Muốn gửi tin chung lần nữa, chọn lại. Trước khi gửi riêng tiếp theo, dùng `/chat Tuan` hoặc `/chat Vu` để xác định rõ người nhận.

### Hủy lựa chọn

Nếu vẫn ở bước đang chọn `MULTI`, nhấn `Enter` để kết thúc chọn trước, rồi tắt `NAV` bằng `Ctrl+B`. Sau đó gõ:

```text
/multi off
```

Lệnh này bỏ lựa chọn rõ ràng kể cả khi đã kết thúc bước chọn. `/multi` không tham số có nghĩa bật hoặc tắt **chế độ chọn**; sau khi đã nhấn `Enter` kết thúc chọn, gọi lại nó có thể mở bước chọn mới. Dùng `/multi off` khi mục tiêu là hủy chắc chắn, hoặc `/chat <tên>` để chuyển sang chat riêng.

### Gửi file cho nhiều người

Làm bước 1–6 ở trên, rồi:

```text
/send README.md
```

Mỗi người được một luồng truyền riêng. Khác với tin nhắn thường, lệnh `/send` **không tự bỏ lựa chọn nhiều người** trong bản hiện tại. Gửi xong, chạy `/multi off` hoặc `/chat <tên>` trước khi tiếp tục trao đổi riêng.

## 8 Đổi trạng thái và cài đặt

### Online và away

```text
/status away
/status online
```

`away` báo đang bận và tạm tắt toast/bíp cho tin mới; vẫn nhận tin và file, vẫn hiện diện trên mạng. Trạng thái được gửi qua UDP ngay khi đổi. `away` không phải đăng xuất; muốn kết thúc chương trình dùng `/quit`.

### Các lệnh cài đặt nhanh

Chạy từng dòng phù hợp với nhu cầu:

```text
/setting show
/setting theme dracula
/setting theme dark-green
/setting downloads ./downloads-demo
/setting save
```

`/setting downloads` không kèm đường dẫn cho biết thư mục đang cấu hình. Các theme có sẵn: `dark-green`, `cyan-blue`, `dracula`, `monochrome`. `/config` là tên lệnh tương đương `/setting`.

Đổi tên trong phiên:

```text
/setting name Khanh Demo
```

Lệnh đổi tên mở lại Settings; nhấn **`Ctrl+S`** để lưu và trở về Chat, rồi xác nhận tên trên header. Khi khởi động phiên sau, vẫn cần truyền `--name` mong muốn. Nếu phía bên kia đang giữ kết nối chat cũ và còn hiện tên cũ, hai bên có thể `/leave` rồi mở `/chat` lại để bắt tay với tên mới.

### Thao tác trong Settings

1. Nhấn `F3` hoặc gõ `/setting`.
2. Bật `NAV` bằng `Ctrl+B` nếu cần.
3. `←→` chuyển nhóm cài đặt, `↑↓` chọn mục.
4. `Enter` hoặc `Space` đổi giá trị bật/tắt, chuyển lựa chọn; với ô văn bản/số, `Enter` bắt đầu sửa.
5. Khi sửa văn bản: `Backspace` xóa nội dung cũ từng ký tự, gõ giá trị mới, `Enter` chốt vào bản nháp. `Esc` bỏ phần sửa ô đó.
6. **`Ctrl+S` lưu cài đặt và về Chat.** Nên chốt ô đang sửa bằng `Enter` trước khi lưu.
7. Khi đang ở danh sách Settings trong `NAV`, `Ctrl+Z` hoàn tác bản nháp; `Esc` hủy bản nháp và về Chat. Nếu vừa dùng điều hướng vùng bằng `Ctrl+Arrow`, có thể cần `Esc` một lần để trả focus về ô nhập trước.
8. Tắt `NAV` nếu còn bật trước khi gõ tin tiếp.

| Nhóm | Các mục hữu ích |
| --- | --- |
| Hiển thị | Tên, bảng màu, kiểu bong bóng, thời gian, xem trước tin |
| Thông báo | Toast, âm báo, báo peer online/offline, thông báo desktop |
| Lưu trữ & File | Thư mục tải về, thư mục con theo peer, tự lưu, xóa lịch sử, mở downloads |
| Phím tắt & Broadcast | Kiểu điều hướng, chu kỳ broadcast, thanh broadcast, FPS, các mục cấu hình phím |

Để demo ổn định, giữ chu kỳ broadcast mặc định **3 giây**. Màn hình cho nhập 1–60 giây nhưng timeout peer hiện cố định **10 giây**; tăng chu kỳ quá lớn có thể khiến peer bị báo offline giữa hai lần phát. FPS mặc định 24; có lựa chọn 12 và 60.

## 9 Thao tác nâng cao và giới hạn cần biết

### Chạy nhiều bản với dữ liệu độc lập

Mỗi bản lưu dữ liệu theo thư mục làm việc. Để mô phỏng các máy độc lập, chạy từ các thư mục khác nhau và gọi file Python bằng đường dẫn tuyệt đối.

Ví dụ **Linux trên máy hiện tại**, chạy ở thư mục repo và đã kích hoạt `.venv`, terminal A:

```bash
LANCHAT_REPO="$PWD"
mkdir -p /tmp/lanchat-demo-a
cd /tmp/lanchat-demo-a
"$LANCHAT_REPO/.venv/bin/python" "$LANCHAT_REPO/src/lanchat.py" --name Khanh --port 5001
```

Terminal B bắt đầu tại repo, làm tương tự với `/tmp/lanchat-demo-b`, tên Tuan và cổng 5002. Terminal C dùng `/tmp/lanchat-demo-c`, tên Vu và cổng 5003. Trong cách chạy này, `/send README.md` không còn trỏ đến README của repo; hãy dùng đường dẫn tuyệt đối đến file nguồn.

Windows PowerShell, bắt đầu từ repo trong từng terminal:

```powershell
$LanChatRepo = (Get-Location).Path
$LanChatDemo = Join-Path $env:TEMP 'lanchat-demo-a'
New-Item -ItemType Directory -Force -Path $LanChatDemo | Out-Null
Set-Location $LanChatDemo
& "$LanChatRepo\.venv\Scripts\python.exe" "$LanChatRepo\src\lanchat.py" --name Khanh --port 5001
```

Đổi hậu tố thư mục, tên và cổng cho từng bản. Thư mục đã dùng vẫn chứa dữ liệu từ lần luyện trước.

### Đọc chỉ số mạng

| Chỉ số | Cách hiểu khi demo |
| --- | --- |
| TCP và UDP trên header | Cổng của bản ứng dụng đang chạy |
| Broadcast Active | Vừa nghe được HELLO; số giây là thời gian từ HELLO gần nhất được nghe, không phải số peer hay tốc độ truyền file |
| Broadcast Listening hoặc Quiet | Chưa nghe được peer gần đây; có thể bạn là người duy nhất hoặc mạng chặn broadcast |
| Signal Strong, Fair, Weak | Ước lượng RTT qua `ping` tới peer đang chọn, không phải cường độ sóng Wi-Fi |
| Signal Measuring hoặc Idle | Chưa có số đo hữu ích; ping có thể bị chặn dù chat TCP vẫn hoạt động |
| Firewall | Chỉ báo hỗ trợ trên Windows; Linux/macOS có thể hiện N/A. Không thay thế việc thử kết nối thực tế |

`/reload` phát hiện diện ngay và làm mới các chỉ báo; không sửa firewall hay cấu hình router.

### Điều hướng từng vùng

Ngoài `Ctrl+B`, bản hiện tại có `Ctrl+↑↓←→` để chuyển vùng đang điều khiển giữa ô nhập, sidebar, khung chính và thanh file khi có. Sau đó dùng `↑↓` và `Enter` theo vùng. `Esc` trả focus về ô nhập. Vì có thêm trạng thái focus, chỉ nên tập cách này sau khi đã quen quy trình `Ctrl+B`; nếu `Enter` không gửi, trả focus về ô nhập và kiểm tra cả `NAV`.

### Những giới hạn ảnh hưởng trực tiếp đến thao tác

- Không có tài khoản, phòng nhóm dùng chung, hàng đợi gửi offline hoặc đồng bộ lịch sử giữa các máy.
- Không có lệnh `/connect <IP>` trong bản hiện tại. `/chat` tìm trong peer đã khám phá hoặc lịch sử, không phải cú pháp kết nối IP tùy ý.
- Gửi file không có bước chấp nhận, tạm dừng hoặc tiếp tục từ vị trí cũ; `F7` → `c` chỉ ẩn tiến độ.
- Nội dung bắt đầu bằng `/` được xử lý như lệnh; hiện không có cú pháp escape riêng để gửi nguyên một dòng bắt đầu bằng `/`.
- Các mục “Mở /downloads”, “Mở Settings”, “Mở History” trong Settings có lưu giá trị, nhưng phần gắn phím hiện dùng `F1–F4`, `Ctrl+P`, `Ctrl+J` cố định. Khi luyện, dùng phím cố định hoặc lệnh; không dựa vào việc đổi các mục này để có binding mới.

## 10 Bảng tra lệnh và phím

### Lệnh trong ô nhập

Các ký hiệu `<...>` là phần phải thay bằng giá trị thật; `[...]` là tùy chọn. Không gõ dấu ngoặc.

| Lệnh | Ví dụ hoặc công dụng |
| --- | --- |
| `/help` hoặc `/` | Mở trợ giúp; `Esc` đóng |
| `/list` | Xem peer đang online |
| `/reload` | Phát HELLO ngay, làm mới discovery và chỉ báo |
| `/chat <tên hoặc số>` | `/chat Tuan` mở chat hoặc lịch sử peer đã biết |
| `/send <đường dẫn>` | `/send README.md`, gửi cho peer hiện tại hoặc những peer đang chọn |
| `/leave` | Đóng chat hiện tại, bỏ lựa chọn nhiều người |
| `/logs` | Về System Logs |
| `/multi` | Bật/tắt bước chọn nhiều người |
| `/multi off` | Bỏ chế độ chọn và mọi lựa chọn nhiều người |
| `/history [tên hoặc số]` | `/history Tuan` xem lịch sử |
| `/downloads [tên peer]` | `/downloads Tuan`; không tham số để xem tất cả |
| `/status online` | Trạng thái đang sẵn sàng |
| `/status away` | Trạng thái bận, tắt toast/bíp tin mới |
| `/setting` hoặc `/config` | Mở Settings |
| `/setting show` | In giá trị cài đặt vào log |
| `/setting theme <theme>` | Đổi và lưu bảng màu |
| `/setting name <tên>` | Đổi tên trong phiên, mở Settings; `Ctrl+S` chốt |
| `/setting downloads [thư mục]` | Xem hoặc đổi nơi nhận file |
| `/setting save` | Lưu cấu hình và ghi dữ liệu lịch sử/truyền file |
| `/del [tên hoặc số]` | Xóa lịch sử ngay theo tên hoặc lựa chọn hiện tại |
| `/quit` | Thoát ứng dụng |

### Phím tắt cần nhớ

| Phím | Điều kiện và tác dụng |
| --- | --- |
| `Ctrl+B` | Bật/tắt `NAV` khi không ở popup hoặc đang sửa ô Settings |
| `F1`, `F2`, `F3`, `F4` | Chat, History, Settings, Downloads |
| `Ctrl+P`, `Ctrl+J` | Settings, Downloads |
| `F7` | Bật/tắt popup truyền file |
| `↑↓` | Trong `NAV`: chọn peer hoặc mục; trong popup file: chọn dòng |
| `Enter` | Chế độ gõ: gửi/chạy lệnh; điều hướng: mở mục; chọn Multi-Peer: chốt lựa chọn |
| `Space` | Tick peer khi đang chọn Multi-Peer; đổi mục Settings khi điều hướng; gõ khoảng trắng khi ở chế độ gõ |
| `Tab`, `Shift+Tab` | Ở Chat và `NAV`: peer sau/trước; Settings: `Tab` xuống mục; Downloads: `Tab` đổi lọc |
| `PageUp`, `PageDown` | Cuộn chat |
| `Ctrl+K` | Xóa ô nhập |
| `Ctrl+S` | Trong Settings: lưu và về Chat |
| `Ctrl+Z` | Trong danh sách Settings và `NAV`: bỏ thay đổi bản nháp |
| `Delete` | Ở Chat/History trong `NAV`: xóa lịch sử; ở popup file: ẩn tiến độ phiên |
| `Esc` | Đóng popup; bỏ sửa ô Settings; trong `NAV` hủy Settings hoặc về Chat từ Downloads; trả focus nếu đang điều khiển vùng |
| `Ctrl+C` | Thoát hẳn ứng dụng, kể cả khi đang xem trợ giúp |

## 11 Xử lý sự cố

| Hiện tượng | Làm theo thứ tự |
| --- | --- |
| `No module named prompt_toolkit` hoặc `psutil` | Dùng đúng Python của `.venv`, cài `-m pip install -r requirements.txt` bằng chính Python đó |
| `Cannot listen on TCP port` hoặc address already in use | Kiểm tra có bản khác đang chạy; thoát bản cũ hoặc đổi `--port 5001`, `5002`… |
| Không thấy peer | Chờ vài giây → `/reload` ở cả hai → kiểm tra cùng UDP → kiểm tra cùng LAN, firewall và mạng có chặn giao tiếp giữa thiết bị không |
| Cùng Wi-Fi vẫn không thấy nhau | Kiểm tra có ở mạng khách hoặc bật client isolation; thử mạng LAN/hotspot khác cho phép thiết bị giao tiếp |
| Một peer hiện online rồi mất liên tục | Kiểm tra chu kỳ Broadcast đã tăng quá lớn chưa; đưa về 3 giây; kiểm tra kết nối mạng |
| Thấy peer nhưng không chat được | Đường UDP đã hoạt động; kiểm tra cổng TCP trên máy nhận, firewall và chương trình bên kia còn lắng nghe |
| `Enter` không gửi hoặc Space không gõ ra khoảng trắng | Đóng popup bằng `Esc`; kiểm tra nhãn `NAV`/`MULTI`; kết thúc chọn bằng `Enter` nếu cần, tắt `NAV` bằng `Ctrl+B`; trả focus bằng `Esc` nếu đang điều hướng vùng |
| `Esc` không thoát Settings | Nếu đang sửa ô, lần đầu chỉ bỏ sửa; bật `NAV` rồi `Esc` ở danh sách, hoặc dùng `Ctrl+S` để lưu và về Chat |
| Không biết đang chat ai | `F1` xem tiêu đề; chạy `/chat <tên>` trước khi gửi tin tiếp |
| `Use /chat <name> first` hoặc chưa chọn người | Mở lại `/chat <tên>` trước khi gửi |
| `File not found` | Bỏ dấu nháy quanh đường dẫn; kiểm tra thư mục chạy; thử đường dẫn tuyệt đối; chọn một file thật |
| Gửi file báo lỗi | Xem `/logs`, kiểm tra bên nhận, quyền ghi thư mục đích và file nguồn; mở lại chat, gửi lại từ đầu |
| Downloads không thấy file mong đợi | Dùng `/downloads` không tham số để bỏ lọc; xem đúng bản nhận, đúng thư mục làm việc và đường dẫn tải về |
| Mở file/thư mục không được | Kiểm tra file còn trên đĩa và có môi trường desktop; mở thủ công bằng file manager |
| Đổi tên mà phía kia còn hiện tên cũ trong chat | Chờ HELLO cập nhật danh sách; `/leave` rồi `/chat` lại để tạo handshake mới |
| Chữ hoặc khung hiển thị khó đọc | Dùng terminal hỗ trợ Unicode, phóng rộng cửa sổ, thử theme `monochrome` hoặc kiểu bong bóng `minimal` |
| Giao diện chỉ in từng dòng | stdin/stdout đang bị pipe/redirect; chạy trực tiếp trong terminal để có TUI và phím tắt |

Nếu chưa xác định lỗi, ghi lại: lệnh khởi động, tên hai máy, TCP/UDP của mỗi bên, lỗi trong `/logs`, bên nào thấy peer và bên nào không. Những thông tin này giúp nhóm phân biệt lỗi cài đặt, UDP discovery, TCP chat hay truyền file.

## 12 Kịch bản demo trong buổi họp

Chuẩn bị ba bản tên Khanh, Tuan, Vu; một file nhỏ để gửi nhanh và một file lớn hơn nếu cần nhìn tiến độ. Dùng các máy thật trong LAN nếu có; nếu tự luyện, dùng ba terminal với TCP khác cổng. Mở sẵn thư mục tải về của bên nhận.

| Thời lượng | Người thao tác và việc làm | Dấu hiệu thành công |
| --- | --- | --- |
| 0–1 phút | Cả ba khởi động, A chạy `/reload` | Sidebar có hai người còn lại |
| 1–2 phút | A `/chat Tuan`, gửi câu tiếng Việt; B mở A và trả lời | Hai bên nhận đúng tin |
| 2–3 phút | A `/chat Vu`, C gửi trả; chuyển lại Tuan | Phân biệt được cuộc chat và tin chưa đọc |
| 3–4 phút | A `/send` file cho Tuan; B mở Downloads và file thực tế | Có `Received`, đúng nội dung file |
| 4–5 phút | A chọn Tuan và Vu bằng `/multi`, chốt bằng `Enter`, `Ctrl+B`, gửi một tin | B và C nhận mỗi người một lần; lựa chọn nhiều người được bỏ |
| 5–6 phút | B `/status away`, sau đó `/status online` | A/C nhìn thấy trạng thái đổi |
| 6–7 phút | A vào `F2`, đọc tin cũ; vào `F3`, đổi theme và `Ctrl+S` | Thao tác tab và lưu cài đặt thành thạo |
| 7–8 phút | C `/quit`; A quan sát danh sách, vào `/logs` | Peer rời mạng, các bản còn lại tiếp tục chạy |

Lời trình bày gợi ý: “Mỗi máy chạy cùng một ứng dụng. UDP dùng tìm các máy và báo trạng thái. Khi chọn một người, ứng dụng dùng TCP để chat. Gửi file mở thêm kết nối TCP riêng. Multi-Peer gửi một bản tin riêng cho từng người được chọn.”

Nếu cần demo lưu qua phiên, dùng thư mục dữ liệu riêng cho A/B/C, thoát A bình thường rồi chạy lại **cùng thư mục và cổng**, vào `F2` xem lịch sử. Để việc này sau khi các thao tác trực tiếp đã chạy ổn.

Không dùng thao tác xóa lịch sử ở dữ liệu thật chỉ để minh họa; nếu cần trình diễn xóa, dùng các bản demo trong thư mục riêng.

## 13 Bài luyện để thao tác thuần thục

### Vòng cơ bản

Thực hiện liên tục, hạn chế nhìn bảng tra:

1. Tự mở hai bản mà không trùng TCP.
2. Dùng `/chat` gửi hai tin và nhận câu trả lời.
3. Dùng `Ctrl+B` chọn peer bằng phím, mở chat, tắt `NAV`, gửi tiếp một tin có khoảng trắng.
4. Gửi `README.md`, tìm file thực tế ở bên nhận.
5. Đổi away rồi online.
6. Mở History, về Chat, xem System Logs, thoát bình thường.

**Đạt vòng cơ bản:** không nhầm nơi gõ lệnh và giải thích được lúc nào `Enter` gửi tin, lúc nào mở mục.

### Vòng nâng cao

1. Mở ba bản và gửi một tin cho hai người qua Multi-Peer.
2. Gửi riêng ngay sau đó bằng `/chat <tên>` và xác nhận người còn lại không nhận.
3. Chọn lại hai người để gửi file, rồi chủ động `/multi off`.
4. Đổi thư mục nhận file trên B; gửi lại và tìm đúng vị trí mới.
5. Đổi theme trong Settings, lưu bằng `Ctrl+S`; lần tiếp theo đổi thử rồi hủy bằng `Esc` trong `NAV`.
6. Thoát và mở lại một bản có dữ liệu riêng, kiểm tra lịch sử.

**Đạt vòng nâng cao:** biết phân biệt tin nhắn chung với phòng nhóm, biết lựa chọn còn giữ sau `/send`, biết chốt và hủy thay đổi Settings.

### Vòng xử lý tình huống

Trong dữ liệu demo, tự thử ba lỗi: chạy trùng TCP; gửi đường dẫn không tồn tại; để `NAV` bật rồi thử gửi tin. Tự nhận diện và khắc phục từng lỗi. Nếu làm được ba vòng, bạn đã nắm các thao tác chính để điều khiển demo và hỗ trợ bạn cùng nhóm.

## 14 Giải thích ngắn khi nhóm hỏi

| Câu hỏi | Trả lời ngắn |
| --- | --- |
| Server nằm ở máy nào? | Không có server trung tâm. Mỗi máy mở cổng TCP để nhận và đồng thời có thể chủ động kết nối máy khác |
| Có cần Internet không? | Chat và truyền file chạy trong LAN; cần môi trường có sẵn Python và thư viện, còn việc cài thư viện có thể cần Internet |
| Vì sao cùng máy phải khác TCP? | Mỗi bản cần cổng lắng nghe riêng; trên các máy khác nhau có thể cùng dùng 5000 |
| Vì sao UDP phải giống nhau? | Các bản phải cùng gửi/nghe ở cổng discovery để tự tìm thấy nhau |
| Bao lâu phát hiện peer? | HELLO mặc định khoảng 3 giây một lần, có dao động nhỏ; `/reload` phát ngay; peer im lặng quá 10 giây bị loại ở lượt kiểm tra tiếp theo |
| UDP có gửi nội dung chat không? | UDP dùng HELLO/BYEUDP cho hiện diện; chat và file dùng TCP |
| Vì sao gửi file vẫn chat được? | File chạy trong luồng nền với kết nối TCP riêng |
| Gửi Multi-Peer có tạo nhóm không? | Mỗi người nhận tin riêng từ người gửi; không có phòng nhóm hay chuyển tiếp câu trả lời giữa các thành viên |
| Away có ngừng nhận không? | Vẫn nhận; đổi trạng thái và tắt toast/bíp cho tin mới |
| Tại sao đổi tên vẫn có lịch sử? | Khóa lưu đối tác dựa vào địa chỉ mạng và cổng, không chỉ tên |

Khi cần tìm sâu hơn: [đặc tả giao thức](dac-ta.md), [khung ứng dụng](khung-ung-dung.md), [ngân hàng câu hỏi vấn đáp](van-dap.md).

Các script kiểm tra sẵn có chạy từ thư mục repo bằng Python đã cài thư viện:

```bash
python tests/e2e_multi.py
python tests/e2e_network.py
python tests/smoke_tui.py
```

Chúng dùng dữ liệu tạm cho kiểm tra; xem kết quả thực tế của từng lần chạy. Việc kiểm tra tại một máy hỗ trợ chuẩn bị, còn demo nhiều máy cần thử trên đúng mạng LAN sẽ sử dụng.
