"""Build the local print editions from the measured demonstration."""
from pathlib import Path
from playwright.sync_api import sync_playwright

pages=[
('Ghép hai góc chụp bến thuyền','alignment',
'SIFT tìm 2.783 cặp điểm. Sau khi lọc theo tỉ lệ khoảng cách, RANSAC giữ 764 trong 836 cặp để căn ảnh thứ hai.',
'Chọn boat2 làm ảnh mốc và tải thêm boat1. Ứng dụng nhận tối đa ba ảnh có vùng chồng lấp với ảnh đầu. Mỗi ảnh được thu nhỏ về cạnh dài tối đa 1.280 px. Với bộ ba, RANSAC giữ thêm 520 trong 655 cặp của boat3.',
'Phép chiếu và vùng hợp lệ',
'Ngưỡng sai số chiếu lại là 3 px. Ứng dụng loại phép chiếu có ít hơn 12 điểm khớp tin cậy hoặc tỉ lệ điểm giữ lại dưới 32%. Mặt nạ đi cùng phép biến đổi giúp phân biệt pixel đen thật với vùng trống. Trọng số tăng theo khoảng cách đến biên ảnh. Sau khi cắt viền trống, ảnh ghép hai góc còn 1.778 × 853 px.'),
('So sánh hai cách giảm nhiễu','detail',
'Từ trái sang phải là ảnh nhiễu thực, lọc Gaussian và Non-local Means ở mức 24. Gaussian làm mềm biên, còn Non-local Means vẫn để lại một số hạt màu ở vùng tối.',
'Ở bước Phục hồi, điều chỉnh mức khử nhiễu và tọa độ vùng chi tiết. Gaussian dùng nhân 5 × 5 với sigma 1,2. Non-local Means so sánh các mảng 7 × 7 trong cửa sổ 15 × 15. Các mảng giống nhau đóng góp nhiều hơn vào giá trị mới. Mức quá cao có thể xóa kết cấu thật.',
'Đọc kết quả khi thiếu ảnh sạch',
'Với mẫu 0001_18 của Darmstadt, phương sai Laplacian toàn ảnh giảm từ 5.111,758 xuống 44,720 với Gaussian và 400,045 với Non-local Means. Cả biên và nhiễu đều ảnh hưởng đến số đo. Không thể suy ra phương pháp nào gần ảnh sạch hơn. Khi có ảnh sạch đã căn chỉnh, giao diện hiển thị sai khác tuyệt đối từng kênh cho cả ba ảnh.'),
('Giữ nét con thuyền ở tiền cảnh','focus',
'Ở ngưỡng gần 17%, mô hình chọn con thuyền bên trái và một phần mặt nước. Tăng độ mờ từ 3 lên 14 làm các tòa nhà phía xa mờ rõ hơn.',
'Depth Anything V2 Small ước lượng độ sâu tương đối từ một ảnh phục hồi. ONNX Runtime chạy trên CPU. Mô hình nhận ảnh RGB có chiều dài và rộng là bội số của 14. Ứng dụng chuẩn hóa đầu ra theo phân vị 2 và 98 để hạn chế giá trị cực đoan.',
'Chuyển tiếp quanh chủ thể',
'Hàm smoothstep tạo vùng chuyển quanh ngưỡng, sau đó bộ lọc Gaussian làm mềm mặt nạ. Ứng dụng chia ảnh nền làm mờ cho tổng trọng số nền để giảm lẫn màu tiền cảnh. Viền đen của ảnh ghép từng làm sai bản đồ gần xa. Cắt vùng trống đã cải thiện kết quả, nhưng phản chiếu và dây buồm mảnh vẫn khó phân tách.'),
('Bến thuyền đứng đầu trong bốn cảnh','search',
'Với câu “boats in a harbor by the water”, CLIP xếp bến thuyền đầu tiên với điểm cosine 0,2431. Cảnh tiếp theo là tách cà phê với 0,1875.',
'Chọn Lưu và tìm ảnh để thêm bản phục hồi. Có thể chọn thêm bản hiệu ứng. CLIP ViT-B/32 mã hóa ảnh và câu tiếng Anh vào cùng không gian 512 chiều. Ảnh đầu vào lấy vùng vuông trung tâm, thu về 224 × 224 px. Hệ thống chuẩn hóa độ dài vector rồi sắp xếp tích vô hướng giảm dần.',
'Kiểm tra sau khi khởi động lại',
'SQLite lưu vector cùng tên PNG. Playwright đã tải ZIP có bốn ảnh và kiểm tra tính toàn vẹn. Sau khi máy chủ cũ ngừng trả lời, một tiến trình mới đọc lại cùng thư mục. Truy vấn vẫn xếp đúng ảnh đầu tiên, kể cả sau khi tính lại các vector. Điểm cosine không phải xác suất. Tập nhỏ chưa đủ đánh giá khả năng tìm kiếm trên diện rộng.'),
('Khi hai ảnh không cùng cảnh','rejected',
'Ứng dụng từ chối ghép ảnh mèo với tách cà phê. Chọn “Dùng ảnh tham chiếu” để tiếp tục phục hồi ảnh đầu tiên.',
'Kiểm thử trên Windows với Python 3.12 và Chromium đã chạy trọn bốn bước và kiểm tra giao diện ở chiều rộng 390 px. Cả 11 ca Pytest đều đạt. Truy vấn trống trả về yêu cầu nhập mô tả bằng tiếng Anh. Máy chủ đạt đỉnh 544 MiB trong lượt chạy đầu.',
'Phạm vi sử dụng',
'Ứng dụng dành cho một người dùng cục bộ. Ảnh có thị sai lớn hoặc chuyển động dễ tạo bóng đôi. Phần phục hồi tập trung vào nhiễu, không xử lý riêng nhòe chuyển động hay thiếu sáng. Chỉ mục quét toàn bộ bộ sưu tập. Cần kiểm tra lại trên dữ liệu lớn hơn và ảnh có đối chứng trước khi kết luận về chất lượng.')]
credits=['OpenCV, bộ ảnh kiểm thử ghép cảnh','Darmstadt Noise Dataset, ảnh nhiễu qua FFDNet','OpenCV và kết quả Depth Anything V2 Small','OpenCV, scikit-image và kết quả CLIP','scikit-image, ảnh của Rachel Michetti và Stefan van der Walt']
def img(n):
    return '<img src="'+(Path('evidence')/(n+'.png')).resolve().as_uri()+'">'
def render(page,slides):
    size='1280px 720px' if slides else '794px 1123px'
    css='''*{box-sizing:border-box}body{margin:0;color:#172748;font:18px/1.5 Arial}section{position:relative;padding:56px;break-after:page;height:1122px}section:last-child{break-after:auto}h1{font-size:36px;line-height:1.1;margin:18px 0}h2{font-size:23px;margin:16px 0 6px}p{margin:10px 0}b{font-size:15px;color:#214bee}img{display:block;width:100%;height:415px;object-fit:contain;margin:15px auto}footer{position:absolute;left:56px;bottom:30px;font-size:14px;color:#465974}.cover{display:flex;flex-direction:column;justify-content:center;background:#102249;color:white}.cover h1{font-size:64px}.cover b{color:#8dcaff}.cover img{height:425px}.cover p{font-size:23px}'''
    if slides: css+='''section{height:719px}h1{font-size:44px;margin:0 0 25px}div{display:flex;align-items:center;gap:36px}img{width:760px;height:486px;margin:0}p{font-size:26px}.cover{padding-right:700px}.cover img{position:absolute;right:0;top:0;width:640px;height:720px;object-fit:cover;object-position:20%}.cover p{font-size:29px}'''
    else: css+='.detail img{height:243px}'
    body='<section class="cover"><b>NHẬP MÔN XỬ LÝ ẢNH VÀ VIDEO</b><h1>Luma Studio</h1><p>Intelligent Media Restoration &amp; Semantic Archiving Studio</p>'+img('effect')+'<p>Ghép và phục hồi ảnh, làm mờ hậu cảnh và tìm lại cảnh bằng mô tả tiếng Anh</p></section>'
    for i,(title,pic,lead,desc,heading,more) in enumerate(pages):
        body+='<section class="'+pic+'"><h1>'+title+'</h1><div>'+img(pic)+'<p>'+lead+'</p></div>'
        if not slides: body+='<p>'+desc+'</p><h2>'+heading+'</h2><p>'+more+'</p>'
        body+='<footer>Nguồn hình ảnh từ '+credits[i]+'</footer></section>'
    if not slides:
        body+='''<section><h1>Hướng dẫn chạy và nguồn dữ liệu</h1>
        <h2>Chạy tại máy</h2><p>Giải nén gói nộp. Trên Windows x64 có Python 3.12, chạy setup.cmd để cài thư viện và tải trọng số. Chạy start.cmd rồi mở http://127.0.0.1:8765. Những lần sau chỉ cần start.cmd. Video minh họa nằm trong evidence/demo.webm.</p>
        <p>Thêm ba ảnh mẫu qua từng lượt xử lý trước khi ghép hai ảnh bến thuyền. Chọn mức giảm nhiễu 5 cho ảnh ghép. Muốn chuyển sang máy khác, xuất ZIP từ bộ sưu tập, giải nén PNG vào runtime/collection rồi bấm Dựng lại chỉ mục.</p>
        <h2>Dữ liệu và phương pháp</h2><p>Ảnh bìa là kết quả xử lý cảnh bến thuyền của OpenCV. Ba ảnh mẫu gồm mèo, cà phê và phi hành gia do scikit-image cung cấp. Tệp manifest.json ghi URL, kích thước, quyền sử dụng đã xác định và mã kiểm tra. Xem TEST_REPORT.md để đối chiếu kết quả thử nghiệm.</p>
        <p>OpenCV. Image stitching test data.<br>github.com/opencv/opencv_extra/tree/4.x/testdata/stitching</p>
        <p>scikit-image. Example data.<br>scikit-image.org/docs/stable/api/skimage.data.html</p>
        <p>Zhang và cộng sự. FFDNet, 2018. Mẫu nhiễu Darmstadt.<br>github.com/cszn/FFDNet</p>
        <p>Yang và cộng sự. Depth Anything V2, 2024.<br>github.com/DepthAnything/Depth-Anything-V2</p>
        <p>Radford và cộng sự. Learning Transferable Visual Models From Natural Language Supervision, 2021.<br>github.com/openai/CLIP</p></section>'''
    page.goto(Path('README.md').resolve().as_uri())
    page.set_content('<!doctype html><meta charset=utf-8><style>@page{size:'+size+';margin:0}'+css+'</style>'+body)
    page.evaluate('Promise.all([...document.images].map(i=>i.decode()))')
    assert page.evaluate('[...document.querySelectorAll("section")].every(s=>s.scrollHeight<=s.clientHeight+1 && s.scrollWidth<=s.clientWidth+1)')
    page.pdf(path='slides.pdf' if slides else 'report.pdf',prefer_css_page_size=True,print_background=True)
if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for slides in (False,True):
            page=browser.new_page(viewport={'width':1280 if slides else 794,'height':1123})
            render(page,slides)
        browser.close()

