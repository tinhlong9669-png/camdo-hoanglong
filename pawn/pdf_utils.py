import io
import os
import unicodedata

import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


def _register_vietnamese_font():
    """Đăng ký font hỗ trợ tiếng Việt trên Windows (Arial) hoặc Linux/Docker (DejaVuSans), fallback Helvetica."""
    font_pairs = [
        (r'C:\Windows\Fonts\arial.ttf', r'C:\Windows\Fonts\arialbd.ttf'),
        ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    ]
    for reg_path, bold_path in font_pairs:
        if os.path.exists(reg_path):
            if 'VNFont' not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont('VNFont', reg_path))
            if os.path.exists(bold_path) and 'VNFontBold' not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont('VNFontBold', bold_path))
            return 'VNFont', 'VNFontBold' if 'VNFontBold' in pdfmetrics.getRegisteredFontNames() else 'VNFont'
    return 'Helvetica', 'Helvetica-Bold'


def _safe_text(text: str, font_name: str) -> str:
    if font_name != 'Helvetica':
        return text
    normalized = unicodedata.normalize('NFKD', text)
    return ''.join(c for c in normalized if not unicodedata.combining(c)).replace('đ', 'd').replace('Đ', 'D')


def _make_qr_reader(data: str) -> ImageReader:
    img = qrcode.make(data)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return ImageReader(buf)


def generate_hop_dong_pdf(hop_dong) -> bytes:
    """HĐ-09: Xuất PDF phiếu cầm đồ kèm mã QR chứa mã hợp đồng."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    font_reg, font_bold = _register_vietnamese_font()

    y = height - 25 * mm
    c.setFont(font_bold, 16)
    c.drawString(20 * mm, y, _safe_text('CỬA HÀNG CẦM ĐỒ HOÀNG LONG', font_bold))
    y -= 6 * mm
    c.setFont(font_reg, 9)
    c.drawString(20 * mm, y, _safe_text('Địa chỉ: 02 Đường A2, KDC 91B, P. Ninh Kiều, TP. Cần Thơ | Hotline: 0944.006.013', font_reg))
    y -= 6 * mm
    c.setFont(font_bold, 10)
    c.drawString(20 * mm, y, _safe_text('PHIẾU CẦM ĐỒ & HỢP ĐỒNG CẦM CỐ TÀI SẢN', font_bold))

    # Mã QR góc phải
    qr = _make_qr_reader(hop_dong.ma_hop_dong)
    c.drawImage(qr, width - 50 * mm, height - 48 * mm, width=30 * mm, height=30 * mm)
    c.setFont(font_reg, 8)
    c.drawCentredString(width - 35 * mm, height - 52 * mm, hop_dong.ma_hop_dong)

    y -= 15 * mm
    c.line(20 * mm, y, width - 20 * mm, y)
    y -= 10 * mm

    lines = [
        f'Mã hợp đồng: {hop_dong.ma_hop_dong}',
        f'Khách hàng: {hop_dong.khach_hang.ho_ten} | SĐT: {hop_dong.khach_hang.so_dien_thoai}',
        f'CCCD: {hop_dong.khach_hang.cccd} | Địa chỉ: {hop_dong.khach_hang.dia_chi}',
        f'Ngày cầm: {hop_dong.ngay_cam.strftime("%d/%m/%Y")} | Ngày đến hạn: {hop_dong.ngay_den_han.strftime("%d/%m/%Y")}',
        f'Gói lãi: {hop_dong.goi_lai.ten_goi} ({hop_dong.lai_suat_chot}%/tháng - {hop_dong.ky_han_chot} ngày)',
        f'Tổng định giá: {hop_dong.tong_dinh_gia:,.0f} VNĐ | Hạn mức: {hop_dong.han_muc_toi_da:,.0f} VNĐ',
        f'Số tiền vay: {hop_dong.so_tien_vay:,.0f} VNĐ',
        f'Trạng thái: {hop_dong.get_trang_thai_display()}',
    ]

    c.setFont(font_reg, 11)
    for line in lines:
        c.drawString(20 * mm, y, _safe_text(line, font_reg))
        y -= 7 * mm

    y -= 4 * mm
    c.setFont(font_bold, 10)
    c.drawString(20 * mm, y, _safe_text('Quy định lãi suất & phí quản lý, thẩm định:', font_bold))
    y -= 5 * mm
    c.setFont(font_reg, 9)
    if hop_dong.so_tien_vay >= 10000000:
        muc_text = f'Khoản vay >= 10.000.000đ: Lãi suất {hop_dong.lai_suat_chot}%/tháng + phí quản lý & thẩm định (tổng 4.0%/tháng).'
        bac_text = 'Chi tiết bậc ngày: 1 - 3 ngày: 1% | 4 - 7 ngày: 1.5% | 8 - 15 ngày: 2.5% | 16 - 23 ngày: 3.5% | 24 - 30 ngày: 4%.'
    else:
        muc_text = f'Khoản vay < 10.000.000đ: Lãi suất {hop_dong.lai_suat_chot}%/tháng + phí quản lý & thẩm định (tổng 4.4%/tháng).'
        bac_text = 'Chi tiết bậc ngày: 1 - 3 ngày: 1.1% | 4 - 7 ngày: 1.65% | 8 - 15 ngày: 2.75% | 16 - 23 ngày: 3.85% | 24 - 30 ngày: 4.4%.'
    c.drawString(20 * mm, y, _safe_text(muc_text, font_reg))
    y -= 5 * mm
    c.drawString(20 * mm, y, _safe_text(bac_text, font_reg))
    y -= 7 * mm

    c.setFont(font_bold, 11)
    c.drawString(20 * mm, y, _safe_text('Danh sách tài sản cầm cố:', font_bold))
    y -= 7 * mm

    c.setFont(font_reg, 10)
    for idx, ct in enumerate(hop_dong.chi_tiets.select_related('tai_san', 'tai_san__loai_tai_san'), start=1):
        row = f'{idx}. {ct.tai_san.ten_tai_san} ({ct.tai_san.loai_tai_san.ten_loai}) - Định giá: {ct.gia_dinh_gia:,.0f} VNĐ'
        c.drawString(24 * mm, y, _safe_text(row, font_reg))
        y -= 6 * mm

    y -= 15 * mm
    c.setFont(font_bold, 10)
    c.drawString(30 * mm, y, _safe_text('ĐẠI DIỆN CỬA HÀNG', font_bold))
    c.drawString(130 * mm, y, _safe_text('KHÁCH HÀNG KÝ TÊN', font_bold))

    c.showPage()
    c.save()
    buf.seek(0)
    return buf.getvalue()


def generate_phieu_thu_pdf(phieu) -> bytes:
    """HĐ-09: Xuất PDF biên nhận thu tiền kèm mã QR chứa mã hợp đồng."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    font_reg, font_bold = _register_vietnamese_font()

    y = height - 25 * mm
    c.setFont(font_bold, 16)
    c.drawString(20 * mm, y, _safe_text('BIÊN NHẬN THU TIỀN', font_bold))
    y -= 7 * mm
    c.setFont(font_reg, 10)
    c.drawString(20 * mm, y, _safe_text(f'Mã phiếu: {phieu.ma_phieu}', font_reg))

    qr = _make_qr_reader(phieu.hop_dong.ma_hop_dong)
    c.drawImage(qr, width - 50 * mm, height - 48 * mm, width=30 * mm, height=30 * mm)

    y -= 15 * mm
    c.line(20 * mm, y, width - 20 * mm, y)
    y -= 10 * mm

    lines = [
        f'Mã hợp đồng: {phieu.hop_dong.ma_hop_dong}',
        f'Khách hàng: {phieu.hop_dong.khach_hang.ho_ten}',
        f'Loại thu: {phieu.get_loai_thu_display()}',
        f'Tiền gốc: {phieu.tien_goc:,.0f} VNĐ',
        f'Tiền lãi: {phieu.tien_lai:,.0f} VNĐ',
        f'Phí dịch vụ: {phieu.phi_dich_vu:,.0f} VNĐ ({phieu.ly_do_phi or "Không"})',
        f'TỔNG TIỀN THU: {phieu.so_tien:,.0f} VNĐ',
        f'Phương thức: {phieu.get_phuong_thuc_display()}',
        f'Ngày thu: {phieu.ngay_thu.strftime("%d/%m/%Y %H:%M")}',
        f'Nhân viên thu: {phieu.nhan_vien.ho_ten}',
    ]
    c.setFont(font_reg, 11)
    for line in lines:
        c.drawString(20 * mm, y, _safe_text(line, font_reg))
        y -= 7 * mm

    c.showPage()
    c.save()
    buf.seek(0)
    return buf.getvalue()


def _fmt_vnd(val) -> str:
    return f'{int(val or 0):,}'.replace(',', '.')


def generate_bao_cao_doanh_thu_pdf(
    *,
    rows: list[dict],
    tong_lai: int,
    tong_phi: int,
    tong_tl: int,
    mode: str = 'month',
    nguoi_lap: str = '',
    ngay_xuat_str: str = '',
) -> bytes:
    """BC-03B: Xuất PDF Báo cáo doanh thu cửa hàng theo tháng hoặc 30 ngày gần nhất."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    font_reg, font_bold = _register_vietnamese_font()

    left = 18 * mm
    right = width - 18 * mm
    col_x = [left, 50 * mm, 92 * mm, 132 * mm, 164 * mm, right]
    row_h = 7.5 * mm

    def draw_table_header(top_y):
        c.setFillColorRGB(0.12, 0.23, 0.37)
        c.rect(left, top_y - row_h, right - left, row_h, stroke=1, fill=1)
        c.setFillColorRGB(1, 1, 1)
        c.setFont(font_bold, 9.5)
        headers = ['Kỳ', 'Tiền lãi (VNĐ)', 'Phí dịch vụ (VNĐ)', 'Thanh lý (VNĐ)', 'Tổng kỳ (VNĐ)']
        c.drawString(col_x[0] + 3 * mm, top_y - 5.2 * mm, _safe_text(headers[0], font_bold))
        for idx in range(1, 5):
            c.drawRightString(col_x[idx + 1] - 2.5 * mm, top_y - 5.2 * mm, _safe_text(headers[idx], font_bold))
        c.setFillColorRGB(0, 0, 0)
        return top_y - row_h

    y = height - 20 * mm
    c.setFont(font_bold, 15)
    c.drawString(left, y, _safe_text('CỬA HÀNG CẦM ĐỒ HOÀNG LONG', font_bold))
    y -= 5.5 * mm
    c.setFont(font_reg, 9)
    c.drawString(
        left,
        y,
        _safe_text('Địa chỉ: 02 Đường A2, KDC 91B, P. Ninh Kiều, TP. Cần Thơ | Hotline: 0944.006.013', font_reg),
    )
    y -= 4 * mm
    c.line(left, y, right, y)

    y -= 10 * mm
    c.setFont(font_bold, 14)
    c.drawCentredString(width / 2, y, _safe_text('BÁO CÁO DOANH THU CỬA HÀNG', font_bold))
    y -= 6 * mm
    ky_mo_ta = '30 ngày gần nhất (theo ngày)' if mode == 'day' else '12 tháng gần nhất (theo tháng)'
    c.setFont(font_reg, 9.5)
    meta_line = f'Chế độ thống kê: {ky_mo_ta}'
    if ngay_xuat_str:
        meta_line += f'  |  Ngày xuất: {ngay_xuat_str}'
    if nguoi_lap:
        meta_line += f'  |  Người xuất: {nguoi_lap}'
    c.drawCentredString(width / 2, y, _safe_text(meta_line, font_reg))

    tong_cong = int(tong_lai or 0) + int(tong_phi or 0) + int(tong_tl or 0)
    y -= 10 * mm
    c.setFillColorRGB(0.96, 0.97, 0.99)
    c.rect(left, y - 15 * mm, right - left, 15 * mm, stroke=1, fill=1)
    c.setFillColorRGB(0, 0, 0)
    c.setFont(font_bold, 9.5)
    c.drawString(
        left + 4 * mm,
        y - 6 * mm,
        _safe_text(f'Tổng tiền lãi: {_fmt_vnd(tong_lai)} đ   |   Tổng phí dịch vụ: {_fmt_vnd(tong_phi)} đ', font_bold),
    )
    c.drawString(
        left + 4 * mm,
        y - 12 * mm,
        _safe_text(f'Tổng thanh lý: {_fmt_vnd(tong_tl)} đ   |   TỔNG DOANH THU: {_fmt_vnd(tong_cong)} đ', font_bold),
    )

    y -= 22 * mm
    y = draw_table_header(y)

    c.setFont(font_reg, 9.5)
    if not rows:
        c.rect(left, y - row_h, right - left, row_h, stroke=1, fill=0)
        c.drawCentredString(width / 2, y - 5.2 * mm, _safe_text('Chưa có dữ liệu doanh thu phát sinh trong kỳ.', font_reg))
        y -= row_h
    else:
        for r in rows:
            if y - row_h < 32 * mm:
                c.showPage()
                y = height - 20 * mm
                y = draw_table_header(y)
                c.setFont(font_reg, 9.5)

            lai_v = int(r.get('lai') or 0)
            phi_v = int(r.get('phi') or 0)
            tl_v = int(r.get('thanh_ly') or 0)
            sum_v = lai_v + phi_v + tl_v

            c.rect(left, y - row_h, right - left, row_h, stroke=1, fill=0)
            for cx in col_x[1:-1]:
                c.line(cx, y, cx, y - row_h)

            c.drawString(col_x[0] + 3 * mm, y - 5.2 * mm, _safe_text(str(r.get('label', '')), font_reg))
            c.drawRightString(col_x[2] - 2.5 * mm, y - 5.2 * mm, f'{_fmt_vnd(lai_v)} ' + _safe_text('đ', font_reg))
            c.drawRightString(col_x[3] - 2.5 * mm, y - 5.2 * mm, f'{_fmt_vnd(phi_v)} ' + _safe_text('đ', font_reg))
            c.drawRightString(col_x[4] - 2.5 * mm, y - 5.2 * mm, f'{_fmt_vnd(tl_v)} ' + _safe_text('đ', font_reg))
            c.drawRightString(col_x[5] - 2.5 * mm, y - 5.2 * mm, f'{_fmt_vnd(sum_v)} ' + _safe_text('đ', font_reg))
            y -= row_h

        # Dòng Tổng cộng cuối bảng
        if y - row_h < 32 * mm:
            c.showPage()
            y = height - 20 * mm
        c.setFillColorRGB(0.94, 0.95, 0.97)
        c.rect(left, y - row_h, right - left, row_h, stroke=1, fill=1)
        c.setFillColorRGB(0, 0, 0)
        for cx in col_x[1:-1]:
            c.line(cx, y, cx, y - row_h)
        c.setFont(font_bold, 9.5)
        c.drawString(col_x[0] + 3 * mm, y - 5.2 * mm, _safe_text('TỔNG CỘNG', font_bold))
        c.drawRightString(col_x[2] - 2.5 * mm, y - 5.2 * mm, f'{_fmt_vnd(tong_lai)} ' + _safe_text('đ', font_bold))
        c.drawRightString(col_x[3] - 2.5 * mm, y - 5.2 * mm, f'{_fmt_vnd(tong_phi)} ' + _safe_text('đ', font_bold))
        c.drawRightString(col_x[4] - 2.5 * mm, y - 5.2 * mm, f'{_fmt_vnd(tong_tl)} ' + _safe_text('đ', font_bold))
        c.drawRightString(col_x[5] - 2.5 * mm, y - 5.2 * mm, f'{_fmt_vnd(tong_cong)} ' + _safe_text('đ', font_bold))
        y -= row_h

    if y < 40 * mm:
        c.showPage()
        y = height - 25 * mm
    y -= 14 * mm
    c.setFont(font_bold, 10)
    c.drawCentredString(left + 35 * mm, y, _safe_text('NGƯỜI LẬP BIỂU', font_bold))
    c.drawCentredString(right - 35 * mm, y, _safe_text('QUẢN LÝ CỬA HÀNG', font_bold))
    y -= 5 * mm
    c.setFont(font_reg, 8.5)
    c.drawCentredString(left + 35 * mm, y, _safe_text('(Ký, ghi rõ họ tên)', font_reg))
    c.drawCentredString(right - 35 * mm, y, _safe_text('(Ký, đóng dấu xác nhận)', font_reg))

    c.showPage()
    c.save()
    buf.seek(0)
    return buf.getvalue()
