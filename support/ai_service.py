from decimal import Decimal
import re
import unicodedata

from django.conf import settings
from django.utils import timezone

from pawn.models import GoiLai, HopDong, LoaiTaiSan
from pawn.services import tinh_phi_quan_ly_goi_y, tinh_tien_lai, uoc_tinh_khoan_vay
from support.models import CauHoiThuongGap, HoiThoai, TinNhan


MAX_MESSAGE_LENGTH = 500
RATE_LIMIT_PER_MINUTE = 10
MAX_VERIFY_ATTEMPTS = 3


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize('NFKD', text.lower())
    return ''.join(c for c in nfkd if not unicodedata.combining(c)).replace('đ', 'd')


def tool_lay_thong_tin_lai_suat_va_thu_tuc() -> dict:
    """Hàm cho AI (function calling) lấy gói lãi và loại tài sản thực tế từ DB."""
    gois = list(GoiLai.objects.filter(dang_su_dung=True).values('ten_goi', 'lai_suat_thang', 'ky_han_ngay'))
    loais = list(LoaiTaiSan.objects.values('ten_loai', 'ty_le_cho_vay'))
    return {
        'goi_lai': [
            {
                'ten_goi': g['ten_goi'],
                'lai_suat_thang_phan_tram': float(g['lai_suat_thang']),
                'ky_han_ngay': g['ky_han_ngay'],
            }
            for g in gois
        ],
        'loai_tai_san': [
            {'ten_loai': l['ten_loai'], 'ty_le_cho_vay_phan_tram': float(l['ty_le_cho_vay'])}
            for l in loais
        ],
        'dia_chi': '02 Đường A2, KDC 91B, Phường Ninh Kiều, TP. Cần Thơ',
        'hotline': '0944006013',
        'gio_mo_cua': '08:00 - 20:00 tất cả các ngày trong tuần (kể cả Thứ 7, CN).',
        'giay_to_can_thiet': 'CCCD gắn chip bản gốc còn hiệu lực và giấy tờ chứng minh sở hữu tài sản (nếu có).',
        'quy_dinh_lai_va_phi': (
            'Lãi suất cơ bản tối đa 1.60%/tháng (tuân thủ trần 20%/năm). '
            'Tổng lãi + phí quản lý & thẩm định: khoản vay từ 10 triệu trở lên là 4.0%/tháng; dưới 10 triệu là 4.4%/tháng.'
        ),
    }


def tool_uoc_tinh_vay(ten_loai_tai_san: str, gia_tri_tai_san_vnd: float, so_ngay: int = 30) -> dict:
    """Hàm cho AI (function calling) ước tính khoản vay theo loại tài sản trong DB."""
    norm_query = _strip_accents(ten_loai_tai_san or '')
    loai = _detect_asset_type(norm_query)
    if not loai and norm_query:
        for item in LoaiTaiSan.objects.all():
            norm_item = _strip_accents(item.ten_loai)
            if norm_query in norm_item or norm_item in norm_query:
                loai = item
                break
    if not loai:
        loai = LoaiTaiSan.objects.first()
    goi = GoiLai.objects.filter(dang_su_dung=True).order_by('lai_suat_thang').first()
    if not loai or not goi:
        return {'loi': 'Chưa cấu hình loại tài sản hoặc gói lãi trong hệ thống.'}

    res = uoc_tinh_khoan_vay(
        ty_le_cho_vay=loai.ty_le_cho_vay,
        gia_tri_khai=Decimal(str(gia_tri_tai_san_vnd)),
        lai_suat_thang=goi.lai_suat_thang,
        so_ngay=so_ngay,
    )
    return {
        'loai_tai_san': loai.ten_loai,
        'ty_le_cho_vay_phan_tram': float(loai.ty_le_cho_vay),
        'han_muc_du_kien_vnd': int(res['han_muc_du_kien']),
        'lai_du_kien_vnd': int(res['lai_du_kien']),
        'lai_suat_thang_phan_tram': float(res['lai_suat_thang']),
        'so_ngay': res['so_ngay'],
        'luu_y': 'Đây chỉ là ước tính tham khảo; giá định giá chính thức do nhân viên cửa hàng kiểm tra thực tế.',
    }


def kiem_tra_xac_minh_hop_dong(hoi_thoai: HoiThoai, ma_hop_dong: str, so_dien_thoai: str, cccd_4_so: str) -> tuple[bool, str]:
    """AI-04: Máy chủ kiểm tra thông tin xác minh, không gửi CCCD cho mô hình AI."""
    if hoi_thoai.so_lan_xac_minh_sai >= MAX_VERIFY_ATTEMPTS:
        return False, 'Bạn đã nhập sai thông tin xác minh quá 3 lần trong phiên này. Vui lòng bấm "Gặp nhân viên" để được hỗ trợ trực tiếp.'

    hd = HopDong.objects.select_related('khach_hang').filter(ma_hop_dong__iexact=ma_hop_dong.strip()).first()
    if not hd:
        hoi_thoai.so_lan_xac_minh_sai += 1
        hoi_thoai.save(update_fields=['so_lan_xac_minh_sai'])
        return False, 'Thông tin hợp đồng không khớp. Vui lòng kiểm tra lại mã hợp đồng, SĐT và 4 số cuối CCCD.'

    sdt_ok = hd.khach_hang.so_dien_thoai.strip() == so_dien_thoai.strip()
    cccd_ok = hd.khach_hang.cccd.strip()[-4:] == cccd_4_so.strip()
    if not (sdt_ok and cccd_ok):
        hoi_thoai.so_lan_xac_minh_sai += 1
        hoi_thoai.save(update_fields=['so_lan_xac_minh_sai'])
        return False, 'Thông tin xác minh không chính xác. Vui lòng kiểm tra lại.'

    if hd.is_active:
        tien_lai, so_ngay = tinh_tien_lai(hd.so_tien_vay, hd.lai_suat_chot, hd.ngay_tinh_lai_cuoi)
        phi_ql = tinh_phi_quan_ly_goi_y(hd.so_tien_vay, tien_lai, so_ngay)
        tong_lai_phi = tien_lai + phi_ql
        tong_chuoc = hd.so_tien_vay + tong_lai_phi
        msg = (
            f'Thông tin hợp đồng {hd.ma_hop_dong} ({hd.get_trang_thai_display()}):\n'
            f'- Ngày đến hạn: {hd.ngay_den_han.strftime("%d/%m/%Y")}\n'
            f'- Tiền lãi & phí tạm tính ({so_ngay} ngày): {f"{int(tong_lai_phi):,}".replace(",", ".")} VNĐ\n'
            f'- Tổng tiền chuộc đồ hôm nay: {f"{int(tong_chuoc):,}".replace(",", ".")} VNĐ'
        )
    else:
        msg = (
            f'Hợp đồng {hd.ma_hop_dong} hiện đang ở trạng thái: {hd.get_trang_thai_display()} '
            f'(ngày cầm {hd.ngay_cam.strftime("%d/%m/%Y")}).'
        )
    return True, msg


def _extract_vnd_amount(norm_text: str) -> Decimal | None:
    """Trích xuất giá trị tiền ước tính từ câu hỏi (vd: '20 triệu', '20tr', '15.000.000')."""
    m = re.search(r'(\d+(?:[.,]\d+)?)\s*(trieu|tr|cu)\b', norm_text)
    if m:
        num = Decimal(m.group(1).replace(',', '.'))
        return num * Decimal('1000000')
    m2 = re.search(r'(\d{1,3}(?:[.,]\d{3})+|\d{6,})\s*(d|dong|vnd)?\b', norm_text)
    if m2:
        digits = re.sub(r'[.,]', '', m2.group(1))
        return Decimal(digits)
    return None


def _detect_asset_type(norm_text: str) -> LoaiTaiSan | None:
    mapping = [
        (['dien thoai', 'dt', 'iphone', 'ipad', 'tablet', 'samsung', 'xiaomi', 'oppo', 'pro max'], 'Điện thoại'),
        (['laptop', 'macbook', 'may tinh', 'thinkpad', 'dell', 'asus'], 'Laptop'),
        (['xe may', 'vision', 'sh', 'air blade', 'exciter', 'wave', 'vario', 'xe'], 'Xe máy'),
        (['vang', 'trang suc', 'nhan', 'day chuyen', 'lac tay', 'sjc', '9999'], 'Vàng'),
    ]
    for keywords, loai_prefix in mapping:
        if any(re.search(r'\b' + re.escape(kw) + r'\b', norm_text) for kw in keywords):
            found = LoaiTaiSan.objects.filter(ten_loai__icontains=loai_prefix).first()
            if found:
                return found
    return None


def fallback_keyword_reply(user_text: str, hoi_thoai: HoiThoai | None = None) -> dict:
    """AI-07: Chế độ dự phòng tìm theo từ khóa trong CauHoiThuongGap và ước tính khoản vay."""
    norm = _strip_accents(user_text)

    if any(k in norm for k in ['gap nhan vien', 'nhan vien', 'tu van vien', 'nguoi that', 'ho tro truc tiep']):
        return {
            'reply': 'Mình đã chuyển hội thoại của bạn vào hàng chờ nhân viên. Nhân viên trực quầy sẽ phản hồi bạn trong giây lát!',
            'transfer_staff': True,
            'show_verify_form': False,
        }

    if any(k in norm for k in ['tra cuu', 'hop dong cua toi', 'kiem tra hop dong', 'den han', 'dong lai bao nhieu']):
        return {
            'reply': 'Để tra cứu thông tin hợp đồng bảo mật, bạn vui lòng điền Mã hợp đồng, Số điện thoại và 4 số cuối CCCD vào biểu mẫu xác minh bên dưới.',
            'transfer_staff': False,
            'show_verify_form': True,
        }

    if norm in ['hi', 'hello', 'chao', 'xin chao', 'alo', 'shop oi', 'ad oi']:
        return {
            'reply': 'Xin chào! Mình là trợ lý AI của Cầm đồ Hoàng Long. Bạn cần hỏi về lãi suất, thủ tục, ước tính khoản vay hay tra cứu hợp đồng ạ?',
            'transfer_staff': False,
            'show_verify_form': False,
        }

    # AI-03 ở chế độ dự phòng: ước tính khoản vay (hỗ trợ cả câu trả lời nối tiếp như "chac 15tr")
    loai_ts = _detect_asset_type(norm)
    gia_tri = _extract_vnd_amount(norm)
    hoi_vay = any(k in norm for k in ['cam duoc', 'vay duoc', 'uoc tinh', 'dinh gia', 'bao nhieu', 'nhieu', 'bn'])

    if gia_tri and not loai_ts and hoi_thoai is not None:
        prev_msgs = hoi_thoai.tin_nhans.order_by('-id')[:6]
        for pm in prev_msgs:
            detected = _detect_asset_type(_strip_accents(pm.noi_dung))
            if detected:
                loai_ts = detected
                break

    if loai_ts or gia_tri:
        if not loai_ts and (hoi_vay or gia_tri):
            loai_ts = LoaiTaiSan.objects.first()
        if gia_tri and loai_ts:
            est = tool_uoc_tinh_vay(loai_ts.ten_loai, float(gia_tri), 30)
            return {
                'reply': (
                    f'Ước tính cho {est["loai_tai_san"]} (tỷ lệ cho vay {est["ty_le_cho_vay_phan_tram"]}%):\n'
                    f'- Số tiền vay dự kiến: {est["han_muc_du_kien_vnd"]:,} VNĐ\n'
                    f'- Tiền lãi dự kiến (30 ngày, {est["lai_suat_thang_phan_tram"]}%/tháng): {est["lai_du_kien_vnd"]:,} VNĐ\n'
                    f'Lưu ý: Giá định giá chính thức sẽ do nhân viên cửa hàng kiểm tra thực tế.'
                ),
                'transfer_staff': False,
                'show_verify_form': False,
            }
        if loai_ts:
            return {
                'reply': (
                    f'Với nhóm {loai_ts.ten_loai}, cửa hàng hỗ trợ cho vay tối đa {loai_ts.ty_le_cho_vay}% giá trị định giá.\n'
                    'Bạn vui lòng cho biết giá trị ước tính hiện tại của tài sản (ví dụ: "điện thoại giá 20 triệu") để mình tính ngay số tiền vay và lãi dự kiến nhé! '
                    '(Lưu ý: giá định giá chính thức do nhân viên cửa hàng kiểm tra trực tiếp.)'
                ),
                'transfer_staff': False,
                'show_verify_form': False,
            }

    # Tìm trong bảng CauHoiThuongGap
    best_faq = None
    best_score = 0
    for faq in CauHoiThuongGap.objects.filter(hien_thi=True):
        keywords = [_strip_accents(k.strip()) for k in faq.tu_khoa.split(',') if k.strip()]
        score = sum(1 for kw in keywords if kw in norm)
        if score > best_score:
            best_score = score
            best_faq = faq

    if best_faq and best_score > 0:
        return {
            'reply': best_faq.cau_tra_loi,
            'transfer_staff': False,
            'show_verify_form': False,
        }

    return {
        'reply': (
            'Xin lỗi, hiện tại mình chưa có thông tin chính xác cho câu hỏi này hoặc nội dung nằm ngoài phạm vi tư vấn cầm đồ. '
            'Bạn có thể bấm nút "Gặp nhân viên" để được nhân viên cửa hàng hỗ trợ trực tiếp nhé!'
        ),
        'transfer_staff': False,
        'show_verify_form': False,
    }


def process_customer_message(hoi_thoai: HoiThoai, user_text: str) -> dict:
    """
    Xử lý tin nhắn khách hàng:
    - Kiểm tra độ dài, rate limit (AI-05)
    - Nếu đã chuyển nhân viên -> không để AI trả lời đè
    - Gọi Gemini API với function calling (timeout 10s), lỗi/hết hạn mức -> fallback CauHoiThuongGap (AI-07)
    """
    text = (user_text or '').strip()
    if not text:
        return {'error': 'Vui lòng nhập nội dung tin nhắn.'}
    if len(text) > MAX_MESSAGE_LENGTH:
        return {'error': f'Tin nhắn tối đa {MAX_MESSAGE_LENGTH} ký tự.'}

    one_min_ago = timezone.now() - timezone.timedelta(minutes=1)
    recent_count = TinNhan.objects.filter(
        hoi_thoai=hoi_thoai,
        nguoi_gui=TinNhan.NguoiGui.KHACH,
        thoi_gian__gte=one_min_ago,
    ).count()
    if recent_count >= RATE_LIMIT_PER_MINUTE:
        return {'error': 'Bạn gửi tin quá nhanh. Vui lòng đợi vài giây rồi thử lại.'}

    TinNhan.objects.create(
        hoi_thoai=hoi_thoai,
        nguoi_gui=TinNhan.NguoiGui.KHACH,
        noi_dung=text,
    )

    if hoi_thoai.trang_thai in (HoiThoai.TrangThai.CHO_NHAN_VIEN, HoiThoai.TrangThai.NHAN_VIEN_TRA_LOI):
        return {
            'reply': 'Hội thoại đang được kết nối với nhân viên. Vui lòng chờ nhân viên phản hồi.',
            'transfer_staff': False,
            'show_verify_form': False,
        }

    norm = _strip_accents(text)
    if any(k in norm for k in ['gap nhan vien', 'chuyen nhan vien', 'noi chuyen voi nhan vien']):
        hoi_thoai.trang_thai = HoiThoai.TrangThai.CHO_NHAN_VIEN
        hoi_thoai.save(update_fields=['trang_thai'])
        reply_text = 'Mình đã chuyển hội thoại vào hàng chờ nhân viên. Nhân viên cửa hàng sẽ trả lời bạn ngay!'
        TinNhan.objects.create(hoi_thoai=hoi_thoai, nguoi_gui=TinNhan.NguoiGui.AI, noi_dung=reply_text)
        return {'reply': reply_text, 'transfer_staff': True, 'show_verify_form': False}

    if any(k in norm for k in ['tra cuu hop dong', 'hop dong cua toi', 'kiem tra hop dong']):
        reply_text = 'Để tra cứu hợp đồng của bạn, vui lòng nhập Mã hợp đồng, Số điện thoại và 4 số cuối CCCD vào biểu mẫu xác minh.'
        TinNhan.objects.create(hoi_thoai=hoi_thoai, nguoi_gui=TinNhan.NguoiGui.AI, noi_dung=reply_text)
        return {'reply': reply_text, 'transfer_staff': False, 'show_verify_form': True}

    api_key = getattr(settings, 'GEMINI_API_KEY', '').strip()
    if api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key, http_options={'timeout': settings.AI_TIMEOUT_SECONDS * 1000})
            system_prompt = (
                'Bạn là trợ lý AI chăm sóc khách hàng của Cửa hàng Cầm đồ Hoàng Long. '
                'Trả lời ngắn gọn, lịch sự bằng tiếng Việt. '
                'Luôn gọi hàm để lấy số liệu lãi suất, hạn mức từ CSDL, tuyệt đối không tự bịa số liệu. '
                'Khi ước tính khoản vay, luôn nhắc giá định giá chính thức do nhân viên cửa hàng quyết định. '
                'Nếu khách hỏi ngoài phạm vi cầm đồ hoặc bạn không biết, hãy nói không biết và đề nghị gặp nhân viên. '
                'Không bao giờ yêu cầu khách gửi số CCCD đầy đủ hay mật khẩu trong đoạn chat.'
            )
            recent_history = list(hoi_thoai.tin_nhans.order_by('-id')[:8])[::-1]
            history_lines = [
                f'{"Khách" if m.nguoi_gui == TinNhan.NguoiGui.KHACH else "Trợ lý"}: {m.noi_dung}'
                for m in recent_history
            ]
            prompt_with_context = '\n'.join(history_lines)

            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt_with_context,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    tools=[tool_lay_thong_tin_lai_suat_va_thu_tuc, tool_uoc_tinh_vay],
                    temperature=0.3,
                ),
            )
            ai_text = (response.text or '').strip()
            if ai_text:
                TinNhan.objects.create(hoi_thoai=hoi_thoai, nguoi_gui=TinNhan.NguoiGui.AI, noi_dung=ai_text)
                return {'reply': ai_text, 'transfer_staff': False, 'show_verify_form': False}
        except Exception:
            pass

    # Fallback (AI-07)
    fb = fallback_keyword_reply(text, hoi_thoai=hoi_thoai)
    if fb['transfer_staff']:
        hoi_thoai.trang_thai = HoiThoai.TrangThai.CHO_NHAN_VIEN
        hoi_thoai.save(update_fields=['trang_thai'])
    TinNhan.objects.create(hoi_thoai=hoi_thoai, nguoi_gui=TinNhan.NguoiGui.AI, noi_dung=fb['reply'])
    return fb
