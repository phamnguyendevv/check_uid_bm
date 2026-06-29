# Check UID in BM

Cong cu nho de xu ly danh sach UID tu file text. Du an hien co script Python chinh va mot script PowerShell tien loi cho Windows.

## Cau truc du an

| File | Vai tro |
| --- | --- |
| `filter_uids.py` | Script Python chinh, ho tro loc UID theo so thu tu va dem so UID tren moi dong. |
| `uid_gui.py` | Giao dien Python de nhap du lieu truc tiep, chon che do va xem ket qua. |
| `open_uid_app.bat` | File mo giao dien bang double-click tren Windows. |
| `filter-uids.ps1` | Script PowerShell, ho tro loc UID theo so thu tu. |
| `input.txt` | File du lieu dau vao mac dinh. |
| `output.txt` | File ket qua dau ra mac dinh. |

## Yeu cau

- Python 3.10 tro len de chay `filter_uids.py`.
- PowerShell neu muon chay `filter-uids.ps1` tren Windows.

## Cach hoat dong

`filter_uids.py` co cac cach xu ly chinh. Khi chay khong truyen tham so dac biet, script se tu nhan dang dinh dang trong `input.txt`:

- Neu co dong dang `UID so_thu_tu`, script chay che do loc UID theo so thu tu.
- Neu khong co dong `UID so_thu_tu` nhung co dong chua dau `|`, script chay che do dem UID tren moi dong.

Nhung cach xu ly dang co la:

1. Loc UID tu cac dong co dinh dang:

```text
UID so_thu_tu
```

Vi du:

```text
61577510374526 1
61577519674973 2
61575477980100 3
```

Script se lay phan UID o cot dau tien. Neu co truyen khoang `--from-index` va `--to-index`, script chi lay cac UID co `so_thu_tu` nam trong khoang do. Cac dong khong dung dinh dang `UID so_thu_tu` se bi bo qua.

2. Dem UID tren moi dong khi cac UID duoc ngan cach bang dau `|`:

```text
61577500350605|61589617220775|61589409959738
61579523057440|61584385704341
```

Khi chay voi `--count-lines`, script se:

- Tach UID tren tung dong theo dau `|`.
- Lay UID dau tien cua moi dong.
- Dem tong so UID tren dong do.
- Sap xep ket qua theo so luong tang dan.
- Ghi ra dinh dang `UID_dau_tien - so_luong`.

3. Loai bo cac so trung voi danh sach nhap tren giao dien:

```text
Du lieu input:
111
222
333
444

So can loai tren giao dien:
222
444

Ket qua:
111
333
```

Che do nay doc tat ca day so trong khung `Du lieu input`, chap nhan so cach nhau bang xuong dong, dau cach, dau phay hoac dau `|`, sau do xoa nhung so trung voi danh sach ban dan tren giao dien.

4. Loc user BM:

```text
Du lieu input:
61590767113790    1402334665277611
61590767113790    1283157803906070
61590794982434    1508953804577310
61590794982434    1283157803906070
61591170746089    2147522509505666

BM can loc:
1283157803906070

Ket qua:
2
--------
61590767113790
61590794982434
```

Che do nay doc du lieu 2 cot. Cot dau tien la user, cot thu hai la BM. Khi nhap BM ID can loc, app se tra ve:

- Dong dau tien: so user khac nhau o cot dau tien dang co BM ID do o cot thu hai.
- Dong `--------`.
- Danh sach user o cot dau tien co BM ID da nhap.

## Cach dung Python

Mo giao dien:

Double-click file:

```text
open_uid_app.bat
```

Hoac chay bang lenh:

```powershell
python .\uid_gui.py
```

Trong Git Bash:

```bash
python ./uid_gui.py
```

Trong giao dien, dan du lieu goc vao khung `Du lieu input`, chon che do xu ly roi bam `Chay`. Ket qua se hien trong khung `Ket qua`; co the bam `Copy ket qua` de copy ra clipboard.

Neu muon thong ke user theo BM:

1. Chon che do `Loc user BM`.
2. Dan du lieu 2 cot vao khung `Du lieu input`.
3. Dan BM ID can loc vao khung `So can loai bo / BM can loc`.
4. Bam `Chay`.
5. Khung `Ket qua` se hien so user trung BM, dong `--------`, roi den danh sach user co BM da nhap.

Neu muon xoa mot danh sach so khoi input:

1. Chon che do `Loai so da nhap`.
2. Dan day so goc vao khung `Du lieu input`.
3. Dan cac so can xoa vao khung `Danh sach so can loai bo`.
4. Bam `Chay`.
5. Khung `Ket qua` se chi con cac so trong input khong trung voi danh sach da nhap.

Chay voi file mac dinh `input.txt` va ghi ket qua vao `output.txt`:

```powershell
python .\filter_uids.py
```

Lenh tren se tu nhan dang dinh dang input. Voi `input.txt` hien tai cua du an, script se tu chay che do dem UID tren moi dong.

Neu dang dung Git Bash / MINGW64, dung dau `/` thay vi `\`:

```bash
python ./filter_uids.py
```

Chi dinh file input va output:

```powershell
python .\filter_uids.py -i .\input.txt -o .\output.txt
```

Trong Git Bash:

```bash
python ./filter_uids.py -i ./input.txt -o ./output.txt
```

Loc UID co so thu tu tu 10 den 50:

```powershell
python .\filter_uids.py -i .\input.txt -o .\output.txt --from-index 10 --to-index 50
```

Trong Git Bash:

```bash
python ./filter_uids.py -i ./input.txt -o ./output.txt --from-index 10 --to-index 50
```

Thu tu khoang co the dao nguoc, vi du lenh sau van loc tu 10 den 50:

```powershell
python .\filter_uids.py --from-index 50 --to-index 10
```

Dem so UID tren moi dong ngan cach bang dau `|`:

```powershell
python .\filter_uids.py -i .\input.txt -o .\output.txt --count-lines
```

Trong Git Bash:

```bash
python ./filter_uids.py -i ./input.txt -o ./output.txt --count-lines
```

Xem tro giup:

```powershell
python .\filter_uids.py --help
```

Trong Git Bash:

```bash
python ./filter_uids.py --help
```

## Cach dung PowerShell

Script PowerShell chi ho tro che do loc cac dong co dinh dang `UID so_thu_tu`.

Chay voi file mac dinh:

```powershell
.\filter-uids.ps1
```

Chi dinh file input va output:

```powershell
.\filter-uids.ps1 -InputFile .\input.txt -OutputFile .\output.txt
```

Loc theo khoang so thu tu:

```powershell
.\filter-uids.ps1 -InputFile .\input.txt -OutputFile .\output.txt -From 10 -To 50
```

Neu PowerShell chan chay script do execution policy, co the chay bang:

```powershell
powershell -ExecutionPolicy Bypass -File .\filter-uids.ps1 -InputFile .\input.txt -OutputFile .\output.txt
```

## Dau ra

Ket qua duoc ghi vao file output da chi dinh, mac dinh la `output.txt`. Dong thoi script cung in ket qua ra man hinh.

Vi du ket qua cua che do `--count-lines`:

```text
61589453940022 - 1
61589362894100 - 1
61589215030229 - 101
```

## Luu y

- Neu truyen `--from-index` hoac `--to-index`, Python se chay che do loc cac dong khop mau `UID so_thu_tu`.
- `--count-lines` phu hop voi du lieu gom nhieu UID tren mot dong, ngan cach bang dau `|`.
- Khi khong truyen tham so loc, Python se tu nhan dang che do phu hop voi input.
- `filter-uids.ps1` khong co tinh nang dem UID theo dong; dung Python voi `--count-lines` neu can tinh nang nay.
