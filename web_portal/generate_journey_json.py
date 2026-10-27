import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

# Dữ liệu các Đại Trọng Đoạn từ Chương 649 đến Đại Kết Cục (Chương 3093)
journey_data = [
    {
        "arc_id": "arc_con_lon",
        "title": "ĐẠI QUYỂN V: BÍ MẬT CÔN LÔN & TIÊN LỘ THƯỢNG CỔ (Chương 649 - 950)",
        "summary": "Hứa Ứng cùng Ngoan Thất, Chuông Vỡ Cổ bước vào Côn Lôn Thần Sơn - khởi nguyên của Luyện Khí Sĩ và Bất Tử Dân. Tại đây, chân tướng của 24 viên Hạo Nguyệt Châu, thượng thần Khai Minh, Lục Ngô chín đuôi, và đặc biệt là 8 tầng tiên đạo phong ấn giam cầm ký ức kiếp trước của Hứa Ứng bắt đầu rạn nứt.",
        "chapters": [
            {
                "range": "Chương 649 - 658",
                "title": "Hải Vực Thần Bí, 24 Viên Hạo Nguyệt Châu & Thức Tỉnh Khai Minh",
                "content": """- Hải Vực Thần Bí & Đệ Cửu Tiên Vương: Hứa Ứng né tránh sự săn lùng gắt gao của Luyện Khí Sĩ Thiên Đạo do Cửu Thiên Tiên Giới phái xuống.
- Trộm Mộ Kiều Tử Trọng: Hứa Ứng lấy được 24 viên Hạo Nguyệt Sơn Hà Châu (vốn là bảo vật bồi táng trong lăng mộ Kiều Tử Trọng phái Nga Mi), đem phù văn Thiên Đạo khắc sâu vào từng viên minh châu, tế luyện thành một 'Đạo Tràng Thiên Đạo' di động độc lập.
- Thần Thú Lục Ngô 'Ba Xạo': Lục Ngô - chúa tể chín đuôi của Côn Lôn tuy ngạo mạn nhưng thực chất rất sợ phiền phức, chỉ hứa ra tay cứu Hứa Ứng đúng một lần rồi lủi vào miếu đồng. Ngoan Thất cất giấu cả đống pháp bảo trong bụng khiến Lục Ngô chê là 'đồ đào mộ âm khí nặng nề'.
- Cuộc Hội Ngộ Hài Hước Với Nga Mi: Kiều Tử Trọng và Nhạn Không Thành lần theo hơi thở 24 viên minh châu lên Côn Lôn tìm kẻ trộm mộ. Gặp lại Hứa Ứng, Nhạn Không Thành hào sảng nhận huynh đệ. Khi cùng Hứa Ứng giải mã 8 phù văn phong ấn trên Chuông Vỡ Cổ, Kiều Tử Trọng sợ toát mồ hôi hột vì nhận ra đây chính là đại phong ấn Tiên Giới dùng để giam cầm một cự đầu kinh thiên động địa thời cổ đại!
- Thức Tỉnh Thượng Thần Khai Minh: Trước ngôi miếu đá hoang tàn, Hứa Ứng vận dụng ba tiếng gầm lay động đại dương thần lực, đánh thức ý thức ngủ say muôn năm của Khai Minh Thần Quân chín đầu người thân hổ."""
            },
            {
                "range": "Chương 659 - 730",
                "title": "Nữ Tiên Thủy Tinh, Ngọc Hư Phong & Đâu Suất Cung Thượng Cổ",
                "content": """- Nữ Tiên Trong Băng Tinh: Dòng người từ Thần Châu đổ về Côn Lôn đào bới di tích. Tại một bảo địa có Phượng Hoàng bay lượn, người ta phát hiện một khối thủy tinh phong ấn tuyệt sắc Nữ Tiên. Hứa Ứng cảm nhận được mối liên kết kỳ lạ với ký ức kiếp xưa.
- Trận Chiến Ngọc Hư Cung: Các thế lực cổ xưa, thế gia vọng tộc và truyền nhân Tiên Giới tranh đoạt Bất Tử Dược và Tiên Kiếm. Hứa Ứng vận dụng kiếm ý tàn khuyết kết hợp đạo tràng Thiên Đạo đè bẹp chư địch.
- Khám Phá Đâu Suất Cung: Mở ra phế tích Ly Hận Thiên Đâu Suất Cung, nơi lưu giữ tàn tích lò Bát Quái và các tiên đan thượng cổ chưa từng thoái hóa."""
            },
            {
                "range": "Chương 731 - 850",
                "title": "Cửu Thiên Thập Địa Phá Ma Quyết & Tàn Đao Cố Nhân",
                "content": """- Thân Thế Phụ Thân Hứa Tĩnh: Lần đầu tiên những manh mối về người cha mất tích - Tiên Đế Hứa Tĩnh hé lộ. Hóa ra cha của Hứa Ứng không hề chết mà đang ở một tầng thứ quyền lực tối cao chống lại Thiên Đình giả mạo.
- Cửu Thiên Thập Địa Phá Ma Quyết: Hứa Ứng dung hợp thần thông Khí Thao và Lục Bí Na Pháp, bẻ gãy ranh giới giữa Luyện Khí và Thần Thông, tạo ra lối đi riêng chưa từng có tiền lệ.
- Tàn Kiếm Gặp Minh Đao: Cuộc đối đầu giữa kiếm ý thượng cổ của Hứa Ứng và Minh Đao của Âm Gian sứ giả, ranh giới Âm - Dương bắt đầu bị phá vỡ."""
            },
            {
                "range": "Chương 851 - 950",
                "title": "Trở Lại Côn Lôn & Phá Bỏ Tầng Phong Ấn Đầu Tiên",
                "content": """- Phong Ấn Rạn Nứt: Dưới áp lực của các Tiên Vương hạ giới, tầng phong ấn tiên đạo thứ nhất trên người Hứa Ứng bùng nổ, ký ức của kiếp 'Bất Tử Thiếu Niên' 4 vạn năm trước ùa về một phần, khiến chiến lực Hứa Ứng tăng vọt lên cấp độ Tiên Nhân.
- Tẩy Lễ Côn Lôn: Côn Lôn Thần Sơn hoàn toàn thức tỉnh, vắt ngang trời đất, trở thành thành trì bất khả xâm phạm của phe Luyện Khí Sĩ."""
            }
        ]
    },
    {
        "arc_id": "arc_to_dinh",
        "title": "ĐẠI QUYỂN VI: TỔ ĐÌNH TRANH BÁ & ĐẠI PHÁ TIÊN ĐÌNH (Chương 951 - 1750)",
        "summary": "Rời Côn Lôn, Hứa Ứng bước vào Tổ Đình - chiến trường khốc liệt nhất của chư thiên. Tại đây Hứa Ứng lập uy, lột trần chân tướng bẫy rập 'Đừng Có Phi Thăng', phất cờ khởi nghĩa lật đổ Tiên Đình của Ngụy Đế.",
        "chapters": [
            {
                "range": "Chương 951 - 1150",
                "title": "Kiêu Hùng Hứa Ứng & Trấn Áp Tổ Đình",
                "content": """- 'Không Muốn Chết Cút Ngay!': Hứa Ứng bước vào Tổ Đình với phong thái bá đạo vô song. Trước sự vây hãm của các lão quái vật ngàn năm và sứ giả Tiên Giới, y dùng một kiếm trảm tiên, chém đầu hàng loạt Thần Vương, lập nên uy danh 'Kiêu Hùng Hứa Ứng'.
- Thức Tỉnh Ma Tính: Trong nghịch cảnh, bản tính khát máu và ngông cuồng của các kiếp luân hồi trỗi dậy, Hứa Ứng không còn là thiếu niên bắt rắn nhút nhát mà hóa thân thành hung thần đại náo Tổ Đình."""
            },
            {
                "range": "Chương 1151 - 1350",
                "title": "Ngũ Trang Quan & Vết Nứt Thời Không Cổ Đại",
                "content": """- Thần Bí Ngũ Trang Quan: Tiến vào tàn tích Ngũ Trang Quan thượng cổ, nơi cây Nhân Sâm Quả đã khô héo nhưng gốc rễ vẫn nối liền với đại đạo thời gian.
- Cuộc Đụng Độ Các Đại Nhân Vật: Tiên Đình phái các đại nhân vật Cửu Thiên giáng lâm chiêu an hoặc tiêu diệt. Hứa Ứng tương kế tựu kế, dùng bảo vật thượng cổ 'Tất Trúng Nhất Xích' đánh nát đạo hạnh của tiên nhân phái xuống."""
            },
            {
                "range": "Chương 1351 - 1550",
                "title": "Chân Tướng Rợn Tóc Gáy: 'ĐỪNG CÓ PHI THĂNG!'",
                "content": """- Bẫy Rập Phi Thăng Bị Phơi Bày: Hứa Ứng tìm thấy tấm bia cổ khắc bằng máu của các bậc đại năng đời trước với 4 chữ: 'ĐỪNG CÓ PHI THĂNG!'.
- Bản Chất Của Lục Bí Na Pháp: Tu luyện Na Pháp mở 6 bí tàng thực chất không phải để trường sinh, mà là biến cơ thể người tu thành một mảnh ruộng màu mỡ nuôi dưỡng 'Dược Thảo Tiên Đạo'. Khi phi thăng lên Tiên Giới, các Tiên Vương sẽ mổ bụng moi bí tàng của họ ra nuốt sống để kéo dài mạng sống của chính mình!
- Quyết Định Động Trời: Hứa Ứng thề chặt đứt con đường phi thăng giả tạo này, dẫn dắt chúng sinh tìm lại con đường Khí Thao chân chính."""
            },
            {
                "range": "Chương 1551 - 1750",
                "title": "Rau Hẹ Nổi Dậy & Tạo Phản Ngay Trước Mặt Tiên Đế",
                "content": """- 'Rau Hẹ Lớn Rồi, Chuẩn Bị Thu Hoạch': Tiên Đế hạ lệnh mở tiệc Bàn Đào thu hoạch dược thảo khắp nhân gian.
- Đại Náo Thiên Triều: Hứa Ứng cùng cha là Hứa Tĩnh, hội ngộ các cự đầu cổ đại, công khai làm phản ngay trên điện Kim Loan Tiên Giới. Hứa Tĩnh bộc phát tu vi Tiên Đế thực thụ, đập tan đế vị của ngụy quân tử.
- Kết Thúc Thời Đại Tiên Đế: Tiên Đình sụp đổ tan tành, thời đại Tiên giới thống trị muôn loài chính thức chấm dứt."""
            }
        ]
    },
    {
        "arc_id": "arc_tam_gioi_bi_ngan",
        "title": "ĐẠI QUYỂN VII: TAM GIỚI HỢP NHẤT & CUỘC CHIẾN BỈ NGẠN (Chương 1751 - 2550)",
        "summary": "Tiên Đình tan vỡ, Tam Giới (Dương Gian, Âm Gian, Tiên Giới) dung hợp thành Tam Giới Hồng Nguyên. Tuy nhiên, sự xuất hiện của Tam Giới đã làm kinh động một thế lực khổng lồ ngoài vũ trụ: BỈ NGẠN.",
        "chapters": [
            {
                "range": "Chương 1751 - 2000",
                "title": "Tam Giới Hồng Nguyên & Mở Đường Tu Luyện Mới",
                "content": """- Tam Giới Nhất Thể: Địa Tiên Giới, U Minh Âm Gian và Nhân Gian hợp nhất thành một đại thế giới hoàn chỉnh. Linh khí đất trời hồi sinh cuồn cuộn.
- Hứa Ứng Sáng Tạo Pháp Môn Mới: Loại bỏ hoàn toàn sự lệ thuộc vào Bí Tàng ký sinh, sáng lập con đường 'Đạo Cảnh Cửu Trọng Thiên' thuần khiết kết hợp Đạo Khuy, Đạo Luân và Đạo Vực."""
            },
            {
                "range": "Chương 2001 - 2250",
                "title": "Săn Giết Thái Nhất & Bước Chân Vào Vô Cực Cảnh",
                "content": """- Săn Giết Thái Nhất: Phát hiện các gián điệp của thế lực ngoài vũ trụ đang âm thầm gieo rắc kiếp nạn vào Tam Giới. Hứa Ứng truy sát các phân thân Thái Nhất Đạo Chủ.
- Ngộ Đạo Vô Cực: Hứa Ứng chủ động nhập kiếp luân hồi, lĩnh ngộ Vô Cực Đại Đạo - trạng thái 'Trước khi trời đất sinh ra, không hình không tướng'."""
            },
            {
                "range": "Chương 2251 - 2550",
                "title": "Tam Giới Bại Lộ, Bỉ Ngạn Xâm Lược & La Đạo Chủ",
                "content": """- Kẻ Ăn Thịt Vũ Trụ: Chân tướng khủng khiếp về BỈ NGẠN lộ diện. Bỉ Ngạn không phải cõi tiên thanh tịnh mà là một siêu thực thể ký sinh trong Hỗn Độn Hải. Để bản thân không bị tịch diệt, các Đạo Chủ Bỉ Ngạn liên tục gieo rắc 'Hạt Giống Tu Luyện' xuống các vũ trụ non trẻ rồi định kỳ quay lại 'tắm máu' nuốt chửng toàn bộ đại đạo của vũ trụ đó!
- Đại Chiến La Thế Tông: Hạm đội Bỉ Ngạn áp sát Tam Giới. La Đạo Chủ thân chinh dẫn quân nghiền nát tinh cầu. Hứa Ứng một mình một kiếm đứng chặn tại biên giới Hỗn Độn Hải, chém rách tinh hà, huyết chiến cùng các Đạo Chủ Bỉ Ngạn."""
            }
        ]
    },
    {
        "arc_id": "arc_hon_don_ket_cuc",
        "title": "ĐẠI QUYỂN VIII: ĐẠO LẬP HƯ KHÔNG & HỖN ĐỘN ĐẠO CHỦ - ĐẠI KẾT CỤC (Chương 2551 - 3093)",
        "summary": "Trận chiến tối thượng diễn ra trong lòng Hỗn Độn Hải. Hứa Ứng đi ngược dòng lịch sử, tìm ra nguồn gốc của mọi kiếp nạn, sáng tạo Cửu Đạo Luân Hồi và Hư Không Đại Đạo, chứng đạo Hỗn Độn Đạo Chủ vĩnh hằng, giải phóng muôn đời chúng sinh.",
        "chapters": [
            {
                "range": "Chương 2551 - 2800",
                "title": "Trở Lại 600 Năm Trước & Khởi Nguồn Vết Nứt Hỗn Độn Hải",
                "content": """- Xuyên Không Ngược Dòng: Hứa Ứng bước vào vết nứt Hỗn Độn Hải, quay trở lại quá khứ để tìm hiểu tại sao các Đạo Chủ Bỉ Ngạn lại sợ hãi cái chết đến mức phải biến thành quái vật ăn thịt đồng loại.
- Đạo Lập Hư Không: Hứa Ứng trở thành người đầu tiên trong lịch sử đắc đạo 'Hư Không' ngay trong lòng Hỗn Độn Hải, vượt ra ngoài mọi quy luật trói buộc của vật chất và thời gian."""
            },
            {
                "range": "Chương 2801 - 3000",
                "title": "Cửu Đạo Luân Hồi, Khai Thiên Nhất Kích & Diệt Bỉ Ngạn",
                "content": """- Cửu Đạo Luân Hồi Nhất Trảm Kinh Thiên: Hứa Ứng dung hợp toàn bộ 9 đại đạo tối cao: Thái Dịch, Thái Sơ, Thái Tố, Thái Cực, Vô Cực, Luân Hồi, Không Gian, Thời Gian và Hỗn Độn.
- Khai Thiên Nhất Kích: Một đòn chém tan sào huyệt Bỉ Ngạn, xóa sổ hoàn toàn hệ thống thu hoạch ký sinh của chư vị Đạo Chủ tàn bạo, giải thoát cho hàng vạn vũ trụ đang bị hút máu."""
            },
            {
                "range": "Chương 3001 - 3093",
                "title": "Chứng Đạo Nguyên Thủy & Tựa Như Cố Nhân Trở Về (ĐẠI KẾT CỤC)",
                "content": """- Chứng Đạo Hỗn Độn / Nguyên Thủy: Hứa Ứng hoàn tất công đức tối thượng, không nhận thần vị, không xưng bá, hòa mình vào dòng chảy của Hỗn Độn Hải để bảo hộ sự cân bằng cho muôn đời vạn kiếp.
- Tựa Như Cố Nhân Trở Về: Hàng vạn năm sau, giữa thế gian thanh bình không còn kiếp nạn gặt hái, trên một con đò nhỏ giữa dòng sông thôn quê, chàng thiếu niên bắt rắn năm xưa bên bờ Linh Lăng lại chèo thuyền lướt qua dưới ánh hoàng hôn, bên cạnh là quả chuông đồng cũ kỹ khẽ ngân vang và con rắn lớn Ngoan Thất thò đầu sưởi nắng...
- Mọi ân oán tiêu tan, đại đạo quay về với bình dị mộc mạc nhất. Một cái kết trọn vẹn, bi tráng mà nhân văn sâu sắc!"""
            }
        ]
    }
]

with open(r"C:\Users\admin\Documents\novel_media_production_engine\trach_nhat_web_portal\journey_649_end.json", "w", encoding="utf-8") as f:
    json.dump(journey_data, f, ensure_ascii=False, indent=2)

print("Đã tạo thành công journey_649_end.json!")
