// Vài phản hồi nhỏ cho giao diện. Không có file này web vẫn bán và tra giá bình thường.

// Nút − và + ở ô số lượng, kèm thành tiền trên nút Bán khi bán từ 2 cái
for (const form of document.querySelectorAll('.dong-ban')) {
  const o = form.elements.so_luong;
  const tien = form.querySelector('.thanh-tien');
  const hien = () => {
    const n = Number(o.value) || 1;
    tien.textContent = n > 1 ? (n * form.dataset.gia).toLocaleString('vi-VN') + ' đ' : '';
  };
  form.addEventListener('click', (e) => {
    const buoc = e.target.closest('[data-buoc]');
    if (!buoc) return;
    o.value = Math.max(1, (Number(o.value) || 1) + Number(buoc.dataset.buoc));
    hien();
  });
  o.addEventListener('input', hien);
  hien();
}

// Mạng chậm mà bấm hai lần thì chỉ gửi một lần
for (const form of document.querySelectorAll('form[method=post]')) {
  form.addEventListener('submit', (e) => {
    if (e.defaultPrevented) return;      // vừa bấm "Không" ở hộp hỏi lại
    if (form.dataset.dangGui) { e.preventDefault(); return; }
    form.dataset.dangGui = '1';
  });
}
// Bấm nút quay lại của điện thoại thì cho gửi lại
addEventListener('pageshow', () => {
  for (const form of document.querySelectorAll('form[data-dang-gui]')) delete form.dataset.dangGui;
});

// Trang chủ: thanh bước sáng theo chỗ đang cuộn
const buoc = [...document.querySelectorAll('.buoc a')];
if (buoc.length) {
  const xem = new IntersectionObserver((ds) => {
    for (const d of ds) {
      if (!d.isIntersecting) continue;
      d.target.classList.add('toi');
      for (const a of buoc) {
        if (a.hash === '#' + d.target.id) a.setAttribute('aria-current', 'step');
        else a.removeAttribute('aria-current');
      }
    }
  }, { rootMargin: '-45% 0px -45% 0px' });
  document.querySelectorAll('.truyen section').forEach((s) => xem.observe(s));
}
