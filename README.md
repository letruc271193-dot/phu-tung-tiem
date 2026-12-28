# Web quản lý phụ tùng tiệm sửa xe

Web chạy trên điện thoại để ba mẹ tra giá, bán là tự trừ kho, và xem món nào cần nhập thêm.

## Cấu trúc

```
app.py          các trang web (mỗi @app.route là một trang hoặc một nút bấm)
db.py           mọi câu lệnh SQL, app.py chỉ gọi hàm ở đây
schema.sql      tạo 3 bảng: parts (phụ tùng), sales (bán), restocks (nhập hàng)
templates/      giao diện HTML (Jinja), base.html là khung chung có thanh menu dưới
                _hinh.html vẽ nhân vật Bu Gi và các biểu tượng
                trang_chu.html là trang giới thiệu /gioi-thieu (phải đăng nhập mới xem được)
static/style.css  màu sắc, cỡ chữ (đổi màu ở phần :root trên cùng)
static/app.js   nút − +, chặn bấm hai lần, thanh bước ở trang chủ
render.yaml     cấu hình để Render tự dựng web
```

Luồng một lần bán: bấm "Bán" ở `tra_gia.html` → gửi về hàm `ban()` trong `app.py`
→ gọi `db.ban()` → câu SQL trừ `ton_kho` và ghi một dòng vào `sales` → quay lại trang tra giá kèm thông báo.

## Đăng nhập

- `SHOP_PASSWORD`: mật khẩu chung, ba mẹ nhập một lần, máy nhớ 60 ngày.
- `DAD_PIN`: vào mục Quản lý, xem giá nhập, tiền lời, thêm/sửa món, nhập hàng.
- Nhập sai mật khẩu hoặc PIN 5 lần thì khóa 1 phút, sai tiếp thì khóa lâu gấp đôi, tối đa 1 tiếng.
  Máy đã đăng nhập không bị ảnh hưởng. Ai bị khóa thì có ghi trong Logs của Render.
- `SECRET_KEY`: chuỗi bí mật để ký cookie, Render tự tạo.
- `DATABASE_URL`: chuỗi kết nối Supabase (nút Connect, mục Session pooler).

Trang `/suc-khoe` cho biết web có nối được database không và còn thiếu biến nào.

Tất cả đặt trong biến môi trường, không ghi vào code.

## Chạy thử trên máy

```bash
pip install -r requirements.txt
export DATABASE_URL="postgresql://..." SECRET_KEY="abc" SHOP_PASSWORD="1234" DAD_PIN="9999"
flask --app app run --debug
```
