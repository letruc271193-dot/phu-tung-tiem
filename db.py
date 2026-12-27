"""Mọi thứ liên quan tới cơ sở dữ liệu nằm ở file này.

app.py chỉ gọi các hàm ở đây, không viết SQL trực tiếp.
Mỗi hàm mở kết nối, chạy câu lệnh SQL, rồi đóng kết nối.
"""
import os
import unicodedata

import psycopg
from psycopg.rows import dict_row

# Chuỗi kết nối lấy từ biến môi trường (đặt trên Render, không ghi vào code)
DATABASE_URL = os.environ.get("DATABASE_URL", "")

GIO_VN = "Asia/Ho_Chi_Minh"


def ket_noi():
    # dict_row: mỗi dòng trả về là dict, vd mon["ten"]
    # prepare_threshold=None: cần khi dùng "connection pooler" của Supabase
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, prepare_threshold=None)


def bo_dau(chu):
    """'Bố thắng' -> 'bo thang', để gõ không dấu vẫn tìm ra."""
    chu = chu.lower().replace("đ", "d")
    chu = unicodedata.normalize("NFD", chu)
    return "".join(c for c in chu if unicodedata.category(c) != "Mn")


def kiem_tra():
    """Chạy một câu SQL đơn giản để xem có kết nối được không."""
    with ket_noi() as conn:
        conn.execute("select 1")


# ---------- Phụ tùng ----------

def tim_phu_tung(tu_khoa=""):
    """Tìm theo tên, tên gọi khác hoặc loại xe. Không có từ khóa thì trả về tất cả."""
    sql = "select * from parts where not an"
    tham_so = []
    for tu in bo_dau(tu_khoa).split():      # mỗi chữ gõ vào đều phải khớp
        sql += " and tim_kiem like %s"
        tu = tu.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")  # % và _ là ký tự đặc biệt của like
        tham_so.append(f"%{tu}%")
    sql += " order by ten"
    with ket_noi() as conn:
        return conn.execute(sql, tham_so).fetchall()


def lay_mon(part_id):
    with ket_noi() as conn:
        return conn.execute("select * from parts where id = %s", [part_id]).fetchone()


def _chu_tim_kiem(mon):
    return bo_dau(f"{mon['ten']} {mon['ten_khac']} {mon['xe']}")


def them_mon(mon):
    with ket_noi() as conn:
        conn.execute(
            """insert into parts (ten, ten_khac, xe, gia_ban, gia_nhap, ton_kho,
                                  muc_toi_thieu, vi_tri, ghi_chu, tim_kiem)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            [mon["ten"], mon["ten_khac"], mon["xe"], mon["gia_ban"], mon["gia_nhap"],
             mon["ton_kho"], mon["muc_toi_thieu"], mon["vi_tri"], mon["ghi_chu"],
             _chu_tim_kiem(mon)],
        )


def sua_mon(part_id, mon, doi_kho=True):
    """doi_kho=False: giữ nguyên số đang có trong kho."""
    with ket_noi() as conn:
        conn.execute(
            """update parts set ten=%s, ten_khac=%s, xe=%s, gia_ban=%s, gia_nhap=%s,
                      ton_kho=case when %s then %s else ton_kho end,
                      muc_toi_thieu=%s, vi_tri=%s, ghi_chu=%s, tim_kiem=%s
               where id=%s""",
            [mon["ten"], mon["ten_khac"], mon["xe"], mon["gia_ban"], mon["gia_nhap"],
             doi_kho, mon["ton_kho"], mon["muc_toi_thieu"], mon["vi_tri"], mon["ghi_chu"],
             _chu_tim_kiem(mon), part_id],
        )


def xoa_mon(part_id):
    """Món chưa bán lần nào thì xóa hẳn. Đã có lịch sử bán thì chỉ ẩn đi.
    Trả về 'xoa' hoặc 'an' để báo cho người dùng."""
    with ket_noi() as conn:
        da_ban = conn.execute(
            "select 1 from sales where part_id=%s union select 1 from restocks where part_id=%s limit 1",
            [part_id, part_id],
        ).fetchone()
        if da_ban:
            conn.execute("update parts set an = true where id=%s", [part_id])
            return "an"
        conn.execute("delete from parts where id=%s", [part_id])
        return "xoa"


def can_nhap():
    """Món còn bằng hoặc ít hơn mức tối thiểu, món hết hẳn lên đầu."""
    with ket_noi() as conn:
        return conn.execute(
            """select * from parts
               where not an and ton_kho <= muc_toi_thieu
               order by ton_kho, ten"""
        ).fetchall()


# ---------- Bán hàng ----------

def ban(part_id, so_luong):
    """Ghi một lần bán và trừ kho. Trả về (thành công?, món sau khi bán)."""
    with ket_noi() as conn:          # "with" = nếu có lỗi thì không lưu gì cả
        mon = conn.execute(
            """update parts set ton_kho = ton_kho - %s
               where id = %s and ton_kho >= %s and not an
               returning *""",
            [so_luong, part_id, so_luong],
        ).fetchone()
        if mon is None:              # không đủ hàng, hoặc món đã ẩn
            return False, lay_mon(part_id)
        conn.execute(
            "insert into sales (part_id, so_luong, gia_ban, gia_nhap) values (%s, %s, %s, %s)",
            [part_id, so_luong, mon["gia_ban"], mon["gia_nhap"]],
        )
        return True, mon


def huy_ban(sale_id):
    """Bấm nhầm thì hủy: xóa lần bán và trả hàng lại vào kho."""
    with ket_noi() as conn:
        sale = conn.execute("delete from sales where id=%s returning *", [sale_id]).fetchone()
        if sale:
            conn.execute("update parts set ton_kho = ton_kho + %s where id=%s",
                         [sale["so_luong"], sale["part_id"]])
        return sale


def ban_hom_nay():
    with ket_noi() as conn:
        return conn.execute(
            f"""select s.*, p.ten,
                       to_char(s.thoi_gian at time zone '{GIO_VN}', 'HH24:MI') as gio
                from sales s join parts p on p.id = s.part_id
                where (s.thoi_gian at time zone '{GIO_VN}')::date
                    = (now() at time zone '{GIO_VN}')::date
                order by s.thoi_gian desc"""
        ).fetchall()


# ---------- Nhập hàng ----------

def nhap_hang(part_id, so_luong, gia_nhap):
    """Cộng thêm vào kho, ghi lịch sử nhập và cập nhật giá nhập mới."""
    with ket_noi() as conn:
        conn.execute("update parts set ton_kho = ton_kho + %s, gia_nhap = %s where id=%s",
                     [so_luong, gia_nhap, part_id])
        conn.execute("insert into restocks (part_id, so_luong, gia_nhap) values (%s, %s, %s)",
                     [part_id, so_luong, gia_nhap])
