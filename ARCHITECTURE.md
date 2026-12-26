# Kiến trúc và vận hành

## Luồng dữ liệu
Waitress phục vụ Flask cùng HTML, CSS và JavaScript thuần qua loopback. Không cần Node hoặc dịch vụ GPU. Trình duyệt lưu ID kết quả của từng bước trong bộ nhớ tab. Chạy lại bước trước sẽ loại liên kết tới kết quả cũ ở các bước sau. Tải lại trang mất trạng thái làm việc, bộ sưu tập vẫn còn. Đường dẫn thư mục do máy chủ cấp bằng UUID. Tệp người dùng không quyết định tên đường dẫn. Nội dung tải lên được giải mã bằng Pillow, áp hướng EXIF rồi chuyển sang BGR.

| API | Đầu vào | Kết quả |
|---|---|---|
| GET /status | Không | Xác minh tệp bằng digest, cache theo tiến trình |
| POST /align | photos từ 1 đến 3 tệp | id, images, state, info |
| POST /restore | id căn chỉnh, reference=yes nếu dùng ảnh mốc, strength, x, y, clean tùy chọn | PNG toàn ảnh, crop và sai khác tuyệt đối nếu có |
| POST /focus | id phục hồi, radius, cut | depth, mask, edge, effect |
| POST /archive | id phục hồi hoặc hiệu ứng và kind tương ứng | Tên PNG đã lưu |
| GET /search | q tiếng Anh hoặc bỏ tham số để xem tất cả | items chứa URL, tên, điểm |
| POST /rebuild | Không | Số ảnh |
| GET /export | Không | ZIP ảnh lưu trữ |

POST dùng form và header X-Studio=local. Không mở CORS. API đồng bộ, khóa chung giới hạn số phép xử lý nặng chạy đồng thời để tránh tăng bộ nhớ. Giao diện hiển thị trạng thái đang xử lý. Bản chạy local không có xác thực người dùng. Không mở ra Internet trực tiếp.

## Lựa chọn kỹ thuật
- SIFT tối đa 3500 điểm, tìm hai láng giềng gần nhất theo L2. Giữ tỉ số dưới 0,74. RANSAC 3 px tìm homography từ từng ảnh sang ảnh đầu. Cần ít nhất 12 inlier, 32% số cặp sau lọc và bao lồi phủ ít nhất 1% ảnh mốc. Loại tứ giác không lồi, biến dạng lớn hoặc khung trên 5,5 MP hay cạnh trên 4800. Dịch gốc sang tọa độ dương, warp mặt nạ độc lập, phối theo khoảng cách tới biên. Cắt dần cạnh có ít pixel hợp lệ nhất để tránh viền đen ảnh hưởng độ sâu. Giữ bản toàn khung để kiểm tra. Phương pháp cắt tham lam có thể mất nội dung.
- Gaussian 5×5 sigma 1,2 là mốc làm trơn. Non-local Means màu so các mảng 7×7 trong cửa sổ 15×15 để điều chỉnh trọng số theo độ giống nhau. Điều khiển h dùng cho cả độ sáng và màu. Có thể mất chi tiết khi h cao. Sai khác là |I − GT| từng kênh PNG, không tự đăng ký ảnh sạch.
- ONNX Runtime dùng tối đa 4 luồng nội toán tử, tải lười và dùng lại model. Depth Anything V2 Small nhận RGB chuẩn hóa ImageNet, kích thước bội 14, cạnh dài 518. Co khoảng phân vị 2–98 về [0,1]. Ánh xạ smoothstep trong khoảng ngưỡng ±0,12 rồi làm mềm sigma 2. Trộn ảnh sắc với nền Gaussian có chuẩn hóa trọng số nền nhằm giảm lẫn màu. Cache z.npy giúp chỉnh độ mờ không cần suy luận lại.
- Hai encoder lượng tử hóa cùng checkpoint CLIP ViT-B/32. Ảnh cắt vuông giữa, resize 224 và chuẩn hóa CLIP. Văn bản dùng tokenizer cùng phiên bản, tối đa 77 token. Vector float32 512 chiều chuẩn hóa L2. Tích vô hướng là cosine. Quét toàn bộ SQLite thuận tiện với bộ sưu tập nhỏ, chi phí tuyến tính. Điểm không phải xác suất.
- fetch.py ghim revision, SHA-256 của ONNX và Git blob ID của tokenizer. Tải vào tệp tạm, xác minh rồi mới thay thế. Tối đa hai URL mỗi tệp. Khi đổi encoder cần dựng lại chỉ mục.

## Lưu trữ
STUDIO_DATA mặc định là runtime. runs chứa kết quả theo lần chạy, collection chứa PNG đã chọn, index.db chứa vector. Đóng máy chủ rồi sao lưu collection trước khi dọn dung lượng. Có thể dọn các thư mục runs không còn cần sau khi đã xuất kết quả. Không có dọn tự động. Dựng lại thay thế dữ liệu chỉ mục trong một giao dịch, giữ nguyên PNG. Khi sao chép ảnh thành công nhưng cập nhật SQLite gặp lỗi, dùng Dựng lại chỉ mục để đồng bộ.

