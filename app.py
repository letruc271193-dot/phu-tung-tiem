"""Web quản lý phụ tùng cho tiệm sửa xe.

Mỗi hàm có @app.route là một trang (hoặc một nút bấm gửi về).
Dữ liệu lấy qua các hàm trong db.py, giao diện nằm trong thư mục templates/.
"""
import hmac
import os
import re
import time
from datetime import timedelta
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, session, url_for

import db

app = Flask(__name__)

# Ba giá trị bí mật này đặt trong biến môi trường trên Render, không ghi vào code
app.secret_key = os.environ["SECRET_KEY"]          # dùng để ký cookie đăng nhập
# Chưa đặt thì để trống: web vẫn chạy nhưng không ai đăng nhập được
MAT_KHAU_TIEM = os.environ.get("SHOP_PASSWORD", "")  # mật khẩu chung cho ba mẹ
PIN_CUA_BA = os.environ.get("DAD_PIN", "")           # PIN để xem giá nhập và sửa hàng

app.config.update(
    PERMANENT_SESSION_LIFETIME=timedelta(days=60),  # đăng nhập một lần, nhớ 60 ngày
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("RENDER") is not None,  # trên Render: chỉ gửi cookie qua https
)


# Lúc khởi động: ghi ra Logs của Render xem đã nối được database chưa
try:
    db.kiem_tra()
    print("Database: ket noi OK", flush=True)
except Exception as loi:
    print(f"Database: CHUA ket noi duoc - {type(loi).__name__}: {str(loi)[:200]}", flush=True)


# ---------- Hàm phụ ----------

@app.template_filter("vnd")
def vnd(so):
    """50000 -> '50.000 đ'"""
    return f"{so:,}".replace(",", ".") + " đ"


def so_nguyen(chu, mac_dinh=0, toi_da=1_000_000_000):
    """Đọc số từ ô nhập: '50.000', '50000' hay '50.000 đ' đều thành 50000. Để trống thì lấy mac_dinh.
    Gõ kiểu khác ('50k', '-5', số quá lớn) thì báo ValueError, không tự đoán."""
    chu = re.sub(r"\s*(đ|vnd|vnđ)$", "", (chu or "").strip().lower())
    if not chu:
        return mac_dinh
    if not re.fullmatch(r"[0-9]{1,12}|[0-9]{1,3}([., ][0-9]{3}){1,3}", chu):
        raise ValueError(chu)
    so = int(re.sub(r"[^0-9]", "", chu))
    if so > toi_da:
        raise ValueError(chu)
    return so


SO_LUONG_TOI_DA = 1_000_000
NHAC_GO_SO = "chỉ gõ số, vd 50000 hoặc 50.000"


def dung_mat_khau(nhap, that):
    if not that:  # chưa đặt mật khẩu trên Render thì từ chối hết
        return False
    # compare_digest: so sánh an toàn, không để lộ độ dài khớp
    return hmac.compare_digest(nhap.encode(), that.encode())


def can_dang_nhap(ham):
    """Gắn lên trang nào thì trang đó phải đăng nhập mới vào được."""
    @wraps(ham)
    def boc(*args, **kwargs):
        if not session.get("da_vao"):
            return redirect(url_for("dang_nhap"))
        return ham(*args, **kwargs)
    return boc


def can_ba(ham):
    """Trang chỉ dành cho ba (đã nhập PIN)."""
    @wraps(ham)
    def boc(*args, **kwargs):
        if not session.get("da_vao"):
            return redirect(url_for("dang_nhap"))
        if not session.get("la_ba"):
            return redirect(url_for("quan_ly"))
        return ham(*args, **kwargs)
    return boc


def doc_form_mon():
    """Lấy dữ liệu món hàng từ form thêm/sửa. Trả về (món, câu báo lỗi hoặc None)."""
    f = request.form
    mon = {
        "ten": f.get("ten", "").strip(),
        "ten_khac": f.get("ten_khac", "").strip(),
        "xe": f.get("xe", "").strip(),
        "vi_tri": f.get("vi_tri", "").strip(),
        "ghi_chu": f.get("ghi_chu", "").strip(),
    }
    loi = None if mon["ten"] else "Cần có tên món."
    for o, ten_o, toi_da in [("gia_ban", "Giá bán", 1_000_000_000), ("gia_nhap", "Giá nhập", 1_000_000_000),
                             ("ton_kho", "Số lượng", SO_LUONG_TOI_DA), ("muc_toi_thieu", "Mức tối thiểu", SO_LUONG_TOI_DA)]:
        try:
            mon[o] = so_nguyen(f.get(o), toi_da=toi_da)
        except ValueError:
            mon[o] = f.get(o)  # giữ nguyên chữ đã gõ để ba sửa lại
            loi = loi or f"{ten_o} chưa đúng: {NHAC_GO_SO}."
    return mon, loi


@app.after_request
def an_khoi_google(tra_loi):
    """Web nội bộ: dặn Google và các trang tìm kiếm đừng đưa web này vào kết quả."""
    tra_loi.headers["X-Robots-Tag"] = "noindex, nofollow"
    return tra_loi


# ---------- Kiểm tra sức khỏe ----------

@app.route("/suc-khoe")
def suc_khoe():
    """Render và mình dùng trang này để xem web có nối được database không.
    Không cần đăng nhập, không hiện dữ liệu gì."""
    try:
        db.kiem_tra()
        ket_noi_db = "ok"
    except Exception:
        ket_noi_db = "loi"
    thieu = [ten for ten, gia_tri in [("SHOP_PASSWORD", MAT_KHAU_TIEM), ("DAD_PIN", PIN_CUA_BA)] if not gia_tri]
    return {"database": ket_noi_db, "chua_dat": thieu}, (200 if ket_noi_db == "ok" else 500)


# ---------- Đăng nhập ----------

@app.route("/dang-nhap", methods=["GET", "POST"])
def dang_nhap():
    if request.method == "POST":
        if dung_mat_khau(request.form.get("mat_khau", ""), MAT_KHAU_TIEM):
            session.permanent = True
            session["da_vao"] = True
            return redirect(url_for("tra_gia"))
        time.sleep(1)  # chậm lại một chút để khó đoán mò mật khẩu
        if not MAT_KHAU_TIEM:
            flash("Web chưa được đặt mật khẩu. Nhờ người cài đặt nhập SHOP_PASSWORD trên Render.", "loi")
        else:
            flash("Sai mật khẩu, thử lại nhé.", "loi")
    return render_template("dang_nhap.html")


@app.route("/dang-xuat")
def dang_xuat():
    session.clear()
    return redirect(url_for("dang_nhap"))


# ---------- Tra giá và bán ----------

@app.route("/")
@can_dang_nhap
def tra_gia():
    tu_khoa = request.args.get("q", "").strip()
    return render_template("tra_gia.html", ds=db.tim_phu_tung(tu_khoa), tu_khoa=tu_khoa)


@app.route("/gioi-thieu")
@can_dang_nhap
def gioi_thieu():
    return render_template("trang_chu.html")


@app.route("/ban/<int:part_id>", methods=["POST"])
@can_dang_nhap
def ban(part_id):
    ve_trang_cu = redirect(url_for("tra_gia", q=request.form.get("q", "")))
    try:
        so_luong = so_nguyen(request.form.get("so_luong"), mac_dinh=1, toi_da=SO_LUONG_TOI_DA)
    except ValueError:
        so_luong = 0
    if so_luong < 1:
        flash("Số lượng bán chưa đúng, chưa bán gì cả.", "loi")
        return ve_trang_cu
    thanh_cong, mon = db.ban(part_id, so_luong)
    if mon is None:
        flash("Không tìm thấy món này.", "loi")
    elif mon["an"]:
        flash(f"{mon['ten']} đã ngưng bán.", "loi")
    elif thanh_cong:
        flash(f"Đã bán {so_luong} {mon['ten']}, thu {vnd(so_luong * mon['gia_ban'])}. "
              f"Còn {mon['ton_kho']}.", "ok")
    else:
        flash(f"Kho chỉ còn {mon['ton_kho']} {mon['ten']}, chưa bán được. "
              f"Nếu thực tế còn hàng, nhờ ba sửa lại số lượng.", "loi")
    return ve_trang_cu


@app.route("/hom-nay")
@can_dang_nhap
def hom_nay():
    ds = db.ban_hom_nay()
    tong_tien = sum(s["so_luong"] * s["gia_ban"] for s in ds)
    tien_loi = sum(s["so_luong"] * (s["gia_ban"] - s["gia_nhap"]) for s in ds)
    return render_template("hom_nay.html", ds=ds, tong_tien=tong_tien, tien_loi=tien_loi)


@app.route("/huy-ban/<int:sale_id>", methods=["POST"])
@can_dang_nhap
def huy_ban(sale_id):
    sale = db.huy_ban(sale_id)
    if sale:
        flash(f"Đã hủy, trả lại {sale['so_luong']} món vào kho.", "ok")
    return redirect(url_for("hom_nay"))


@app.route("/can-nhap")
@can_dang_nhap
def can_nhap():
    return render_template("can_nhap.html", ds=db.can_nhap())


# ---------- Quản lý (chỉ ba) ----------

@app.route("/quan-ly", methods=["GET", "POST"])
@can_dang_nhap
def quan_ly():
    if request.method == "POST":  # ba nhập PIN
        if dung_mat_khau(request.form.get("pin", ""), PIN_CUA_BA):
            session["la_ba"] = True
        else:
            time.sleep(1)
            flash("Sai PIN.", "loi")
        return redirect(url_for("quan_ly"))
    if not session.get("la_ba"):
        return render_template("nhap_pin.html")
    return render_template("quan_ly.html", ds=db.tim_phu_tung())


@app.route("/thoat-ba")
def thoat_ba():
    session.pop("la_ba", None)
    return redirect(url_for("tra_gia"))


@app.route("/mon/moi", methods=["GET", "POST"])
@can_ba
def them_mon():
    if request.method == "POST":
        mon, loi = doc_form_mon()
        if loi:
            flash(loi, "loi")
            return render_template("sua_mon.html", mon=mon, moi=True)
        db.them_mon(mon)
        flash(f"Đã thêm {mon['ten']}.", "ok")
        return redirect(url_for("quan_ly"))
    trong = {"ten": "", "ten_khac": "", "xe": "", "gia_ban": 0, "gia_nhap": 0,
             "ton_kho": 0, "muc_toi_thieu": 1, "vi_tri": "", "ghi_chu": ""}
    return render_template("sua_mon.html", mon=trong, moi=True)


@app.route("/mon/<int:part_id>", methods=["GET", "POST"])
@can_ba
def sua_mon(part_id):
    mon_cu = db.lay_mon(part_id)
    if mon_cu is None:
        return redirect(url_for("quan_ly"))
    if request.method == "POST":
        mon, loi = doc_form_mon()
        kho_luc_mo = request.form.get("kho_luc_mo", "")
        if loi:
            flash(loi, "loi")
            return render_template("sua_mon.html", mon={**mon, "id": part_id}, moi=False, kho_luc_mo=kho_luc_mo)
        # Ba không đụng vào ô số lượng thì giữ số trong kho, vì có thể mẹ vừa bán lúc ba đang sửa
        db.sua_mon(part_id, mon, doi_kho=str(mon["ton_kho"]) != kho_luc_mo)
        flash(f"Đã lưu {mon['ten']}.", "ok")
        return redirect(url_for("quan_ly"))
    return render_template("sua_mon.html", mon=mon_cu, moi=False)


@app.route("/mon/<int:part_id>/xoa", methods=["POST"])
@can_ba
def xoa_mon(part_id):
    mon = db.lay_mon(part_id)
    if mon:
        kq = db.xoa_mon(part_id)
        if kq == "xoa":
            flash(f"Đã xóa {mon['ten']}.", "ok")
        else:
            flash(f"{mon['ten']} đã có lịch sử bán nên mình ẩn đi thay vì xóa.", "ok")
    return redirect(url_for("quan_ly"))


@app.route("/mon/<int:part_id>/nhap", methods=["GET", "POST"])
@can_ba
def nhap_hang(part_id):
    mon = db.lay_mon(part_id)
    if mon is None:
        return redirect(url_for("quan_ly"))
    if request.method == "POST":
        try:
            so_luong = so_nguyen(request.form.get("so_luong"), toi_da=SO_LUONG_TOI_DA)
            gia_nhap = so_nguyen(request.form.get("gia_nhap"), mac_dinh=mon["gia_nhap"])
        except ValueError:
            flash(f"Số chưa đúng: {NHAC_GO_SO}.", "loi")
            return render_template("nhap_hang.html", mon=mon)
        if so_luong < 1:
            flash("Số lượng nhập phải từ 1 trở lên.", "loi")
        else:
            db.nhap_hang(part_id, so_luong, gia_nhap)
            flash(f"Đã nhập thêm {so_luong} {mon['ten']}.", "ok")
            return redirect(url_for("quan_ly"))
    return render_template("nhap_hang.html", mon=mon)


if __name__ == "__main__":
    app.run(debug=True)
