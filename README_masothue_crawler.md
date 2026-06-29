# MaSoThue Public HTML Crawler

Tool nay chi doc cac trang HTML cong khai cua `masothue.com`:

- Danh sach: `https://masothue.com/tra-cuu-ma-so-thue-doanh-nghiep-moi-thanh-lap/`
- Phan trang: `?page=2`, `?page=3`, ...
- Chi tiet: `https://masothue.com/{ma-so-thue}-{slug}`

Tool khong goi `/Ajax/*`, khong bypass captcha/chong bot, khong dang nhap. So dien thoai chi duoc lay neu dang hien san trong HTML cong khai.

## Cai dat

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-masothue.txt
```

Neu dang dung Git Bash:

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements-masothue.txt
```

Hoac khong can activate:

```bash
.venv/Scripts/python.exe -m pip install -r requirements-masothue.txt
```

## Chay thu khong ghi file

```powershell
python .\masothue_crawler.py --pages 1 --dry-run --delay-min 3 --delay-max 8 --contact-email compliance@example.com
```

## Ghi CSV

Chi chay sau khi co phe duyet phap ly/quyen su dung du lieu cho muc dich cua don vi.

```powershell
python .\masothue_crawler.py `
  --pages 1 `
  --fetch-details `
  --output data\masothue_companies.csv `
  --contact-email compliance@example.com `
  --i-have-permission
```

CSV co khoa chong trung theo `ma_so_thue`; khi chay lai, tool doc CSV cu va bo qua MST da co.
Tool khong ghi noi vao CSV co schema cu/khac cot; hay chon mot ten `--output`
moi neu gap thong bao `CSV schema mismatch`.

## Crawl Ha Noi va Hai Phong

Mot lenh crawler binh thuong chi chay **1 chu ky** roi dung. Moi lan chay lai,
tool doc CSV cu va bo qua MST da co truoc khi mo trang chi tiet.

```powershell
python .\masothue_crawler.py `
  --hanoi-haiphong `
  --pages 1 `
  --fetch-details `
  --delay-min 3 `
  --delay-max 8 `
  --output data\masothue_hanoi_haiphong.csv `
  --i-have-permission
```

## Quet tat ca dia ban Ha Noi va Hai Phong

`--discover-areas` tu doc sidebar cong khai cua 2 trang thanh pho. Tai thoi diem
kiem tra, website co 160 link dia ban Ha Noi va 130 link dia ban Hai Phong.
Danh sach nay duoc doc lai moi chu ky, khong hard-code trong source.

Lenh theo doi du lieu moi hang ngay:

```powershell
python .\masothue_crawler.py `
  --hanoi-haiphong `
  --discover-areas `
  --pages 5 `
  --area-pages 1 `
  --fetch-details `
  --include-related `
  --stop-when-page-known `
  --watch-minutes 1440 `
  --output data\masothue_hanoi_haiphong_daily.csv `
  --log-file logs\masothue_daily.log `
  --i-have-permission
```

- `--pages 5`: doc 5 trang moi nhat cua moi thanh pho.
- `--area-pages 1`: doc trang moi nhat cua moi quan/huyen/phuong/xa.
- `--include-related`: lay them dung 1 tang cac cong ty trong khoi cung dia
  ban/cung tinh tren trang chi tiet.
- Khoi "cong ty moi cap nhat" toan quoc tren trang chi tiet bi bo qua.
- `--stop-when-page-known`: khi ca trang da co trong CSV thi khong doc sau hon.
- `--watch-minutes 1440`: cho 24 gio roi chay chu ky tiep theo.
- Nhan `Ctrl+C` de dung.
- Lock `data\masothue_crawler.lock` ngan 2 tien trinh crawler chay cung luc.

Lan dau co the chay lau vi phai khoi tao du lieu cua tat ca dia ban. Cac chu ky
sau chi mo chi tiet cho MST chua co. De chay thu 2 dia ban dau tien:

```powershell
python .\masothue_crawler.py `
  --hanoi-haiphong `
  --discover-areas `
  --max-area-sources 2 `
  --pages 1 `
  --area-pages 1 `
  --fetch-details `
  --include-related `
  --dry-run
```

Voi Git Bash, co the chay truc tiep ma khong activate:

```bash
.venv/Scripts/python.exe masothue_crawler.py \
  --hanoi-haiphong \
  --discover-areas \
  --pages 5 \
  --area-pages 1 \
  --fetch-details \
  --include-related \
  --stop-when-page-known \
  --watch-minutes 1440 \
  --output data/masothue_hanoi_haiphong_daily.csv \
  --log-file logs/masothue_daily.log \
  --i-have-permission
```

## Chay moi ngay bang Windows

File `run_masothue_daily.bat` chay mot chu ky va thoat. Co the them file nay vao
Windows Task Scheduler, chon trigger `Daily`, vi du 07:00. Cach nay tu khoi dong
lai theo lich sau khi may reboot; khong can giu terminal mo nhu che do
`--watch-minutes`.

Du lieu duoc noi them vao:

```text
data\masothue_hanoi_haiphong_daily.csv
```

Log nam tai:

```text
logs\masothue_daily.log
```

Khong nen chay dong thoi file `.bat` va mot tien trinh `--watch-minutes` cung
ghi vao mot CSV.

Tuong duong voi viec truyen ro 2 URL:

```powershell
python .\masothue_crawler.py `
  --source-url https://masothue.com/tra-cuu-ma-so-thue-theo-tinh/ha-noi-7 `
  --source-url https://masothue.com/tra-cuu-ma-so-thue-theo-tinh/hai-phong-99 `
  --pages 1 `
  --fetch-details `
  --output data\masothue_hanoi_haiphong.csv `
  --i-have-permission
```

## Ghi MySQL tuy chon

Neu dung MySQL, cai them connector:

```powershell
python -m pip install -r requirements-masothue-mysql.txt
```

```powershell
python .\masothue_crawler.py `
  --pages 1 `
  --fetch-details `
  --mysql-dsn "mysql://user:password@localhost:3306/sales_data" `
  --mysql-table masothue_companies `
  --contact-email compliance@example.com `
  --i-have-permission
```

Bang MySQL dung `ma_so_thue` lam primary key va `ON DUPLICATE KEY UPDATE` de tranh trung.

## Truong du lieu

- `ma_so_thue`
- `ten_doanh_nghiep`
- `dia_chi_thue`
- `dia_chi`
- `tinh_trang`
- `ten_quoc_te`
- `ten_viet_tat`
- `nguoi_dai_dien`
- `dien_thoai`
- `ngay_hoat_dong`
- `quan_ly_boi`
- `loai_hinh`
- `nganh_nghe_chinh`
- `link_chi_tiet`
- `cap_nhat_lan_cuoi`
- `raw_fields_json`
- `source_url`
- `source_page`
- `crawled_at`

## Luu y tuan thu

Dieu khoan cua MaSoThue noi viec dung du lieu cho muc dich thuong mai can duoc chap thuan bang van ban, va han che robot/spider thu thap de tai su dung khi chua co phep. Voi muc dich sales ngan hang, nen xin phep nguon du lieu hoac dung nguon du lieu chinh thuc/co hop dong, dong thoi kiem tra co so phap ly xu ly du lieu ca nhan voi ten nguoi dai dien.
