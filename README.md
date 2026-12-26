# Luma Studio
**Intelligent Media Restoration & Semantic Archiving Studio**  
Nhập môn xử lý ảnh và video • Ứng dụng cục bộ cho một người dùng.

![Giao diện](evidence/home.png)

## Chạy trên Windows x64
Cài Python 3.12 x64 có pip và lệnh python trong PATH. Giải nén ZIP vào thư mục ghi được. Mở PowerShell tại thư mục chứa README.

```powershell
.\setup.cmd
.\start.cmd
```

Mở [127.0.0.1:8765](http://127.0.0.1:8765). Dừng bằng Ctrl+C. Trên máy đã cài đặt chỉ cần chạy start.cmd. Lần đầu cần Internet để cài gói, lấy khoảng 255 MB tệp mô hình và ảnh mẫu. Ứng dụng xử lý offline trên CPU. Nếu nguồn ảnh thử bị chặn, có thể khởi động sau khi fetch.py hoàn tất và dùng ảnh riêng. Ba ví dụ công khai có sẵn trong static.

- setup.cmd tạo .venv, cài requirements.txt, chạy fetch.py và data.py. Chạy lại để khôi phục model bị thiếu rồi khởi động lại máy chủ. Khi tệp ảnh không khớp manifest, kiểm tra nguồn và sao lưu tệp cục bộ trước khi tải lại.
- CLIP hỗ trợ truy vấn **tiếng Anh**. Giao diện bằng tiếng Việt. Độ sâu chỉ có ý nghĩa tương đối trong cùng một ảnh.
- Nhận JPEG, PNG, WebP, tối đa 64 MB mỗi yêu cầu, 24 MP mỗi ảnh, cạnh ngắn từ 48 px và tỉ lệ không quá 8:1. Thu nhỏ cạnh dài về tối đa 1280 px trước khi ghép. Ảnh kết quả là PNG.

## Demo trên trình duyệt
1. Thử từng ảnh mẫu mèo, cà phê và phi hành gia. Với mỗi ảnh, chọn Dùng ảnh đơn, tiếp tục phục hồi, áp dụng hiệu ứng rồi Lưu và tìm ảnh. Bộ sưu tập ban đầu trống.
2. Chọn samples/boat2.jpg và boat1.jpg, kiểm tra thứ tự trong danh sách. Có thể kéo thả. Với ba ảnh hãy dùng boat2 làm mốc giữa, sau đó boat1 và boat3. Bấm Căn chỉnh ảnh. Xem ảnh ghép, bấm từng hình để phóng to và tải xuống. Nếu hệ điều hành sắp xếp lại tên, dùng thao tác kéo thả với ảnh mốc chọn trước.
3. Chọn mức 5, bấm Phục hồi ảnh, so sánh vùng chi tiết. Chỉ cung cấp ảnh sạch khi đã căn cùng khung và kích thước xử lý. Với ảnh nhiễu 0001_18.png thử mức 24.
4. Chọn ngưỡng gần 17%, áp dụng độ mờ 3 rồi 14. Lưu và tìm ảnh sẽ lập chỉ mục bản phục hồi. Tích ô bổ sung để lưu cả bản hiệu ứng vào bộ sưu tập. Có thể tải riêng mỗi phiên bản ở bước tương ứng.
5. Tìm **boats in a harbor by the water**. Thử câu trống rồi nhập lại. Chọn hai ảnh coffee.png và chelsea.png để xem rejected, sau đó chọn Dùng ảnh tham chiếu.
6. Chọn Xuất bộ sưu tập ZIP. Để chuyển máy, giải nén các PNG vào runtime/collection, giữ tên tệp và tránh ghi đè. Mở Bộ sưu tập và bấm Dựng lại chỉ mục. Sau khi khởi động lại bình thường không cần dựng lại.

## Kiểm thử và tài liệu
```powershell
.venv\Scripts\python -X utf8 -m pytest -qs
.venv\Scripts\python -m playwright install chromium --only-shell
.venv\Scripts\python -X utf8 demo.py
.venv\Scripts\python comparison.py
```

demo.py cần cổng 18765 trống, dùng thư mục dữ liệu tạm và ghi lại ảnh cùng video trong evidence. Sao lưu minh chứng nếu muốn giữ lần chạy trước. Xem [kiến trúc](ARCHITECTURE.md), [kết quả và giới hạn](TEST_REPORT.md), [nguồn ảnh](manifest.json), [kế hoạch](IMPLEMENTATION_PLAN.md), [video](evidence/demo.webm), [báo cáo](report.pdf) và [slide](slides.pdf). Tạo lại hai PDF bằng .venv\Scripts\python publish.py sau khi có ảnh minh chứng và Chromium.

## Bảng đóng góp
Chưa nhận ID và xác nhận của nhóm. Điền theo công việc thực tế trước khi nộp, sau đó thay ID trong tên ZIP. Mã và tài liệu ban đầu được phát triển với Codex. Nhóm cần kiểm tra quy định môn học về công cụ AI.

| Thành viên | Họ tên và MSSV | Công việc thực tế | Tỉ lệ |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |

## Nguồn
Xem manifest.json để tra URL, kích thước và SHA-256 từng ảnh. Chelsea của Stefan van der Walt và Coffee của Rachel Michetti (CC0), Astronaut và Hubble của NASA theo [scikit-image](https://scikit-image.org/docs/stable/api/skimage.data.html). Các ảnh gốc còn lại tải từ kho kiểm thử [OpenCV](https://github.com/opencv/opencv_extra/tree/4.x/testdata/stitching), [OpenCV samples](https://github.com/opencv/opencv/tree/4.x/samples/data) và [FFDNet](https://github.com/cszn/FFDNet) phục vụ đánh giá học thuật. Chưa xác nhận quyền phân phối riêng từng ảnh. ZIP không chứa các tệp gốc đó. Kiểm tra quyền trước khi công bố minh chứng có hình trích từ chúng. Không có cặp sạch đã đăng ký trong tập thử.

Model được tải từ [Depth Anything V2 Small ONNX](https://huggingface.co/onnx-community/depth-anything-v2-small) và [CLIP ViT-B/32 ONNX](https://huggingface.co/Xenova/clip-vit-base-patch32). Xem điều khoản của [Depth Anything V2](https://github.com/DepthAnything/Depth-Anything-V2) và [OpenAI CLIP](https://github.com/openai/CLIP). ZIP không đóng gói weights.

