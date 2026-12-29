from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from pawn.models import ChiTietHopDong, HopDong, PhieuThu, TaiSan, ThanhLy


def round_vnd(amount: Decimal) -> Decimal:
    """Làm tròn tiền VNĐ đến hàng nghìn (1.000 đ) theo thực tế giao dịch."""
    return (Decimal(amount) / Decimal('1000')).quantize(Decimal('1'), rounding=ROUND_HALF_UP) * Decimal('1000')


def tinh_han_muc_tai_san(gia_dinh_gia: Decimal, ty_le_cho_vay: Decimal) -> Decimal:
    """Hạn mức cho vay của 1 tài sản = giá định giá * tỷ lệ cho vay (%)."""
    if gia_dinh_gia <= 0 or ty_le_cho_vay <= 0:
        return Decimal('0')
    return round_vnd(Decimal(gia_dinh_gia) * Decimal(ty_le_cho_vay) / Decimal('100'))


def tinh_tien_lai(
    so_tien_vay: Decimal,
    lai_suat_thang: Decimal,
    tu_ngay,
    den_ngay=None,
) -> tuple[Decimal, int]:
    """
    HĐ-03: Tiền lãi = tiền vay * lãi suất tháng (%) * số ngày / 30, tối thiểu 1 ngày.
    Trả về (tien_lai, so_ngay).
    """
    den_ngay = den_ngay or timezone.localdate()
    so_ngay = max((den_ngay - tu_ngay).days, 1)
    lai = (
        Decimal(so_tien_vay)
        * (Decimal(lai_suat_thang) / Decimal('100'))
        * Decimal(so_ngay)
        / Decimal('30')
    )
    return round_vnd(lai), so_ngay


def tinh_phi_quan_ly_goi_y(
    so_tien_vay: Decimal,
    tien_lai: Decimal,
    so_ngay: int,
) -> Decimal:
    """
    Tính gợi ý phí quản lý, trượt giá & thẩm định (tách riêng với tiền lãi):
    - Khoản vay >= 10.000.000 đ: tổng lãi + phí = 4,0%/tháng (1-3d: 1%, 4-7d: 1.5%, 8-15d: 2.5%, 16-23d: 3.5%, 24-30d: 4%)
    - Khoản vay < 10.000.000 đ : tổng lãi + phí = 4,4%/tháng (1-3d: 1.1%, 4-7d: 1.65%, 8-15d: 2.75%, 16-23d: 3.85%, 24-30d: 4.4%)
    """
    so_ngay = max(so_ngay, 1)
    is_tu_10_trieu = Decimal(so_tien_vay) >= Decimal('10000000')
    if is_tu_10_trieu:
        if so_ngay <= 3:
            ty_le_tong = Decimal('1.0')
        elif so_ngay <= 7:
            ty_le_tong = Decimal('1.5')
        elif so_ngay <= 15:
            ty_le_tong = Decimal('2.5')
        elif so_ngay <= 23:
            ty_le_tong = Decimal('3.5')
        elif so_ngay <= 30:
            ty_le_tong = Decimal('4.0')
        else:
            ty_le_tong = Decimal('4.0') * Decimal(so_ngay) / Decimal('30')
    else:
        if so_ngay <= 3:
            ty_le_tong = Decimal('1.1')
        elif so_ngay <= 7:
            ty_le_tong = Decimal('1.65')
        elif so_ngay <= 15:
            ty_le_tong = Decimal('2.75')
        elif so_ngay <= 23:
            ty_le_tong = Decimal('3.85')
        elif so_ngay <= 30:
            ty_le_tong = Decimal('4.4')
        else:
            ty_le_tong = Decimal('4.4') * Decimal(so_ngay) / Decimal('30')

    tong_muc = round_vnd(Decimal(so_tien_vay) * ty_le_tong / Decimal('100'))
    return max(Decimal('0'), tong_muc - Decimal(tien_lai))


def kiem_tra_canh_bao_tran_lai_phi(
    so_tien_vay: Decimal,
    tien_lai: Decimal,
    phi_dich_vu: Decimal,
    so_ngay: int,
) -> bool:
    """Cảnh báo quản lý nếu tổng lãi + phí dịch vụ quy đổi vượt trần 20%/năm."""
    if so_tien_vay <= 0 or so_ngay <= 0:
        return False
    tran_toi_da = (
        Decimal(so_tien_vay)
        * Decimal('0.20')
        * Decimal(so_ngay)
        / Decimal('365')
    )
    return (Decimal(tien_lai) + Decimal(phi_dich_vu)) > tran_toi_da


def uoc_tinh_khoan_vay(ty_le_cho_vay: Decimal, gia_tri_khai: Decimal, lai_suat_thang: Decimal, so_ngay: int = 30) -> dict:
    """Dùng chung cho web và AI-03 (ước tính khoản vay)."""
    han_muc = tinh_han_muc_tai_san(gia_tri_khai, ty_le_cho_vay)
    tien_lai = round_vnd(
        han_muc * (Decimal(lai_suat_thang) / Decimal('100')) * Decimal(max(so_ngay, 1)) / Decimal('30')
    )
    return {
        'han_muc_du_kien': han_muc,
        'lai_du_kien': tien_lai,
        'so_ngay': max(so_ngay, 1),
        'lai_suat_thang': lai_suat_thang,
    }


def tao_ma_hop_dong() -> str:
    today_str = timezone.localdate().strftime('%y%m%d')
    suffix = uuid.uuid4().hex[:5].upper()
    return f'HD{today_str}-{suffix}'


def tao_ma_phieu_thu() -> str:
    today_str = timezone.localdate().strftime('%y%m%d')
    suffix = uuid.uuid4().hex[:5].upper()
    return f'PT{today_str}-{suffix}'


def cap_nhat_trang_thai_qua_han():
    """Đồng bộ trạng thái Quá hạn cho các hợp đồng đang cầm đã qua ngày đến hạn."""
    today = timezone.localdate()
    return HopDong.objects.filter(
        trang_thai=HopDong.TrangThai.DANG_CAM,
        ngay_den_han__lt=today,
    ).update(trang_thai=HopDong.TrangThai.QUA_HAN)


@transaction.atomic
def lap_hop_dong_cam(
    *,
    khach_hang,
    nhan_vien,
    goi_lai,
    so_tien_vay: Decimal,
    ngay_cam,
    items: list[dict],
    ghi_chu: str = '',
) -> HopDong:
    """
    HĐ-01 & HĐ-02: Lập hợp đồng cầm với 1 hoặc nhiều tài sản trong 1 transaction.
    items: danh sách {'tai_san': TaiSan, 'gia_dinh_gia': Decimal, 'ghi_chu': str}
    """
    if not items:
        raise ValidationError('Hợp đồng phải có ít nhất 1 tài sản cầm cố.')

    if goi_lai.lai_suat_thang > settings.MAX_MONTHLY_INTEREST_RATE:
        raise ValidationError(
            f'Gói lãi vượt quá mức quy định ({settings.MAX_MONTHLY_INTEREST_RATE}%/tháng).'
        )

    tong_dinh_gia = Decimal('0')
    han_muc_toi_da = Decimal('0')
    seen_ids = set()

    for item in items:
        tai_san = item['tai_san']
        gia_dinh_gia = Decimal(item['gia_dinh_gia'])
        if tai_san.id in seen_ids:
            raise ValidationError(f'Tài sản "{tai_san.ten_tai_san}" bị trùng trong hợp đồng.')
        seen_ids.add(tai_san.id)

        if tai_san.chu_so_huu_id != khach_hang.id:
            raise ValidationError(
                f'Tài sản "{tai_san.ten_tai_san}" không thuộc về khách hàng {khach_hang.ho_ten}.'
            )

        dang_hieu_luc = ChiTietHopDong.objects.filter(
            tai_san=tai_san,
            hop_dong__trang_thai__in=[HopDong.TrangThai.DANG_CAM, HopDong.TrangThai.QUA_HAN],
        ).exists()
        if dang_hieu_luc or tai_san.trang_thai == TaiSan.TrangThai.DANG_CAM:
            raise ValidationError(
                f'Tài sản "{tai_san.ten_tai_san}" đang nằm trong một hợp đồng còn hiệu lực.'
            )

        han_muc_ts = tinh_han_muc_tai_san(gia_dinh_gia, tai_san.loai_tai_san.ty_le_cho_vay)
        item['han_muc_tai_san'] = han_muc_ts
        tong_dinh_gia += gia_dinh_gia
        han_muc_toi_da += han_muc_ts

    if Decimal(so_tien_vay) > han_muc_toi_da:
        raise ValidationError(
            f'Số tiền vay ({so_tien_vay:,.0f} đ) vượt quá hạn mức tối đa ({han_muc_toi_da:,.0f} đ).'
        )

    ngay_den_han = ngay_cam + timedelta(days=goi_lai.ky_han_ngay)
    hop_dong = HopDong.objects.create(
        ma_hop_dong=tao_ma_hop_dong(),
        khach_hang=khach_hang,
        nhan_vien=nhan_vien,
        goi_lai=goi_lai,
        lai_suat_chot=goi_lai.lai_suat_thang,
        ky_han_chot=goi_lai.ky_han_ngay,
        tong_dinh_gia=tong_dinh_gia,
        han_muc_toi_da=han_muc_toi_da,
        so_tien_vay=Decimal(so_tien_vay),
        ngay_cam=ngay_cam,
        ngay_den_han=ngay_den_han,
        ngay_tinh_lai_cuoi=ngay_cam,
        trang_thai=HopDong.TrangThai.DANG_CAM,
        ghi_chu=ghi_chu,
    )

    for item in items:
        tai_san = item['tai_san']
        ChiTietHopDong.objects.create(
            hop_dong=hop_dong,
            tai_san=tai_san,
            gia_dinh_gia=item['gia_dinh_gia'],
            han_muc_tai_san=item['han_muc_tai_san'],
            ghi_chu=item.get('ghi_chu', ''),
        )
        tai_san.trang_thai = TaiSan.TrangThai.DANG_CAM
        tai_san.save(update_fields=['trang_thai'])

    return hop_dong


@transaction.atomic
def dong_lai_gia_han(
    *,
    hop_dong: HopDong,
    nhan_vien,
    phuong_thuc: str = PhieuThu.PhuongThuc.TIEN_MAT,
    phi_dich_vu: Decimal = Decimal('0'),
    ly_do_phi: str = '',
    ghi_chu: str = '',
    ngay_thu=None,
) -> tuple[PhieuThu, bool]:
    """
    HĐ-04: Thu lãi đến hiện tại, dời ngày đến hạn thêm 1 kỳ, lập phiếu thu trong transaction.
    Trả về (phieu_thu, canh_bao_tran).
    """
    if not hop_dong.is_active:
        raise ValidationError('Chỉ có thể đóng lãi cho hợp đồng đang cầm hoặc quá hạn.')

    phi_dich_vu = Decimal(phi_dich_vu or 0)
    if phi_dich_vu > 0 and not ly_do_phi.strip():
        raise ValidationError('Phải ghi rõ lý do khi thu phí dịch vụ riêng.')

    ngay_thu_date = ngay_thu or timezone.localdate()
    tien_lai, so_ngay = tinh_tien_lai(
        hop_dong.so_tien_vay,
        hop_dong.lai_suat_chot,
        hop_dong.ngay_tinh_lai_cuoi,
        ngay_thu_date,
    )
    canh_bao = kiem_tra_canh_bao_tran_lai_phi(hop_dong.so_tien_vay, tien_lai, phi_dich_vu, so_ngay)

    tong_thu = tien_lai + phi_dich_vu
    phieu = PhieuThu.objects.create(
        ma_phieu=tao_ma_phieu_thu(),
        hop_dong=hop_dong,
        nhan_vien=nhan_vien,
        loai_thu=PhieuThu.LoaiThu.DONG_LAI,
        tien_goc=Decimal('0'),
        tien_lai=tien_lai,
        phi_dich_vu=phi_dich_vu,
        ly_do_phi=ly_do_phi.strip(),
        so_tien=tong_thu,
        phuong_thuc=phuong_thuc,
        ghi_chu=ghi_chu,
    )

    hop_dong.ngay_tinh_lai_cuoi = ngay_thu_date
    hop_dong.ngay_den_han = hop_dong.ngay_den_han + timedelta(days=hop_dong.ky_han_chot)
    if hop_dong.ngay_den_han >= ngay_thu_date:
        hop_dong.trang_thai = HopDong.TrangThai.DANG_CAM
    hop_dong.save(update_fields=['ngay_tinh_lai_cuoi', 'ngay_den_han', 'trang_thai'])

    return phieu, canh_bao


@transaction.atomic
def chuoc_tai_san(
    *,
    hop_dong: HopDong,
    nhan_vien,
    phuong_thuc: str = PhieuThu.PhuongThuc.TIEN_MAT,
    phi_dich_vu: Decimal = Decimal('0'),
    ly_do_phi: str = '',
    ghi_chu: str = '',
    ngay_thu=None,
) -> tuple[PhieuThu, bool]:
    """
    HĐ-05: Thu gốc và lãi còn lại, hợp đồng chuyển Đã chuộc, tài sản chuyển Đã trả.
    """
    if not hop_dong.is_active:
        raise ValidationError('Hợp đồng này không còn hiệu lực để chuộc.')

    phi_dich_vu = Decimal(phi_dich_vu or 0)
    if phi_dich_vu > 0 and not ly_do_phi.strip():
        raise ValidationError('Phải ghi rõ lý do khi thu phí dịch vụ riêng.')

    ngay_thu_date = ngay_thu or timezone.localdate()
    tien_lai, so_ngay = tinh_tien_lai(
        hop_dong.so_tien_vay,
        hop_dong.lai_suat_chot,
        hop_dong.ngay_tinh_lai_cuoi,
        ngay_thu_date,
    )
    canh_bao = kiem_tra_canh_bao_tran_lai_phi(hop_dong.so_tien_vay, tien_lai, phi_dich_vu, so_ngay)

    tong_thu = hop_dong.so_tien_vay + tien_lai + phi_dich_vu
    phieu = PhieuThu.objects.create(
        ma_phieu=tao_ma_phieu_thu(),
        hop_dong=hop_dong,
        nhan_vien=nhan_vien,
        loai_thu=PhieuThu.LoaiThu.CHUOC_DO,
        tien_goc=hop_dong.so_tien_vay,
        tien_lai=tien_lai,
        phi_dich_vu=phi_dich_vu,
        ly_do_phi=ly_do_phi.strip(),
        so_tien=tong_thu,
        phuong_thuc=phuong_thuc,
        ghi_chu=ghi_chu,
    )

    hop_dong.ngay_tinh_lai_cuoi = ngay_thu_date
    hop_dong.trang_thai = HopDong.TrangThai.DA_CHUOC
    hop_dong.save(update_fields=['ngay_tinh_lai_cuoi', 'trang_thai'])

    tai_san_ids = hop_dong.chi_tiets.values_list('tai_san_id', flat=True)
    TaiSan.objects.filter(id__in=tai_san_ids).update(trang_thai=TaiSan.TrangThai.DA_TRA)

    return phieu, canh_bao


@transaction.atomic
def thanh_ly_hop_dong(
    *,
    hop_dong: HopDong,
    quan_ly,
    gia_ban: Decimal,
    chi_phi_thanh_ly: Decimal = Decimal('0'),
    ghi_chu: str = '',
) -> ThanhLy:
    """
    HĐ-08: Quá hạn > 7 ngày (cấu hình được) và đã báo khách thì Quản lý được thanh lý.
    Phần thừa sau khi trừ gốc, lãi, chi phí trả lại khách.
    """
    if not quan_ly.is_quan_ly:
        raise ValidationError('Chỉ Quản lý mới được phép thanh lý hợp đồng.')

    if not hop_dong.is_active:
        raise ValidationError('Hợp đồng không ở trạng thái hiệu lực để thanh lý.')

    so_ngay_qh = hop_dong.so_ngay_qua_han()
    nguong = settings.PAWNSHOP_LIQUIDATION_OVERDUE_DAYS
    if so_ngay_qh <= nguong:
        raise ValidationError(f'Hợp đồng chưa quá hạn hơn {nguong} ngày (hiện tại: {so_ngay_qh} ngày).')

    if not hop_dong.da_bao_khach_thanh_ly:
        raise ValidationError('Phải xác nhận đã thông báo cho khách hàng trước khi thanh lý.')

    tien_lai, _ = tinh_tien_lai(
        hop_dong.so_tien_vay,
        hop_dong.lai_suat_chot,
        hop_dong.ngay_tinh_lai_cuoi,
    )
    gia_ban = Decimal(gia_ban)
    if gia_ban > hop_dong.tong_dinh_gia:
        raise ValidationError(
            f'Giá bán thanh lý ({gia_ban:,.0f} đ) không được vượt quá tổng định giá tài sản ({hop_dong.tong_dinh_gia:,.0f} đ).'
        )
    chi_phi = Decimal(chi_phi_thanh_ly or 0)
    tien_thua = gia_ban - hop_dong.so_tien_vay - tien_lai - chi_phi
    tien_tra_khach = max(Decimal('0'), tien_thua)

    bien_ban = ThanhLy.objects.create(
        hop_dong=hop_dong,
        quan_ly=quan_ly,
        gia_ban=gia_ban,
        tong_no_goc=hop_dong.so_tien_vay,
        tong_lai_chua_thu=tien_lai,
        chi_phi_thanh_ly=chi_phi,
        tien_tra_khach=tien_tra_khach,
        ghi_chu=ghi_chu,
    )

    hop_dong.trang_thai = HopDong.TrangThai.DA_THANH_LY
    hop_dong.save(update_fields=['trang_thai'])

    tai_san_ids = hop_dong.chi_tiets.values_list('tai_san_id', flat=True)
    TaiSan.objects.filter(id__in=tai_san_ids).update(trang_thai=TaiSan.TrangThai.DA_THANH_LY)

    return bien_ban
