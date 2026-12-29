// Bộ chọn địa chỉ Việt Nam 3 cấp: Tỉnh/Thành phố -> Quận/Huyện -> Phường/Xã
// Ưu tiên tải đầy đủ 63 tỉnh/thành từ provinces.open-api.vn, tự động dùng dữ liệu dự phòng nếu offline.

const VN_FALLBACK_DATA = [
  {
    code: 79,
    name: 'Thành phố Hồ Chí Minh',
    districts: [
      { code: 760, name: 'Quận 1', wards: ['Phường Bến Nghé', 'Phường Bến Thành', 'Phường Cầu Kho', 'Phường Cầu Ông Lãnh', 'Phường Cô Giang', 'Phường Đa Kao', 'Phường Nguyễn Cư Trinh', 'Phường Nguyễn Thái Bình', 'Phường Phạm Ngũ Lão', 'Phường Tân Định'] },
      { code: 770, name: 'Quận 3', wards: ['Phường 1', 'Phường 2', 'Phường 3', 'Phường 4', 'Phường 5', 'Phường 9', 'Phường 10', 'Phường 11', 'Phường 12', 'Phường 13', 'Phường 14', 'Phường Võ Thị Sáu'] },
      { code: 773, name: 'Quận 4', wards: ['Phường 1', 'Phường 2', 'Phường 3', 'Phường 4', 'Phường 6', 'Phường 8', 'Phường 9', 'Phường 10', 'Phường 13', 'Phường 14', 'Phường 15', 'Phường 16', 'Phường 18'] },
      { code: 774, name: 'Quận 5', wards: ['Phường 1', 'Phường 2', 'Phường 3', 'Phường 4', 'Phường 5', 'Phường 6', 'Phường 7', 'Phường 8', 'Phường 9', 'Phường 10', 'Phường 11', 'Phường 12', 'Phường 13', 'Phường 14'] },
      { code: 776, name: 'Quận 7', wards: ['Phường Bình Thuận', 'Phường Phú Mỹ', 'Phường Phú Thuận', 'Phường Tân Hưng', 'Phường Tân Kiểng', 'Phường Tân Phong', 'Phường Tân Phú', 'Phường Tân Quy', 'Phường Tân Thuận Đông', 'Phường Tân Thuận Tây'] },
      { code: 765, name: 'Quận Bình Thạnh', wards: ['Phường 1', 'Phường 2', 'Phường 3', 'Phường 5', 'Phường 6', 'Phường 7', 'Phường 11', 'Phường 12', 'Phường 13', 'Phường 14', 'Phường 15', 'Phường 17', 'Phường 19', 'Phường 21', 'Phường 22', 'Phường 24', 'Phường 25', 'Phường 26', 'Phường 27', 'Phường 28'] },
      { code: 764, name: 'Quận Gò Vấp', wards: ['Phường 1', 'Phường 3', 'Phường 4', 'Phường 5', 'Phường 6', 'Phường 7', 'Phường 8', 'Phường 9', 'Phường 10', 'Phường 11', 'Phường 12', 'Phường 13', 'Phường 14', 'Phường 15', 'Phường 16', 'Phường 17'] },
      { code: 769, name: 'Thành phố Thủ Đức', wards: ['Phường An Khánh', 'Phường An Lợi Đông', 'Phường An Phú', 'Phường Bình Chiểu', 'Phường Bình Thọ', 'Phường Cát Lái', 'Phường Hiệp Bình Chánh', 'Phường Hiệp Bình Phước', 'Phường Linh Chiểu', 'Phường Linh Đông', 'Phường Linh Tây', 'Phường Linh Trung', 'Phường Linh Xuân', 'Phường Thảo Điền', 'Phường Thủ Thiêm'] }
    ]
  },
  {
    code: 1,
    name: 'Thành phố Hà Nội',
    districts: [
      { code: 1, name: 'Quận Ba Đình', wards: ['Phường Cống Vị', 'Phường Điện Biên', 'Phường Đội Cấn', 'Phường Giảng Võ', 'Phường Kim Mã', 'Phường Liễu Giai', 'Phường Ngọc Hà', 'Phường Ngọc Khánh', 'Phường Nguyễn Trung Trực', 'Phường Phúc Xá', 'Phường Quán Thánh', 'Phường Thành Công', 'Phường Trúc Bạch', 'Phường Vĩnh Phúc'] },
      { code: 2, name: 'Quận Hoàn Kiếm', wards: ['Phường Chương Dương', 'Phường Cửa Đông', 'Phường Cửa Nam', 'Phường Đồng Xuân', 'Phường Hàng Bạc', 'Phường Hàng Bài', 'Phường Hàng Bồ', 'Phường Hàng Bông', 'Phường Hàng Buồm', 'Phường Hàng Đào', 'Phường Hàng Gai', 'Phường Hàng Mã', 'Phường Hàng Trống', 'Phường Lý Thái Tổ', 'Phường Phan Chu Trinh', 'Phường Phúc Tân', 'Phường Trần Hưng Đạo', 'Phường Tràng Tiền'] },
      { code: 5, name: 'Quận Cầu Giấy', wards: ['Phường Dịch Vọng', 'Phường Dịch Vọng Hậu', 'Phường Mai Dịch', 'Phường Nghĩa Đô', 'Phường Nghĩa Tân', 'Phường Quan Hoa', 'Phường Trung Hòa', 'Phường Yên Hòa'] },
      { code: 6, name: 'Quận Đống Đa', wards: ['Phường Cát Linh', 'Phường Hàng Bột', 'Phường Khâm Thiên', 'Phường Khương Thượng', 'Phường Kim Liên', 'Phường Láng Hạ', 'Phường Láng Thượng', 'Phường Nam Đồng', 'Phường Ngã Tư Sở', 'Phường Ô Chợ Dừa', 'Phường Phương Liên', 'Phường Phương Mai', 'Phường Quang Trung', 'Phường Quốc Tử Giám', 'Phường Thịnh Quang', 'Phường Thổ Quan', 'Phường Trung Liệt', 'Phường Trung Phụng', 'Phường Trung Tự', 'Phường Văn Chương', 'Phường Văn Miếu'] }
    ]
  },
  {
    code: 48,
    name: 'Thành phố Đà Nẵng',
    districts: [
      { code: 492, name: 'Quận Hải Châu', wards: ['Phường Bình Hiên', 'Phường Bình Thuận', 'Phường Hải Châu I', 'Phường Hải Châu II', 'Phường Hòa Cường Bắc', 'Phường Hòa Cường Nam', 'Phường Hòa Thuận Đông', 'Phường Hòa Thuận Tây', 'Phường Nam Dương', 'Phường Phước Ninh', 'Phường Thạch Thang', 'Phường Thanh Bình', 'Phường Thuận Phước'] },
      { code: 493, name: 'Quận Sơn Trà', wards: ['Phường An Hải Bắc', 'Phường An Hải Đông', 'Phường An Hải Tây', 'Phường Mân Thái', 'Phường Nại Hiên Đông', 'Phường Phước Mỹ', 'Phường Thọ Quang'] }
    ]
  },
  {
    code: 92,
    name: 'Thành phố Cần Thơ',
    districts: [
      { code: 916, name: 'Quận Ninh Kiều', wards: ['Phường An Bình', 'Phường An Cư', 'Phường An Hòa', 'Phường An Khánh', 'Phường An Nghiệp', 'Phường An Phú', 'Phường Cái Khế', 'Phường Hưng Lợi', 'Phường Tân An', 'Phường Thới Bình', 'Phường Xuân Khánh'] },
      { code: 917, name: 'Quận Ô Môn', wards: ['Phường Châu Văn Liêm', 'Phường Long Hưng', 'Phường Phước Thới', 'Phường Thới An', 'Phường Thới Hòa', 'Phường Thới Long', 'Phường Trường Lạc'] },
      { code: 918, name: 'Quận Bình Thủy', wards: ['Phường An Thới', 'Phường Bình Thủy', 'Phường Bùi Hữu Nghĩa', 'Phường Long Hòa', 'Phường Long Tuyền', 'Phường Thới An Đông', 'Phường Trà An', 'Phường Trà Nóc'] },
      { code: 919, name: 'Quận Cái Răng', wards: ['Phường Ba Láng', 'Phường Hưng Phú', 'Phường Hưng Thạnh', 'Phường Lê Bình', 'Phường Phú Thứ', 'Phường Tân Phú', 'Phường Thường Thạnh'] },
      { code: 923, name: 'Quận Thốt Nốt', wards: ['Phường Tân Hưng', 'Phường Tân Lộc', 'Phường Thạnh Hòa', 'Phường Thốt Nốt', 'Phường Thuận An', 'Phường Thuận Hưng', 'Phường Trung Kiên', 'Phường Trung Nhứt'] },
      { code: 924, name: 'Huyện Vĩnh Thạnh', wards: ['Thị trấn Thạnh An', 'Thị trấn Vĩnh Thạnh', 'Xã Thạnh Mỹ', 'Xã Thạnh Quới', 'Xã Vĩnh Trinh'] },
      { code: 925, name: 'Huyện Cờ Đỏ', wards: ['Thị trấn Cờ Đỏ', 'Xã Đông Hiệp', 'Xã Đông Thắng', 'Xã Thạnh Phú', 'Xã Trung Hưng'] },
      { code: 926, name: 'Huyện Phong Điền', wards: ['Thị trấn Phong Điền', 'Xã Giai Xuân', 'Xã Mỹ Khánh', 'Xã Nhơn Ái', 'Xã Tân Thới'] },
      { code: 927, name: 'Huyện Thới Lai', wards: ['Thị trấn Thới Lai', 'Xã Định Môn', 'Xã Trường Thắng', 'Xã Xuân Thắng'] }
    ]
  },
  {
    code: 74,
    name: 'Tỉnh Bình Dương',
    districts: [
      { code: 718, name: 'Thành phố Thủ Dầu Một', wards: ['Phường Chánh Mỹ', 'Phường Chánh Nghĩa', 'Phường Định Hòa', 'Phường Hiệp An', 'Phường Hiệp Thành', 'Phường Hòa Phú', 'Phường Phú Cường', 'Phường Phú Hòa', 'Phường Phú Lợi', 'Phường Phú Mỹ', 'Phường Phú Tân', 'Phường Phú Thọ', 'Phường Tân An', 'Phường Tương Bình Hiệp'] },
      { code: 724, name: 'Thành phố Dĩ An', wards: ['Phường An Bình', 'Phường Bình An', 'Phường Bình Thắng', 'Phường Dĩ An', 'Phường Đông Hòa', 'Phường Tân Bình', 'Phường Tân Đông Hiệp'] }
    ]
  },
  {
    code: 75,
    name: 'Tỉnh Đồng Nai',
    districts: [
      { code: 731, name: 'Thành phố Biên Hòa', wards: ['Phường An Bình', 'Phường An Hòa', 'Phường Bình Đa', 'Phường Bửu Hòa', 'Phường Bửu Long', 'Phường Hiệp Hòa', 'Phường Hóa An', 'Phường Hố Nai', 'Phường Long Bình', 'Phường Long Bình Tân', 'Phường Phước Tân', 'Phường Quang Vinh', 'Phường Quyết Thắng', 'Phường Tam Hiệp', 'Phường Tam Hòa', 'Phường Tân Biên', 'Phường Tân Hạnh', 'Phường Tân Hiệp', 'Phường Tân Hòa', 'Phường Tân Mai', 'Phường Tân Phong', 'Phường Tân Tiến', 'Phường Tân Vạn', 'Phường Thanh Bình', 'Phường Thống Nhất', 'Phường Trảng Dài', 'Phường Trung Dũng'] }
    ]
  }
];

async function fetchJsonWithTimeout(url, timeoutMs = 3000) {
  const controller = new AbortController();
  const id = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    return await res.json();
  } finally {
    clearTimeout(id);
  }
}

async function initVnAddressPicker({ provinceId, districtId, wardId, streetId, targetId }) {
  const selProvince = document.getElementById(provinceId);
  const selDistrict = document.getElementById(districtId);
  const selWard = document.getElementById(wardId);
  const inpStreet = document.getElementById(streetId);
  const inpTarget = document.getElementById(targetId);

  if (!selProvince || !selDistrict || !selWard || !inpStreet || !inpTarget) return;

  let usingFallback = false;
  let provinces = [];

  try {
    provinces = await fetchJsonWithTimeout('https://provinces.open-api.vn/api/p/');
  } catch (e) {
    usingFallback = true;
    provinces = VN_FALLBACK_DATA;
  }

  selProvince.innerHTML = '<option value="">-- Chọn Tỉnh / Thành phố --</option>';
  provinces.forEach(p => {
    const opt = document.createElement('option');
    opt.value = p.code;
    opt.textContent = p.name;
    selProvince.appendChild(opt);
  });

  function syncAddress() {
    const parts = [];
    if (inpStreet.value.trim()) parts.push(inpStreet.value.trim());
    if (selWard.value) parts.push(selWard.options[selWard.selectedIndex].text);
    if (selDistrict.value) parts.push(selDistrict.options[selDistrict.selectedIndex].text);
    if (selProvince.value) parts.push(selProvince.options[selProvince.selectedIndex].text);
    if (parts.length > 0) {
      inpTarget.value = parts.join(', ');
    }
  }

  selProvince.addEventListener('change', async () => {
    selDistrict.innerHTML = '<option value="">-- Chọn Quận / Huyện --</option>';
    selWard.innerHTML = '<option value="">-- Chọn Phường / Xã --</option>';
    const pCode = selProvince.value;
    if (!pCode) { syncAddress(); return; }

    let districts = [];
    if (usingFallback) {
      const pObj = VN_FALLBACK_DATA.find(x => String(x.code) === String(pCode));
      districts = pObj ? pObj.districts : [];
    } else {
      try {
        const data = await fetchJsonWithTimeout(`https://provinces.open-api.vn/api/p/${pCode}?depth=2`);
        districts = data.districts || [];
      } catch (e) {
        const pObj = VN_FALLBACK_DATA.find(x => String(x.code) === String(pCode));
        districts = pObj ? pObj.districts : [];
      }
    }

    districts.forEach(d => {
      const opt = document.createElement('option');
      opt.value = d.code;
      opt.textContent = d.name;
      selDistrict.appendChild(opt);
    });
    syncAddress();
  });

  selDistrict.addEventListener('change', async () => {
    selWard.innerHTML = '<option value="">-- Chọn Phường / Xã --</option>';
    const pCode = selProvince.value;
    const dCode = selDistrict.value;
    if (!dCode) { syncAddress(); return; }

    let wards = [];
    if (usingFallback) {
      const pObj = VN_FALLBACK_DATA.find(x => String(x.code) === String(pCode));
      const dObj = pObj ? pObj.districts.find(x => String(x.code) === String(dCode)) : null;
      wards = dObj ? dObj.wards.map((w, idx) => ({ code: idx + 1, name: w })) : [];
    } else {
      try {
        const data = await fetchJsonWithTimeout(`https://provinces.open-api.vn/api/d/${dCode}?depth=2`);
        wards = data.wards || [];
      } catch (e) {
        const pObj = VN_FALLBACK_DATA.find(x => String(x.code) === String(pCode));
        const dObj = pObj ? pObj.districts.find(x => String(x.code) === String(dCode)) : null;
        wards = dObj ? dObj.wards.map((w, idx) => ({ code: idx + 1, name: w })) : [];
      }
    }

    wards.forEach(w => {
      const opt = document.createElement('option');
      opt.value = w.name;
      opt.textContent = w.name;
      selWard.appendChild(opt);
    });
    syncAddress();
  });

  selWard.addEventListener('change', syncAddress);
  inpStreet.addEventListener('input', syncAddress);
}
