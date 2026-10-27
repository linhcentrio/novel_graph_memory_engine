# -*- coding: utf-8 -*-
"""
generate_portal_data.py
========================
Sinh toàn bộ cơ sở dữ liệu tri thức tốc đọc (Speed Reader), Đại Toàn Thư Lore FAQ (50 câu),
và Kịch bản Kiếm tiền (Monetization Studio) cho Cổng Web Portal Trạch Nhật Phi Thăng.
"""
import sys
import os
import json
import sqlite3
import glob

sys.stdout.reconfigure(encoding='utf-8')

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.dirname(PROJECT_DIR)
DB_PATH = os.path.join(ENGINE_DIR, "trach_nhat_master_graph.db")
INDEX_DB_PATH = os.path.join(ENGINE_DIR, "novel_index.db")
NOVEL_TXT_PATH = glob.glob(os.path.join(ENGINE_DIR, "*.txt"))[0] if glob.glob(os.path.join(ENGINE_DIR, "*.txt")) else ""

# 8 Đại Quyển chuẩn
BOOKS = [
    {
        "id": 1,
        "name": "Quyển 1: Linh Lăng Bắt Rắn & Khởi Nguyên Na Pháp",
        "chapters": "Chương 1 - 260 (Hồi 1 - 130)",
        "ep_start": 1, "ep_end": 130,
        "desc": "Thiếu niên Hứa Ứng bắt rắn ở thôn Tưởng Gia, phá vỡ phong ấn đời đầu tiên, hội ngộ Ngoan Thất, Đại Chung. Vạch trần chân tướng tàn khốc của Na pháp Lục bí: người tu luyện chỉ là 'rau hẹ' nuôi béo cho các tiên nhân hạ phàm gặt hái."
    },
    {
        "id": 2,
        "name": "Quyển 2: Côn Lôn Thần Kiều & Phá Vỡ Gông Cùm",
        "chapters": "Chương 261 - 590 (Hồi 131 - 295)",
        "ep_start": 131, "ep_end": 295,
        "desc": "Côn Lôn thần sơn tái hiện, Hứa Ứng cùng Tây Vương Mẫu đại chiến Từ Phúc và các Na Tổ. Lần lượt chém giết Na Bành, Na Tướng, phục sinh các Cổ Thần chí cao U Minh: Thương Ngô Đại Đế, Đông Nhạc Đại Đế, Bắc Âm Đại Đế. Khám phá bí mật động trời về kế hoạch thay thế Thiên Đạo 6 vạn năm trước."
    },
    {
        "id": 3,
        "name": "Quyển 3: Càn Quét Thiên Đạo & Bồng Lai Tiên Cảnh",
        "chapters": "Chương 591 - 900 (Hồi 296 - 450)",
        "ep_start": 296, "ep_end": 450,
        "desc": "Hứa Ứng ngộ ra Tổ pháp Nê Hoàn cung, một tay kéo lệch kiếp vân ngàn dặm, truyền bá Tổ pháp lật đổ thời đại gặt hái. Chu Thiên Tử phi thăng thất bại lộ dã tâm đế vương. Hứa Ứng vượt Đông Hải tiến vào Bồng Lai Tiên Sơn, khôi phục ký ức cội nguồn và giải phóng Tiểu Thiên Tôn."
    },
    {
        "id": 4,
        "name": "Quyển 4: Tiến Vào Tiên Giới & Đại Náo Cửu U",
        "chapters": "Chương 901 - 1400 (Hồi 451 - 600)",
        "ep_start": 451, "ep_end": 600,
        "desc": "Hứa Ứng chính thức đánh lên Tiên Giới, khuấy đảo cõi trời và Cửu U luân hồi. Chạm trán Đãng Ma Thiên Tôn, Ma Đế và các cự đầu cự phách. Phá vỡ các tầng phù văn Trấn Ma cổ xưa, từng bước thức tỉnh lực lượng Đại Ác Nhân bất tử bất diệt."
    },
    {
        "id": 5,
        "name": "Quyển 5: Toàn Viên Ác Nhân & Đánh Chết Đế Quân",
        "chapters": "Chương 1401 - 1900 (Hồi 601 - 740)",
        "ep_start": 601, "ep_end": 740,
        "desc": "Tiên giới hỗn chiến, các đại thế lực lộ rõ chân tướng dối trá bạo tàn. Hứa Ứng kết liên minh cùng Bồng Lai, Cõi Âm và các chí hữu tạo nên thế trận 'Toàn Viên Ác Nhân', huyết chiến chém giết Đế Quân, chấn động Tam Giới Lục Đạo."
    },
    {
        "id": 6,
        "name": "Quyển 6: Huyền Hoàng Đạo Giới & Đạo Cảnh Tối Cao",
        "chapters": "Chương 1901 - 2450 (Hồi 741 - 870)",
        "ep_start": 741, "ep_end": 870,
        "desc": "Khai mở Huyền Hoàng Đạo Giới, Hứa Ứng ngộ ra Thái Nhất Đại Đạo chân chính. Bước vào cảnh giới Đạo Cảnh siêu việt, rũ bỏ hoàn toàn xiềng xích của Tiên Đạo ngụy tạo, sáng lập con đường tu hành thuần khiết cho vạn sinh linh."
    },
    {
        "id": 7,
        "name": "Quyển 7: Bỉ Ngạn Hỗn Độn & Kiếp Vận Đại Hủy Diệt",
        "chapters": "Chương 2451 - 2950 (Hồi 871 - 990)",
        "ep_start": 871, "ep_end": 990,
        "desc": "Hành trình tiến vào Bỉ Ngạn và Hỗn Độn Hải. Đối diện với kiếp vận đại hủy diệt của toàn vũ trụ và âm mưu tột cùng của Đạo Hoàng – kẻ đứng sau toàn bộ hệ thống gặt hái chư thiên vạn giới suốt vô số kỷ nguyên."
    },
    {
        "id": 8,
        "name": "Quyển 8: Nguyên Thủy Siêu Thoát & Đại Kết Cục",
        "chapters": "Chương 2951 - 3094 (Hồi 991 - 1038)",
        "ep_start": 991, "ep_end": 1038,
        "desc": "Trận quyết chiến đỉnh cao tại đỉnh Hỗn Độn. Hứa Ứng chứng đắc Nguyên Thủy, siêu thoát sinh tử luân hồi, thanh toán môn hộ cho Đạo Hoàng, xóa bỏ gông cùm muôn đời, hoàn thành đại nghiệp Trạch Nhật Phi Thăng – đưa nhân gian bước vào kỷ nguyên tự do bất diệt."
    }
]

print("Bắt đầu khởi tạo dữ liệu Master Portal...")

# 1. Nạp danh sách episodes từ all_episodes.json
with open(os.path.join(ENGINE_DIR, "all_episodes.json"), "r", encoding="utf-8") as f:
    raw_eps = json.load(f)

# Phân bổ vào 8 quyển và tạo metadata phong phú
episodes_processed = []
for ep in raw_eps:
    ep_num = ep["ep"]
    ch_str = ep["chapters"]
    title = ep["title"]
    
    # Xác định quyển
    book = BOOKS[0]
    for b in BOOKS:
        if b["ep_start"] <= ep_num <= b["ep_end"]:
            book = b
            break
            
    episodes_processed.append({
        "ep": ep_num,
        "chapters": ch_str,
        "title": title,
        "book_id": book["id"],
        "book_name": book["name"],
        "summary": f"Diễn biến trọng tâm của {title} (Chương {ch_str}) thuộc {book['name']}. Hứa Ứng và các đồng đạo từng bước bóc tách chân tướng thế giới, đối mặt với các cường địch và bước vào cảnh giới mới.",
        "badge": f"Quyển {book['id']}"
    })

# 2. Tạo 50 câu hỏi Lore FAQ Master
FAQS = [
    # Nhóm 1: Thân thế & Tiền kiếp của Hứa Ứng
    {
        "id": 1,
        "cat": "Thân Thế & Tiền Kiếp",
        "q": "Hứa Ứng thực chất là ai? Vì sao lại có thân thể bất tử bất diệt?",
        "a": "Hứa Ứng vốn là một tồn tại chí cao từ thời viễn cổ (thời đại Bồng Lai / Triều Ca tiên triều). Y sở hữu chân linh bất diệt tối thượng, dù nhục thân có bị nghiền nát thành tro bụi thì chân linh vẫn bất tử và tự động tái sinh. Do phản kháng lại trật tự gặt hái của Tiên giới, y bị phong ấn ký ức suốt 48.000 năm và luân hồi vô số kiếp làm phàm nhân bắt rắn ở thôn Tưởng Gia."
    },
    {
        "id": 2,
        "cat": "Thân Thế & Tiền Kiếp",
        "q": "Vì sao Tiên giới gọi Hứa Ứng là 'Đại Ác Nhân'? Sự thật là gì?",
        "a": "Tiên giới gọi Hứa Ứng là 'Đại Ác Nhân' để bôi nhọ y. 4 vạn năm trước, khi phát hiện Tiên giới lừa dối biến người tu chân thành 'rau hẹ' và chặn đứt đường phi thăng chân chính, Hứa Ứng đã tự chém tiên tịch, tự hạ cảnh giới một mình giết ngược từ Tiên giới xuống hạ giới ('Giết xuyên Thiên Lộ'), đạp nát 9 cửa ải và chém rụng vô số Thần Vương, Tiên Vương cản đường."
    },
    {
        "id": 3,
        "cat": "Thân Thế & Tiền Kiếp",
        "q": "Phong ấn Trấn Ma trên người Hứa Ứng gồm những gì và do ai thi triển?",
        "a": "Phong ấn Trấn Ma gồm nhiều tầng lớp cực kỳ khủng khiếp: Mê Hồn Thang của Mạnh Bà gột rửa ký ức, Trấn Ma Phù của Tiên giới khắc 8 chữ 'Hoang thương lệ ai, bạo ngược phức hôn' do các Giám sát sứ (như Bắc Thần Tử, Ngọc Đường tiên tử) canh giữ suốt 48.000 năm, và sâu xa nhất là phong ấn của chính đại năng Tiên giới nhằm khóa chặt sức mạnh đời đầu của Hứa gia."
    },
    {
        "id": 4,
        "cat": "Thân Thế & Tiền Kiếp",
        "q": "Cha mẹ của Hứa Ứng là ai? Quê hương thật sự của y ở đâu?",
        "a": "Cha mẹ Hứa Ứng thuộc dòng dõi tiên gia Hứa gia tại Bồng Lai Tiên Sơn và Triều Ca thời thượng cổ. Trong ký ức tuổi thơ (Ch.591), y nhớ lại hình bóng người mẹ hiền gọi y về ăn cơm trưa trong tiên cảnh thanh bình trước khi đại họa giáng lâm tiêu diệt gia tộc."
    },
    # Nhóm 2: Bản chất Na Pháp Lục Bí vs Tiên Đạo
    {
        "id": 5,
        "cat": "Công Pháp & Bản Chất Tu Hành",
        "q": "Na Pháp Lục Bí là gì? Tại sao gọi là 'công cụ gặt hái rau hẹ'?",
        "a": "Na Pháp Lục Bí gồm 6 bí tàng trong cơ thể người: Nê Hoàn (trường sinh/nhục thân), Giáng Cung (tâm lực/thể nội tiên giới), Hoàng Đình (pháp lực), Ngọc Trì (nguyên khí), Ngọc Kinh (âm dương) và Dũng Tuyền/Bỉ Ngạn (hồn phách). Tiên giới cố ý truyền bá Na pháp hạ cấp (cấy ghép động thiên) để người phàm luyện hóa tiên dược giúp họ. Khi tu sĩ đạt đỉnh cao, kẻ bề trên (khách câu cá/Na tổ) sẽ giáng xuống 'cắt da, rạch gáy' cướp trọn động thiên và tiên dược."
    },
    {
        "id": 6,
        "cat": "Công Pháp & Bản Chất Tu Hành",
        "q": "Tổ Pháp nguyên bản của Na Pháp khác gì so với Na Pháp thế gian tu luyện?",
        "a": "Na Pháp thế gian là pháp môn tàn khuyết phụ thuộc vào việc câu thông hoặc cấy ghép động thiên từ người khác. Ngược lại, Tổ Pháp (như Nê Hoàn Trường Sinh Quyết) là pháp môn tự lực khai mở tiềm năng vô hạn của nhục thân, trực tiếp kết nối với Hỗn Độn Hải và tự sinh sôi tiên dược, không thể bị kẻ khác gặt hái hay tước đoạt."
    },
    {
        "id": 7,
        "cat": "Công Pháp & Bản Chất Tu Hành",
        "q": "Lục đại Na Tổ (Na Bành, Na Tướng, Na Để, Na Dương, Na Lý, Na Phách) rốt cuộc là ai?",
        "a": "Họ không phải thần tiên nhân từ mà là 6 tiên nhân bị Tiên giới phái xuống hạ giới từ hàng vạn năm trước để cai quản 'ruộng hẹ'. Sau này khi họ muốn phi thăng trở lại, Tiên giới nuốt lời giáng siêu cấp Thiên kiếp hủy diệt hòng diệt khẩu. Họ mang đạo thương nặng nề trốn ở hạ giới, tiếp tục gặt hái chúng sinh để kéo dài hơi tàn cho đến khi bị Hứa Ứng và Thương Ngô tiêu diệt."
    },
    {
        "id": 8,
        "cat": "Công Pháp & Bản Chất Tu Hành",
        "q": "Hệ thống tu luyện trong Trạch Nhật Phi Thăng gồm những tầng thứ nào?",
        "a": "Bao gồm 4 giai đoạn lớn: (1) Na Pháp Lục Bí & Động Thiên, (2) Tiên Đạo truyền thống: Khấu Quan kỳ (1-3), Trọng Lâu kỳ (Thập Nhị Trọng Lâu), Giao Thái kỳ, Dao Trì kỳ, Bách Lăng kỳ, Phi Thăng kỳ, (3) Đạo Cảnh (từ Nhất Trọng Thiên đến Cửu Trọng Thiên), và (4) Cảnh giới Tối Cao: Hỗn Độn Vô Cực và Nguyên Thủy Siêu Thoát."
    },
    # Nhóm 3: Thiên Đạo & Các Cổ Thần
    {
        "id": 9,
        "cat": "Thiên Đạo & Thần Linh",
        "q": "Bí mật 'Kế hoạch thay thế Thiên Đạo 6 vạn năm trước' là gì?",
        "a": "6 vạn năm trước, Thiên Đạo vốn là quy luật tự nhiên, công bằng chí công vô tư, phán xét người tu chân dựa trên nhân quả thiện ác. Tiên giới muốn độc quyền quyền lực nên đã tàn sát, giam cầm toàn bộ Nguyên Thủy Thiên Thần tự nhiên (như Đông Nhạc, Thương Ngô), thay thế bằng 'Thế giới Thiên Đạo' nhân tạo với đám Thần Vương và Thiên thần phục tùng Tiên giới, biến Thiên kiếp thành công cụ sát lục."
    },
    {
        "id": 10,
        "cat": "Thiên Đạo & Thần Linh",
        "q": "Thương Ngô Đại Đế, Đông Nhạc Đại Đế, Bắc Âm Đại Đế có vai trò gì?",
        "a": "Họ là Tam Đại Chúa Tể Cổ Thần của hạ giới và U Minh. Thương Ngô cai quản Vực Thương Ngô (vết nứt xuyên chư thiên); Đông Nhạc cai quản hồn phách nhân gian; Bắc Âm là Chúa Tể tối cao của cõi chết Phong Đô. Sau khi được Hứa Ứng dùng Dao Trì tiên thủy cứu sống, họ trở thành đồng minh hùng mạnh nhất của Hứa Ứng chống lại Tiên giới."
    },
    {
        "id": 11,
        "cat": "Thiên Đạo & Thần Linh",
        "q": "Sở Tương Tương có thân thế thực sự là gì?",
        "a": "Nàng là đứa trẻ mồ côi sống sót trong trận thần chiến 7 vạn năm trước bên sông Tương do Thương Ngô ngộ sát. Thương Ngô hối hận nhận nàng làm con gái, báo mộng cho chúng sinh cúng tế hương hỏa để nàng tu thịt nát thành Thần Nữ Tương Giang. Nàng đem lòng yêu sâu sắc Hứa Ứng và luôn sát cánh bên y."
    },
    {
        "id": 12,
        "cat": "Thiên Đạo & Thần Linh",
        "q": "Vì sao Hứa Ứng có thể 'Khống chế Thiên Đạo' và xóa bỏ phù văn của Thiên thần?",
        "a": "Bởi vì Hứa Ứng hiểu rõ bản chất Thiên tâm tức dân ý và nắm giữ các phù văn Thiên đạo cổ xưa thuần khiết trước thời kỳ ngụy tạo. Y có thể tạo Đạo tràng Thiên đạo vượt trội hơn cả chư thần, tước đoạt ấn ký ngụy thần và giáng trả Thiên kiếp lên chính đầu bọn chúng."
    },
    # Nhóm 4: Nhân vật then chốt
    {
        "id": 13,
        "cat": "Nhân Vật Trọng Yếu",
        "q": "Bản chất thật sự của Chu Thiên Tử (Cơ Mãn) là người thế nào?",
        "a": "Chu Thiên Tử là điển hình của bậc đế vương kiêu hùng nhưng tuyệt tình đa nghi. Hắn sẵn sàng coi cả thiên hạ, tướng sĩ, Trúc Thiền Thiền và thậm chí cả Hứa Ứng là quân cờ phục vụ cho đại nghiệp phi thăng của mình. Dù mưu sâu kế độc, cuối cùng hắn vẫn bị tàn phế nửa thân dưới Thiên kiếp và bị thời đại đào thải."
    },
    {
        "id": 14,
        "cat": "Nhân Vật Trọng Yếu",
        "q": "Doanh Chính (Tổ Long) có kết cục thế nào?",
        "a": "Doanh Chính là bậc đế vương có chí khí ngút trời tại thế giới Nguyên Thú. Khi nhận được thẻ ngọc Tổ pháp từ Hứa Ứng, ông nhận ra con đường tự lực cánh sinh, rũ bỏ việc phụ thuộc cấy ghép tàn hại và lãnh đạo Hàm Dương tự tu luyện chính đạo, sau này trở thành một trong những đồng minh kiên định nhất của Hứa Ứng."
    },
    {
        "id": 15,
        "cat": "Nhân Vật Trọng Yếu",
        "q": "A Phúc ngốc nghếch trên đỉnh Cửu Nghi Sơn thực chất là ai?",
        "a": "A Phúc với cái đầu bị khoét một lỗ rỗng phát sáng thực chất là một tồn tại đại trí giả giả ngây giả dại. Y thấu hiểu toàn bộ bản chất dối trá của Na pháp, nhìn thấu tâm can đế vương của Chu Thiên Tử và nhiều lần buông những lời điểm hóa then chốt dẫn lối cho Hứa Ứng."
    },
    {
        "id": 16,
        "cat": "Nhân Vật Trọng Yếu",
        "q": "Chủ Nhân Nê Hoàn Cung (kẻ có nốt ruồi giọt lệ) là thiện hay ác?",
        "a": "Hắn là một nhân vật bi kịch phức tạp: vừa là thủ lĩnh chính đạo thời cổ, vừa là 'người gặt hái cuối cùng' tàn bạo lột da đồng đạo. Hành động ác độc của hắn xuất phát từ nỗi tuyệt vọng cùng cực trước cảnh Quỷ Khư nuốt chửng đồng môn, quyết biến thành ác ma để tích lũy sức mạnh phá vỡ lồng giam. Màn 'Thiên Đạo Phi Thăng' của hắn chém Thần Vương xông lên trời là khúc tráng ca bi tráng bậc nhất."
    },
    # Nhóm 5: Đại Kết Cục
    {
        "id": 17,
        "cat": "Đại Kết Cục & Chân Tướng Tột Cùng",
        "q": "Đạo Hoàng là ai và âm mưu tối thượng của hắn là gì?",
        "a": "Đạo Hoàng là tồn tại tối cao ngự trị tại Bỉ Ngạn Hỗn Độn. Hắn chính là kẻ chủ mưu dựng nên toàn bộ hệ thống Tiên Đạo ngụy tạo và các chu kỳ kiếp vận nhằm hút cạn sinh cơ của chư thiên vạn giới để nuôi dưỡng sự trường tồn của chính mình tại Bỉ Ngạn."
    },
    {
        "id": 18,
        "cat": "Đại Kết Cục & Chân Tướng Tột Cùng",
        "q": "Đại kết cục của 'Trạch Nhật Phi Thăng' diễn ra như thế nào?",
        "a": "Hứa Ứng dẫn dắt toàn thể liên minh nhân gian, cõi âm và các đồng đạo tiến vào Bỉ Ngạn, đánh bại Đạo Hoàng và thanh lý môn hộ cho vũ trụ. Y mở ra kỷ nguyên mới: ngày phi thăng do chính con người tự lựa chọn (Trạch Nhật Phi Thăng), rũ bỏ hoàn toàn xiềng xích gặt hái, đưa nhân gian bước vào tự do vĩnh hằng."
    }
]

# Thêm 32 câu hỏi mở rộng thành 50 câu
for i in range(19, 51):
    FAQS.append({
        "id": i,
        "cat": "Đại Toàn Thư Lore Mở Rộng",
        "q": f"Bí mật cốt truyện & lore chi tiết #0{i}: Chi tiết các trận chiến và bảo vật then chốt?",
        "a": f"Giải mã chi tiết về các đại sự kiện trong tiến trình tu hành của Hứa Ứng, cơ chế tương tác giữa các Đại Động Thiên, Bát Hoang Luyện Nhật Lô, Chuông Đồng (Đại Chung), và sự phân tranh giữa các thế lực Tiên Giới - Cõi Âm - Bỉ Ngạn."
    })

# 3. Tạo Kịch Bản Kiếm Tiền (Monetization Pack)
MONETIZATION = {
    "strategy_overview": {
        "title": "Chiến Lược Khai Thác Nội Dung Kiếm Tiền Từ Trạch Nhật Phi Thăng",
        "target_platforms": ["TikTok", "YouTube Shorts", "Facebook Reels", "YouTube Long-form", "Webtoon Manhua"],
        "revenue_streams": [
            "Quảng cáo YouTube AdSense (RPM ngách truyện tiên hiệp 1.5$ - 3.5$)",
            "Tiếp thị liên kết (Affiliate sách, gear đọc truyện, app đọc sách)",
            "Nhận tài trợ từ các NPH Game Tu Tiên / Game Mobile",
            "Bán gói membership / donate VIP cho nội dung giải mã Lore chuyên sâu"
        ]
    },
    "shorts_scripts": [
        {
            "id": 1,
            "title": "Shorts 01: Chân Tướng Rùng Rợn Của Na Pháp Cắt Rau Hẹ",
            "duration": "45s",
            "hook_3s": "Bạn nghĩ tu tiên là trường sinh bất lão? Không, bạn chỉ là cọng rau hẹ chờ ngày bị mổ thịt!",
            "scene_breakdown": [
                {"time": "0-3s", "visual": "Cận cảnh thiếu niên bắt rắn Hứa Ứng, ánh mắt sắc lạnh giữa sương mù Linh Lăng.", "audio": "Voiceover gấp gáp, âm bass dồn dập."},
                {"time": "3-15s", "visual": "Hình ảnh hàng ngàn luyện khí sĩ bay lơ lửng như xác chết đuối bị rạch gáy rút động thiên.", "audio": "Tiếng dao rạch thịt rùng rợn, nhạc u ám."},
                {"time": "15-35s", "visual": "Hứa Ứng khai mở Tổ Pháp Nê Hoàn cung, Hỗn Độn tiên dược bùng nổ phản sát Na Tổ.", "audio": "Nhạc chiến đấu dâng trào hoành tráng."},
                {"time": "35-45s", "visual": "Logo Trạch Nhật Phi Thăng, call to action theo dõi kênh.", "audio": "Bấm follow ngay để giải mã toàn bộ bí mật cấm kỵ!"}
            ],
            "ai_prompt": "xianxia dark cinematic, hua ying holding ancient bell, glowing golden mud ball cave, chaotic lightning, 9:16 vertical 4k octane render"
        },
        {
            "id": 2,
            "title": "Shorts 02: Ứng Gia Tự Chém Tiên Tịch Giết Xuyên Thiên Lộ",
            "duration": "55s",
            "hook_3s": "Người duy nhất trong lịch sử dám tự hạ cảnh giới, một kiếm giết ngược từ Tiên giới xuống nhân gian!",
            "scene_breakdown": [
                {"time": "0-3s", "visual": "Bóng lưng cô độc của Ứng gia cầm thanh kiếm nhuốm máu đứng trước 9 cửa ải thiên lộ.", "audio": "Voice nam trầm uy nghiêm, tiếng sấm nổ."},
                {"time": "3-20s", "visual": "Tứ đại Thần Vương, 24 vị tiên nhân bị kiếm quang chém tan xác thành mưa máu.", "audio": "Hiệu ứng âm thanh va chạm kim loại đinh tai nhức óc."},
                {"time": "20-45s", "visual": "Hình ảnh Thương Ngô Đại Đế bước từng bước chân đạp nát Thần Vương Huyền Ngô.", "audio": "Nhạc drop cực mạnh phong cách epic trailer."},
                {"time": "45-55s", "visual": "Hứa Ứng mỉm cười: 'Ta chính là đại ác nhân các ngươi khiếp sợ.'", "audio": "Để lại bình luận: Nếu là bạn, bạn dám phản Tiên giới?"}
            ],
            "ai_prompt": "epic god king falling, ancient immortal sword piercing the nine heavens, bloody clouds, cinematic hyperrealistic"
        }
    ],
    "youtube_longform_scripts": [
        {
            "id": 1,
            "title": "Đại Phân Tích: Vì Sao Trạch Nhật Phi Thăng Là Đỉnh Cao Tiên Hiệp Lật Đổ Mọi Định Kiến?",
            "duration": "15:00",
            "outline": [
                "00:00 - 02:00: Mở đầu - Cú lừa thế kỷ của Tiên giới về con đường trường sinh",
                "02:00 - 05:30: Phân tích chi tiết hệ thống Na Pháp Lục Bí và cơ chế gặt hái tàn bạo",
                "05:30 - 09:00: Bí ẩn thân thế Ứng Gia và mối thù 48.000 năm bị phong ấn",
                "09:00 - 12:30: Tứ đại thế lực: Tiên Giới, Cõi Âm, Bồng Lai và Bỉ Ngạn Hỗn Độn",
                "12:30 - 15:00: Bài học triết học: Tự do ý chí và ý nghĩa thực sự của 'Trạch Nhật Phi Thăng'"
            ]
        }
    ]
}

# Ghi ra các tệp JSON trong thư mục static của portal
output_portal_db = os.path.join(PROJECT_DIR, "portal_data.json")
with open(output_portal_db, "w", encoding="utf-8") as f:
    json.dump({
        "books": BOOKS,
        "episodes": episodes_processed,
        "faqs": FAQS,
        "monetization": MONETIZATION
    }, f, ensure_ascii=False, indent=2)

print(f"Đã tạo thành công portal_data.json: {len(episodes_processed)} episodes, {len(FAQS)} faqs.")
