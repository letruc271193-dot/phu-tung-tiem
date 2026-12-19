-- Cấu trúc cơ sở dữ liệu cho web quản lý phụ tùng.
-- Chạy file này một lần trên Supabase (SQL Editor) để tạo 3 bảng.

-- Bảng 1: danh sách phụ tùng đang bán
create table if not exists parts (
    id            bigint generated always as identity primary key,
    ten           text    not null,              -- tên phụ tùng, vd "Bugi NGK"
    ten_khac      text    not null default '',   -- tên gọi khác, vd "bu gi"
    xe            text    not null default '',   -- xe dùng được, vd "Wave, Dream"
    gia_ban       integer not null default 0,    -- giá bán (đồng)
    gia_nhap      integer not null default 0,    -- giá nhập (đồng), chỉ ba xem được
    ton_kho       integer not null default 0,    -- số lượng đang có
    muc_toi_thieu integer not null default 0,    -- còn bằng hoặc ít hơn số này thì vào "Cần nhập"
    vi_tri        text    not null default '',   -- để ở đâu, vd "Kệ A1"
    ghi_chu       text    not null default '',
    tim_kiem      text    not null default '',   -- chữ không dấu để tìm nhanh (code tự điền)
    an            boolean not null default false,-- true = ẩn món (ngưng bán)
    tao_luc       timestamptz not null default now()
);

-- Bảng 2: mỗi lần bán là một dòng
create table if not exists sales (
    id        bigint generated always as identity primary key,
    part_id   bigint  not null references parts(id) on delete restrict,
    so_luong  integer not null check (so_luong > 0),
    gia_ban   integer not null,   -- giá bán lúc bán (để đổi giá sau này không làm sai số cũ)
    gia_nhap  integer not null,   -- giá nhập lúc bán (để tính lời)
    thoi_gian timestamptz not null default now()
);

-- Bảng 3: mỗi lần nhập thêm hàng là một dòng
create table if not exists restocks (
    id        bigint generated always as identity primary key,
    part_id   bigint  not null references parts(id) on delete restrict,
    so_luong  integer not null check (so_luong > 0),
    gia_nhap  integer not null,
    thoi_gian timestamptz not null default now()
);

create index if not exists sales_thoi_gian_idx on sales (thoi_gian);
create index if not exists sales_part_id_idx on sales (part_id);
create index if not exists restocks_part_id_idx on restocks (part_id);

-- Bảo mật: Supabase tự mở các bảng ra API công khai.
-- Bật RLS mà không thêm quy tắc nào = khóa API đó lại.
-- Web của mình kết nối thẳng vào database nên vẫn đọc ghi bình thường.
alter table parts    enable row level security;
alter table sales    enable row level security;
alter table restocks enable row level security;
