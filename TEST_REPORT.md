# Kết quả kiểm thử
Môi trường Windows x64, Python 3.12, CPU, ONNX Runtime, Chromium Headless Shell. Lệnh tái hiện trong README. Bộ ảnh 10 tệp ở manifest.json. Kiểm tra kích thước, giải mã và SHA-256. Dữ liệu mẫu độc lập với thư viện người dùng.

| Kiểm tra | Kết quả quan sát |
|---|---|
| Cài đặt | setup.cmd chạy thành công. pip check không phát hiện phụ thuộc lỗi. Đã mở cả 3 phiên ONNX và chạy tokenizer thật. |
| Pytest | 11 passed trong 41,05 giây. Xem evidence/tests.txt. |
| SIFT và RANSAC | Ảnh mốc boat2. boat1 có 2783 cặp ban đầu, 836 sau lọc, 764 inlier. boat3 có 1946, 655 và 520 tương ứng. Ghép 2 và 3 ảnh đều accepted. Kiểm tra vùng cắt nằm trong hợp mặt nạ. |
| Phục hồi | Chạy trên Darmstadt 0001_18, leuvenB tối, text_motion nhòe, Hubble nền tối. Kiểm tra kích thước và hai đầu ra khác nhau. Xem evidence/detail.png theo thứ tự gốc, Gaussian, NLM h=24. |
| Độ sâu | Kiểm tra kích thước, vùng chuyển mềm, biên, mức 0 giữ nguyên. Bến thuyền dùng ngưỡng 17%, mức mờ 3 và 14. |
| Truy vấn API | Trong ba ảnh mẫu, cà phê 0,2923, phi hành gia 0,2884 và mèo 0,3034 đều đứng đầu với câu tương ứng. Đã lưu thêm ảnh hiệu ứng, kiểm tra ZIP, xóa riêng DB thử và dựng lại từ 4 PNG. |
| Playwright | Tải ảnh thật và chạy 4 bước. Trong bốn cảnh, câu “boats in a harbor by the water” xếp bến thuyền 0,2431 trước cà phê 0,1875, mèo 0,1826 và phi hành gia 0,1729. Tải PNG, kiểm tra CRC ZIP 4 ảnh. Sau khi xác nhận máy chủ đã tắt, chạy tiến trình khác trên cùng thư mục và thử lại ở 390 px. Thứ hạng đầu giữ nguyên trước và sau rebuild. |
| Bộ nhớ và log | Máy chủ đạt đỉnh working set 544 MiB ở lần đầu và 271 MiB sau restart. Không cộng tiến trình trình duyệt. Waitress từng báo hàng đợi 1–2 yêu cầu khi tải nhiều ảnh, đã tăng số luồng phục vụ tệp. Không có exception máy chủ trong log demo. Không có lỗi trình duyệt ngoài lỗi 400 dự kiến. Trình kiểm thử bỏ qua tải bị hủy do điều hướng. |

## Tình huống lỗi
- Cà phê và mèo trả rejected. Chọn Dùng ảnh tham chiếu đã phục hồi được ảnh đầu. Truy vấn trắng trả 400 với thông báo “Nhập mô tả bằng tiếng Anh.” Ảnh chụp rejected.png và empty.png trong evidence.
- API từ chối thiếu ảnh, bốn ảnh, tệp hỏng, ID sai, loại ảnh sai, thông số vượt ngưỡng và ảnh sạch sai kích thước. Thiếu weights báo chạy setup.cmd. Bộ thử dùng thư mục rỗng để kiểm tra, không thay đổi model đã tải.
- Trong quá trình phát triển đã ghim tokenizer có encode, sửa so sánh digest, dùng UTF-8 cho log, chờ giải mã riêng ảnh có src, đo tiến trình con và cắt viền panorama trước khi tính độ sâu. Mã thử nằm trong test_api.py, test_studio.py và demo.py.

## Giới hạn
Không có ảnh sạch đồng đăng ký nên chưa xác minh nhánh sai khác với cặp sạch thật. Không báo PSNR, SSIM hay độ chính xác tổng quát. Trên mẫu Darmstadt, phương sai Laplacian vùng toàn ảnh lần lượt là 5111,758, 44,720 và 400,045. Đại lượng này phản ánh cả nhiễu lẫn biên. NLM còn hạt ở vùng tối. Gaussian làm mềm cạnh. Ảnh nhòe và thiếu sáng chỉ kiểm tra độ ổn định, không đánh giá khử nhòe hoặc tăng sáng.

Các ảnh phải chồng lên ảnh đầu. Thị sai, vật chuyển động và thay đổi phơi sáng có thể gây bóng đôi. Độ sâu có thể chọn nhầm nước phản chiếu và bỏ sót dây buồm. CLIP cắt giữa ảnh, dễ mất vật ở rìa. Chỉ kiểm thử tìm kiếm tiếng Anh trên tập nhỏ. Chưa kiểm thử tải nhiều người, GPU, Safari hay hosting công khai. Video và bản chạy local là phương án demo. Không có nhà cung cấp hosting hoặc tài khoản triển khai được chỉ định.

