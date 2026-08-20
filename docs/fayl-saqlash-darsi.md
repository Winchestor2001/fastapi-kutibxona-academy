# Fayl va rasm yuklash: lokal saqlash

> Kutubxona API (`fastapi-kutibxona`) misolida.
> Bu hujjat dars materiali sifatida yozilgan: har bir mavzu avval nazariy,
> keyin loyihadagi haqiqiy kod bilan koʻrsatilgan. Oxirida savol-javob boʻlimi bor.

## Mundarija

1. [Faylni qayerda saqlash kerak](#1-faylni-qayerda-saqlash-kerak)
2. [`multipart/form-data` — fayl qanday yuboriladi](#2-multipartform-data--fayl-qanday-yuboriladi)
3. [FastAPI tomonidan: `UploadFile`](#3-fastapi-tomonidan-uploadfile)
4. [Bazadagi ustunlar va migratsiya](#4-bazadagi-ustunlar-va-migratsiya)
5. [Papka tuzilishi va nisbiy yoʻl](#5-papka-tuzilishi-va-nisbiy-yoʻl)
6. [Xavfsizlik: yuklangan faylga ishonmang](#6-xavfsizlik-yuklangan-faylga-ishonmang)
7. [Faylni diskka yozish](#7-faylni-diskka-yozish)
8. [Servis qatlami: amallar tartibi](#8-servis-qatlami-amallar-tartibi)
9. [Endpoint'lar](#9-endpointlar)
10. [Fayllarni tarqatish: `StaticFiles` va nginx](#10-fayllarni-tarqatish-staticfiles-va-nginx)
11. [URL javobda qanday paydo boʻladi](#11-url-javobda-qanday-paydo-boʻladi)
12. [Amaliyot: `curl` va Swagger UI](#12-amaliyot-curl-va-swagger-ui)
13. [Tez-tez uchraydigan xatolar](#13-tez-tez-uchraydigan-xatolar)
14. [Savol-javob](#14-savol-javob)
15. [Mashqlar](#15-mashqlar)

---

## 1. Faylni qayerda saqlash kerak

Kitobga muqova rasmi va elektron nusxa (pdf) qoʻshmoqchimiz. Birinchi savol —
bu fayllar **qayerda** yotadi?

Uchta javob bor.

### 1.1. Bazada (BLOB ustuni)

PostgreSQL'da `bytea` ustuni bor, unga faylni butunlay yozish mumkin.

Afzalligi bitta va u jiddiy: **tranzaksiya**. Fayl va yozuv birga saqlanadi,
birga oʻchadi, ular hech qachon bir-biriga mos kelmay qolmaydi.

Kamchiliklari esa koʻp:

* Baza shishadi. 10 000 kitob × 2 MB muqova = 20 GB. Endi har kungi zaxira
  nusxa (backup) shu 20 GB ni ham koʻchiradi.
* Rasmni berish uchun har safar SQL soʻrov, tarmoq va Python jarayoni kerak.
* Baza xotirasi (shared buffers) rasm baytlari bilan band boʻladi — u aslida
  indekslar uchun.

### 1.2. Diskda (bizning tanlovimiz)

Fayl serverning diskiga yoziladi, bazada esa faqat **yoʻl** saqlanadi.

```
bazada:  image_path = "books/covers/3f2a9c....jpg"
diskda:  media/books/covers/3f2a9c....jpg
```

Afzalligi: baza yengil qoladi, faylni web-server toʻgʻridan-toʻgʻri, ilovaga
umuman tegmasdan uzatadi.

Kamchiligi: baza bilan disk **bir-biridan mustaqil**. Yozuv oʻchdi-yu, fayl
qoldi — «yetim» fayl. Yoki teskarisi — yoʻq faylga ishora. Bu holatlarni
kodda oʻylab qoʻyish kerak, 8-boʻlim aynan shu haqda.

### 1.3. Obyekt saqlash (S3, MinIO va h.k.)

Fayl tashqi xizmatga yuboriladi.

Afzalligi: cheksiz hajm, serverdan mustaqil, CDN bilan oson bogʻlanadi. Bir
nechta server ishlaganda esa bu yagona toʻgʻri yechim: `server-1` ga yuklangan
rasm `server-2` ning diskida yoʻq.

Kamchiligi: tashqi bogʻliqlik, sozlash, pul.

### 1.4. Taqqoslash

| | Baza (BLOB) | Disk | S3 |
|---|---|---|---|
| Zaxira nusxa | Fayl bilan birga ✅ | Alohida ⚠️ | Xizmat oʻz zimmasiga oladi ✅ |
| Baza hajmi | Tez oʻsadi ❌ | Oʻzgarmaydi ✅ | Oʻzgarmaydi ✅ |
| Tarqatish tezligi | Sekin ❌ | Tez ✅ | Juda tez (CDN) ✅ |
| Bir nechta server | Ishlaydi ✅ | Ishlamaydi ❌ | Ishlaydi ✅ |
| Sozlash | Yoʻq ✅ | Deyarli yoʻq ✅ | Kerak ⚠️ |
| Narx | Baza qimmatlashadi | Bepul ✅ | Toʻlanadi |

Biz **diskni** tanladik: bitta server, dars loyihasi, tashqi bogʻliqliksiz.
Lekin kod shunday yozilganki, kelajakda S3'ga oʻtish oson boʻlsin:

```python
# src/core/storage.py

"""...
Bu modul tashqi xizmatlarga (S3 va h.k.) bog'lanmagan, lekin funksiyalar
ataylab shunday ajratilgan: kelajakda saqlash joyi o'zgarsa, faqat shu
fayl qayta yoziladi, servis va router qatlamlari o'zgarishsiz qoladi.
"""
```

> **Nima uchun bu muhim?** Servis qatlami `save_upload()` va
> `delete_stored_file()` ni chaqiradi, ular ichida `open()` bormi yoki
> `boto3` — bilmaydi. Shuning uchun saqlash joyini almashtirish bitta
> faylni qayta yozish bilan cheklanadi. Bu — **abstraksiya** ning amaliy
> foydasi.

---

## 2. `multipart/form-data` — fayl qanday yuboriladi

Loyihadagi endpoint'larning aksariyati JSON qabul qiladi. Fayl bilan
ishlaydiganlari esa — muqova yuklash, elektron nusxa yuklash va kitob
qoʻshish — boshqa formatga oʻtadi. Nega?

JSON — matn formati. Rasmning baytlari ichida esa istalgan qiymat, jumladan
`"` va matnga sigʻmaydigan baytlar bor. Ularni JSON'ga joylash uchun
**base64** ga oʻgirish kerak, bu esa:

* hajmni **~33% ga oshiradi** (3 bayt → 4 belgi);
* serverda qayta hisoblashni talab qiladi;
* butun faylni xotiraga sigʻdirishga majbur qiladi.

Shuning uchun HTTP'da fayl uchun alohida format bor: `multipart/form-data`.

### 2.1. Soʻrov ichi qanday koʻrinadi

```
POST /books/1/image HTTP/1.1
Content-Type: multipart/form-data; boundary=----QegzChegara7MA4YW

------QegzChegara7MA4YW
Content-Disposition: form-data; name="image"; filename="muqova.jpg"
Content-Type: image/jpeg

<<< faylning baytlari — o'zgartirilmagan holda >>>
------QegzChegara7MA4YW--
```

`boundary` — bir soʻrovda bir nechta qismni ajratib turadigan tasodifiy
belgilar. Har bir qismning oʻz sarlavhalari bor:

| Sarlavha | Maʼnosi |
|---|---|
| `name` | Forma maydonining nomi — bizning kodimizdagi parametr nomi |
| `filename` | Foydalanuvchi kompyuteridagi original nom |
| `Content-Type` | Brauzer taxmin qilgan fayl turi |

Muhim jihat: bu yerda fayl **oʻzgarishsiz**, base64'siz yuboriladi. Va bir
soʻrovda bir nechta maydon boʻlishi mumkin — masalan rasm bilan birga
sarlavha matni.

### 2.2. Python tomonida

FastAPI bu formatni oʻzi parslamaydi, buning uchun alohida paket kerak:

```bash
pip install python-multipart
```

Uni oʻrnatmasdan `UploadFile` yozsangiz, ilova ishga tushishida aniq xato
beradi: `Form data requires "python-multipart" to be installed`.

---

## 3. FastAPI tomonidan: `UploadFile`

```python
# src/api/v1/routers/book.py

@router.post("/{book_id}/image", response_model=BookDetailSchema)
async def upload_book_image(
    book_id: int,
    # `File(...)` — maydon so'rov tanasidagi fayl ekanini bildiradi.
    # `...` esa uni majburiy qiladi.
    image: UploadFile = File(...),
    ...
):
```

Parametr nomi (`image`) — soʻrovdagi `name="image"` bilan bir xil boʻlishi
shart. Mos kelmasa, FastAPI `422` qaytaradi.

### 3.1. `UploadFile` va `bytes` farqi

Ikki xil yozish mumkin:

```python
async def upload(file: bytes = File(...)):        # 1
async def upload(file: UploadFile = File(...)):   # 2
```

| | `bytes` | `UploadFile` |
|---|---|---|
| Fayl qayerda | **Butunlay xotirada** | Kichik boʻlsa xotirada, katta boʻlsa vaqtinchalik faylda |
| 500 MB fayl | Server xotirasi toʻladi ❌ | Diskka tushadi ✅ |
| Original nom | Yoʻq | `file.filename` |
| Oʻqish | Darrov tayyor | `await file.read(...)` |

Birinchi variant faqat juda kichik fayllar uchun. Biz ikkinchisini
ishlatamiz: `UploadFile` ichida `SpooledTemporaryFile` bor — u maʼlum
hajmgacha xotirada turadi, oshgach oʻzi diskka koʻchadi.

### 3.2. `UploadFile` ning maydonlari

```python
file.filename       # "muqova.jpg"  — foydalanuvchi kompyuteridagi nom
file.content_type   # "image/jpeg"  — brauzer aytgan tur
file.size           # baytlar soni
await file.read(n)  # n bayt o'qish
await file.seek(0)  # boshiga qaytish
```

Bularning **hammasi mijozdan keladi** va shuning uchun hech biriga ishonib
boʻlmaydi. 6-boʻlim aynan shu haqda.

---

## 4. Bazadagi ustunlar va migratsiya

### 4.1. Model

```python
# src/database/models/book.py

# Muqova rasmi, masalan `books/covers/3f2a....jpg`.
# `None` — kitobga rasm biriktirilmagan.
image_path: Mapped[str | None] = mapped_column(String(255), default=None)

# Kitobning elektron nusxasi (pdf, epub, ...), masalan
# `books/files/9c81....pdf`.
file_path: Mapped[str | None] = mapped_column(String(255), default=None)
```

Ikkalasi ham `nullable`, chunki:

* mavjud kitoblarda fayl yoʻq — ustun `NOT NULL` boʻlsa migratsiya bajarilmaydi;
* fayl biriktirmasdan ham kitob qoʻshish kerak.

`String(255)` — yoʻl uchun yetarli. Bizda nom UUID'dan yasaladi, yaʼni uzunligi
oldindan maʼlum va qisqa.

### 4.2. Migratsiya

```bash
alembic revision --autogenerate -m "add book image and file columns"
alembic upgrade head
```

Hosil boʻlgan fayl:

```python
# alembic/versions/cf89f5e5f013_add_book_image_and_file_columns.py

def upgrade() -> None:
    op.add_column(
        "books", sa.Column("image_path", sa.String(length=255), nullable=True)
    )
    op.add_column(
        "books", sa.Column("file_path", sa.String(length=255), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("books", "file_path")
    op.drop_column("books", "image_path")
```

`downgrade` da tartib **teskari** — Alembic buni oʻzi toʻgʻri yozadi va bu
umumiy qoida: orqaga qaytish har doim teskari tartibda.

Bu yerda bitta nozik nuqta bor va uni hujjatga ham yozib qoʻyganmiz:

```python
"""Ustunlarni olib tashlaydi.

Diqqat: bu faqat bazadagi yo'llarni o'chiradi, `media/` papkasidagi
fayllar joyida qoladi va ularga hech qanday ishora qolmaydi. Kerak
bo'lsa, papka qo'lda tozalanadi.
"""
```

Migratsiya bazani bilaman deydi, diskni esa — yoʻq. Bu — 1.2-boʻlimda aytilgan
«baza va disk mustaqil» degan gapning birinchi amaliy koʻrinishi.

---

## 5. Papka tuzilishi va nisbiy yoʻl

```
media/
  books/
    covers/    <- muqova rasmlari
    files/     <- kitob fayllari (pdf, epub, ...)
```

Sozlamalar:

```python
# src/config.py

MEDIA_ROOT: str = "media"
MEDIA_URL_PREFIX: str = "/media"
MAX_IMAGE_SIZE_MB: int = 5
MAX_FILE_SIZE_MB: int = 25
```

### 5.1. Bazada nima saqlanadi

Bazada `media/` gacha boʻlgan qism **yoʻq**:

```
bazada:   books/covers/3f2a9c....jpg
diskda:   media/books/covers/3f2a9c....jpg
URL:      /media/books/covers/3f2a9c....jpg
```

Nega shunday? `MEDIA_ROOT` yoki `MEDIA_URL_PREFIX` ertaga oʻzgarishi mumkin:
fayllar boshqa diskka koʻchirilishi, prefiks `/static/uploads` ga aylanishi
mumkin. Agar bazada toʻliq yoʻl yoki toʻliq URL saqlansa, har bunday
oʻzgarishda **butun jadvalni yangilash** kerak boʻlardi. Nisbiy yoʻl esa
oʻzgarmaydi — atrofidagi qismlar sozlamadan qoʻshiladi.

### 5.2. Nisbiy yoʻlni mutlaqqa aylantirish

```python
# src/config.py

@property
def media_root_path(self) -> Path:
    """`MEDIA_ROOT` ning mutlaq yo'li.

    Nisbiy yo'l joriy ish papkasiga emas, loyiha ildiziga nisbatan
    hisoblanadi — aks holda serverni boshqa papkadan ishga tushirganda
    fayllar butunlay boshqa joyga tushib qolardi.
    """
    media_root = Path(self.MEDIA_ROOT)

    if media_root.is_absolute():
        return media_root

    # `config.py` -> `src/` -> loyiha ildizi
    return Path(__file__).resolve().parent.parent / media_root
```

`Path("media")` — joriy ish papkasiga nisbatan. Serverni `systemd` yoki
boshqa papkadan ishga tushirsangiz, `media/` butunlay boshqa joyda paydo
boʻladi va eski fayllar «yoʻqoladi». `__file__` dan hisoblash bu xatoni
butunlay yoʻq qiladi.

### 5.3. `.gitignore`

```
# Yuklangan fayllar — kod bilan birga saqlanmaydi
media/
```

Yuklangan fayl — foydalanuvchi maʼlumoti, kod emas. Uni git'ga qoʻshish
repozitoriyni shishiradi va git bilan bir marta kirgan katta faylni
chiqarib tashlash juda ogʻir.

---

## 6. Xavfsizlik: yuklangan faylga ishonmang

Fayl yuklash — API'ning eng xavfli qismlaridan biri. Sabab oddiy: mijoz
serverning diskiga **yozadi**. Har bir qadamda «bu maʼlumotni foydalanuvchi
yozgan» deb eslash kerak.

### 6.1. Fayl nomi: path traversal

Foydalanuvchi `filename` ga istalgan narsani yozishi mumkin:

```
filename="../../.env"
filename="../../../etc/cron.d/hack"
filename=".bashrc"
```

Agar nom diskka oʻsha holicha yozilsa, yuklovchi papkadan chiqib ketadi va
boshqa faylni almashtirib qoʻyadi. Bu — **path traversal** hujumi.

Yechim: original nomni umuman ishlatmaslik. Bizda faqat kengaytma olinadi:

```python
# src/core/storage.py

def _validate_extension(filename: str | None, allowed: frozenset[str]) -> str:
    if not filename:
        raise UploadError("Fayl nomi ko'rsatilmagan")

    # `PurePosixPath` — brauzer yuboradigan nomlar har doim `/` bilan
    # ajratilgan bo'ladi, hatto Windows'dan yuborilsa ham.
    suffix = PurePosixPath(filename).suffix.lower()

    if suffix not in allowed:
        raise UploadError(
            f"Ruxsat etilmagan format: {suffix or '(kengaytmasiz)'}. "
            f"Mumkin: {', '.join(sorted(allowed))}"
        )

    return suffix
```

`PurePosixPath("../../.env").suffix` → `".env"` — yoʻlning qolgan qismi
butunlay tashlab yuboriladi. Va `.env` oq roʻyxatda yoʻq, demak soʻrov
rad etiladi.

### 6.2. Nom UUID'dan yasaladi

```python
stored_name = f"{uuid.uuid4().hex}{suffix}"
```

Docstring'da uchta sabab yozilgan:

```python
"""Fayl nomi original nomdan olinmaydi — u `uuid4` bilan yangidan
yasaladi. Buning uchta sababi bor:

1. **Xavfsizlik** — foydalanuvchi bergan nom diskka umuman tushmaydi;
2. **To'qnashuv** — ikki foydalanuvchi `muqova.jpg` yuborsa, biri
   ikkinchisining faylini o'chirib yuborardi;
3. **Mos kelmaslik** — kirill, bo'shliq va emoji bo'lgan nomlar ba'zi
   fayl tizimlarida muammo tug'diradi.
"""
```

Ikkinchi sabab, ayniqsa, koʻp uchraydi: `muqova.jpg` yoki `IMG_0001.jpg` —
juda ommabop nomlar.

### 6.3. Oq roʻyxat, qora roʻyxat emas

```python
IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
FILE_EXTENSIONS = frozenset({".pdf", ".epub", ".txt", ".docx"})
```

**Oq roʻyxat** (whitelist) — nima mumkinligi sanaladi, qolgani taqiqlanadi.
**Qora roʻyxat** (blacklist) — nima mumkin emasligi sanaladi.

Qora roʻyxat ishlamaydi, chunki xavfli kengaytmalarni oxirigacha sanab
boʻlmaydi: `.php`, `.phtml`, `.php5`, `.jsp`, `.asp`, `.cgi`, `.sh`,
`.html` (XSS uchun), `.svg` (ichida skript boʻlishi mumkin)... Bittasini
unutsangiz — himoya yoʻq. Oq roʻyxatda esa unutish zarar keltirmaydi:
qoʻshilmagan format shunchaki ishlamaydi.

### 6.4. `Content-Type` ga ishonmang

`file.content_type` ni brauzer yuboradi va uni istalgancha oʻzgartirish
mumkin:

```bash
curl -F "image=@virus.exe;type=image/jpeg" ...
```

Shuning uchun bizning kodimizda `content_type` tekshirilmaydi — u faqat
maʼlumot uchun. Kengaytma — ancha ishonchli, chunki fayl diskka **aynan
shu** kengaytma bilan yoziladi.

Eng ishonchli usul — faylning **birinchi baytlariga** qarash (*magic bytes*):

| Format | Boshlanishi |
|---|---|
| PNG | `89 50 4E 47` (`.PNG`) |
| JPEG | `FF D8 FF` |
| PDF | `25 50 44 46` (`%PDF`) |

Bu tekshiruvni `python-magic` yoki `Pillow` bilan qilish mumkin. Bizning
loyihada u yoʻq — 15-boʻlimdagi mashq sifatida qoldirilgan.

### 6.5. Hajm chegarasi

Chegarasiz yuklash — xizmatni ishdan chiqarishning eng oson yoʻli: bir necha
katta soʻrov bilan diskni toʻldirib qoʻyish mumkin. Toʻlgan disk esa faqat
yuklashni emas, PostgreSQL'ni ham toʻxtatadi.

Shuning uchun har bir turga oʻz chegarasi bor: rasm — 5 MB, fayl — 25 MB.
Ular qanday tekshirilishi keyingi boʻlimda.

### 6.6. Yana ikkita qoida

**Yuklash papkasi kod papkasi ichida boʻlmasin.** Bizda `media/` alohida
turadi va u yerdan hech qachon Python kodi import qilinmaydi.

**Yuklangan fayl hech qachon bajarilmasin.** nginx sozlamasida `media/`
uchun PHP yoki CGI ishlov berishi oʻchirilgan boʻlishi kerak. Aks holda
`.jpg` deb yuklangan skript bajarilib ketishi mumkin.

---

## 7. Faylni diskka yozish

```python
# src/core/storage.py

async def _write_to_disk(upload: UploadFile, target: Path, max_bytes: int) -> int:
    written = 0

    try:
        with target.open("wb") as disk_file:
            while chunk := await upload.read(CHUNK_SIZE):
                written += len(chunk)

                if written > max_bytes:
                    raise UploadError(
                        f"Fayl juda katta: chegara {max_bytes // (1024 * 1024)} MB"
                    )

                disk_file.write(chunk)

        if written == 0:
            raise UploadError("Fayl bo'sh")
    except Exception:
        # `missing_ok=True` — fayl umuman yaratilmagan bo'lsa ham xato
        # bo'lmasin. Bu yerdagi tozalash asl xatoni yashirmasligi kerak,
        # shuning uchun xato yuqoriga o'zgarishsiz uzatiladi.
        target.unlink(missing_ok=True)
        raise

    return written
```

Bu qisqa funksiyada toʻrtta qaror bor.

### 7.1. Boʻlak-boʻlak oʻqish

```python
CHUNK_SIZE = 1024 * 1024   # 1 MB
```

`await upload.read()` — parametrsiz chaqirilsa, **butun faylni** xotiraga
oʻqiydi. 100 MB fayl bilan bir vaqtda 10 ta soʻrov kelsa — 1 GB xotira.
Boʻlaklab oʻqish esa xotira sarfini bir megabaytda ushlab turadi, fayl
hajmidan qatʼi nazar.

`while chunk := await upload.read(CHUNK_SIZE)` — «morj operatori» (`:=`)
qiymatni bir vaqtning oʻzida oʻzgaruvchiga yozadi va shartda tekshiradi.
Fayl tugagach `read()` boʻsh bayt qaytaradi va sikl toʻxtaydi.

### 7.2. Hajm **sanab** tekshiriladi

`Content-Length` sarlavhasiga qarab tekshirish osonroq boʻlardi, lekin bu
sarlavhani mijoz yozadi va u yolgʻon boʻlishi mumkin: `Content-Length: 100`
deb yozib, 100 MB yuborish hech gap emas.

Shuning uchun yozilgan baytlar **haqiqatda** sanaladi va chegaradan oshgan
onda yozish toʻxtaydi. Bu ham xotira, ham disk uchun muhim: 6 MB rasm
yuborilsa, 5 MB dan keyin oʻqish uziladi — qolgani umuman diskka tushmaydi.

### 7.3. Xatoda tozalash

Yarim yozilgan fayl diskda qolmasligi kerak. `try/except` da `unlink` bor,
lekin xato **yashirilmaydi** — `raise` bilan yuqoriga uzatiladi. Bu muhim
naqsh:

```python
except Exception:
    target.unlink(missing_ok=True)   # tozalash
    raise                            # asl xato o'z yo'liga ketadi
```

Agar `raise` boʻlmasa, foydalanuvchi «hammasi joyida» degan javob olardi,
fayl esa hech qayerda boʻlmasdi.

### 7.4. Boʻsh fayl rad etiladi

0 bayt fayl — deyarli har doim xato: brauzer uzilgan, foydalanuvchi
notoʻgʻri narsa tanlagan. Uni saqlab qoʻyish faqat chalkashlik keltiradi.

### 7.5. Yigʻilgan `save_upload`

```python
async def save_upload(
    upload: UploadFile,
    *,
    subdir: str,
    allowed_extensions: frozenset[str],
    max_size_mb: int,
) -> str:
    suffix = _validate_extension(upload.filename, allowed_extensions)

    directory = settings.media_root_path / subdir
    # `parents=True` — oraliq papkalar ham yaratiladi; `exist_ok=True` —
    # ikkinchi yuklashda "papka bor" degan xato chiqmasin.
    directory.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{suffix}"
    target = directory / stored_name

    written = await _write_to_disk(
        upload, target, max_bytes=max_size_mb * 1024 * 1024
    )

    relative_path = f"{subdir}/{stored_name}"

    logger.info(
        "Fayl saqlandi: %s (%.1f KB, original nomi: %s)",
        relative_path,
        written / 1024,
        upload.filename,
    )

    return relative_path
```

Eʼtibor bering: funksiya bazaga tegmaydi, kitob haqida hech narsa bilmaydi.
U faqat **fayl saqlaydi** va yoʻl qaytaradi. Bazani yangilash — servisning
ishi.

---

## 8. Servis qatlami: amallar tartibi

Endi eng qiziq qismi. Ikkita mustaqil ombor bor — disk va baza — va ular
orasida **tranzaksiya yoʻq**. `session.commit()` diskdagi faylni orqaga
qaytara olmaydi, `unlink()` esa bazani.

Demak, tartib oʻylab tanlanishi kerak.

### 8.1. Toʻgʻri tartib

```
1. faylni diskka yoz
2. bazadagi yo'lni yangila (commit)
3. eski faylni o'chir
```

Har bir qadamda nima notoʻgʻri ketishi mumkinligini koʻrib chiqamiz:

| Qayerda uzildi | Natija |
|---|---|
| 1-qadamda | Bazaga tegilmagan, kitob eski holida. Zarar yoʻq |
| 2-qadamda | Yangi fayl **oʻchiriladi**, kitob eski rasmi bilan qoladi |
| 3-qadamda | Yangi rasm ishlaydi, diskda «yetim» eski fayl qoladi |

Uchinchi holat — eng yomoni, lekin u ham faqat bir necha kilobayt joy
egallaydi. Kod:

```python
# src/services/book_service.py

# Kitob avval tekshiriladi: mavjud bo'lmagan kitob uchun faylni
# diskka yozib, keyin o'chirib o'tirish keraksiz ish.
book = await self.get_by_id(session=session, book_id=book_id)
previous_path = getattr(book, field)

new_path = await save_upload(
    upload,
    subdir=subdir,
    allowed_extensions=allowed_extensions,
    max_size_mb=max_size_mb,
)

try:
    setattr(book, field, new_path)
    book = await self.book_repo.update(session=session, data=book)
    await session.commit()
    await session.refresh(book)
except Exception:
    await session.rollback()
    delete_stored_file(new_path)
    logger.error(
        "Faylni kitobga biriktirishda xato: id=%s ustun=%s",
        book_id,
        field,
        exc_info=True,
    )
    raise

# Eski fayl endi hech qayerda ishlatilmaydi.
delete_stored_file(previous_path)

logger.info(
    "Kitobga fayl biriktirildi: id=%s ustun=%s yo'l=%s",
    book_id,
    field,
    new_path,
)

await invalidate(BOOKS_PREFIX)
```

### 8.2. Notoʻgʻri tartiblar

**Avval eski faylni oʻchirsak:** `commit` xato bersa, kitob eski rasmiga
ishora qilib qoladi, rasm esa allaqachon oʻchgan. Foydalanuvchi rasmni
butunlay yoʻqotadi.

**Avval bazani yangilasak:** disk toʻlgan boʻlsa, bazada hali yozilmagan
faylga ishora paydo boʻladi.

Umumiy qoida:

> **Fayl bazadagi yozuvdan keyin oʻchiriladi, bazadagi yozuvdan oldin
> yoziladi.** Yaʼni har doim bazada ortiqcha ishora emas, diskda ortiqcha
> fayl qolsin.

Shu qoida kitob oʻchirilganda ham qoʻllanadi:

```python
# src/services/book_service.py

title = book.title
image_path = book.image_path
file_path = book.file_path

try:
    await self.book_repo.delete(session=session, book=book)
    await session.commit()
except Exception:
    ...

# Fayllar bazadagi yozuv o'chgandan **keyin** o'chiriladi. Teskarisi
# xavfli: fayl o'chib, `commit` esa xato bersa, bazada mavjud bo'lmagan
# faylga ishora qolib ketardi.
delete_stored_file(image_path)
delete_stored_file(file_path)
```

Eʼtibor bering: yoʻllar `delete` dan **oldin** oʻzgaruvchiga olingan.
Obyekt oʻchirilib `commit` qilingandan keyin uning maydonlariga murojaat
qilib boʻlmaydi.

### 8.3. Kaskad holati

Muallif oʻchirilganda uning kitoblari ham kaskad bilan oʻchadi. Ularning
fayllari esa diskda qoladi — agar oldindan oʻylanmasa:

```python
# src/services/author_service.py

# Fayl yo'llari o'chirishdan **oldin** yig'iladi: kaskad ishlagach,
# bu kitoblar bazada qolmaydi va yo'llarni bilib bo'lmaydi.
books = await self.book_repo.get_all(session=session, author_id=author_id)
media_paths = [
    path for book in books for path in (book.image_path, book.file_path)
]

await self.author_repo.delete(session=session, author=author)
await session.commit()

# Baza yozuvlari o'chgandan keyingina fayllarga tegiladi.
for media_path in media_paths:
    delete_stored_file(media_path)
```

> **Nima uchun bu muhim?** Kaskad oʻchirish — bazaning ishi, u Python kodini
> chaqirmaydi. Yaʼni «kitob oʻchganda fayl ham oʻchsin» degan mantiq
> `BookService.delete` da yozilgan boʻlsa ham, kaskad paytida u
> **ishlamaydi**. Buni faqat qoʻlda hisobga olish mumkin.

### 8.4. Faylni uzish — idempotent amal

```python
async def _detach_media(
    self, session: AsyncSession, book_id: int, *, field: str
) -> Books:
    """Kitobdan faylni uzadi: bazadagi yo'lni tozalab, faylni o'chiradi.

    Fayl biriktirilmagan bo'lsa ham xato qaytarilmaydi — natija baribir
    so'ralganidek bo'ladi: kitobda fayl yo'q. Bunday amallar
    *idempotent* deyiladi va ularni takrorlash xavfsiz.
    """
```

**Idempotent** — bir necha marta bajarilganda natija bir martalikdan farq
qilmaydigan amal. `DELETE` odatda shunday boʻlishi kerak: tarmoq uzilib,
mijoz soʻrovni takrorlasa, ikkinchi urinish xato bermasin.

### 8.5. Kesh bilan bogʻliqlik

Har bir oʻzgarishdan keyin `invalidate(BOOKS_PREFIX)` chaqirilgan. Sababi
oddiy: `GET /books` javobida endi `image_url` bor. Rasm almashtirilib, kesh
tozalanmasa, foydalanuvchi eski rasmni koʻrishda davom etadi — hatto u fayl
oʻchirilgan boʻlsa ham. Bu holda `image_url` mavjud boʻlmagan faylga ishora
qiladi va rasm oʻrniga «buzilgan rasm» belgisi chiqadi.

Batafsil: [kesh-darsi.md](kesh-darsi.md), 9-boʻlim.

---

## 9. Endpoint'lar

Fayllar bilan ishlaydigan endpoint'lar:

| Metod va yoʻl | Vazifasi |
|---|---|
| `POST /books` | Kitob qoʻshish; rasm va fayl — ixtiyoriy |
| `POST /books/{book_id}/image` | Muqova rasmini yuklash (eskisi almashadi) |
| `DELETE /books/{book_id}/image` | Muqova rasmini oʻchirish |
| `POST /books/{book_id}/file` | Elektron nusxani yuklash |
| `DELETE /books/{book_id}/file` | Elektron nusxani oʻchirish |

### 9.1. Nega ikkala yoʻl ham bor

Rasmni kitob yaratish soʻrovining oʻzida yuborish ham, keyinroq alohida
soʻrov bilan biriktirish ham mumkin. Ikkalasi ham qoldirilgan, chunki ular
turli holatlarga mos keladi.

Yaratishda birga yuborish qulay boʻlgan holat: foydalanuvchi bitta forma
toʻldiradi — sarlavha, muallif, muqova — va bitta tugma bosadi. Buni ikkita
soʻrovga boʻlish mijoz kodini murakkablashtiradi: birinchisi oʻtib,
ikkinchisi xato bersa, kitob rasmsiz qolib ketadi va mijoz buni oʻzi
tuzatishi kerak boʻladi.

Alohida endpoint kerak boʻlgan holat:

* rasmni **almashtirish** — butun kitobni qayta yuborish shart emas;
* rasmni **oʻchirish** — `POST /books` bunga yaramaydi;
* katta fayl yuklashda progress koʻrsatish — soʻrov faqat fayldan iborat
  boʻlgani uchun uni kuzatish oson;
* `PATCH /books/{id}` yengil qoladi: sarlavhani tuzatish uchun faylga
  aloqador kod umuman ishga tushmaydi.

Shuning uchun servis qatlamida ikkalasi ham bitta funksiyaga tayanadi —
`_save_optional` va `_attach_media` bir xil `save_upload` ni chaqiradi.
Tekshiruvlar bitta joyda, endpoint'lar esa faqat "qachon" degan savolga
javob beradi.

### 9.2. Yaratishda birga yuborish

Fayl qoʻshilishi bilan `POST /books` JSON emas, `multipart/form-data` qabul
qiladigan boʻldi:

```python
# src/api/v1/routers/book.py

@router.post(
    "",
    response_model=BookDetailSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_book(
    title: Annotated[str, Form(min_length=2, max_length=255)],
    author_id: Annotated[int, Form(gt=0)],
    publish_year: Annotated[int | None, Form(ge=1000, le=2100)] = None,
    is_available: Annotated[bool, Form()] = True,
    image: UploadFile | None = File(default=None),
    file: UploadFile | None = File(default=None),
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    current_member: Members = Depends(get_current_member),
):
    data = CreateBookschema(
        title=title,
        publish_year=publish_year,
        is_available=is_available,
        author_id=author_id,
    )

    return await service.create(
        session=session,
        data=data,
        image=image,
        file=file,
    )
```

Uchta narsaga eʼtibor bering.

**Maydonlar qoʻlda sanab oʻtilgan.** FastAPI'da `data: Annotated[CreateBookschema,
Form()]` degan qisqa yozuv bor — u sxemaning maydonlarini forma maydonlariga
yoyib beradi. Lekin soʻrov tanasida boshqa parametr ham boʻlsa (bizda `image`
va `file`), FastAPI sxemani yoymaydi: u `data` degan **bitta** forma maydonini
kutadi va uning ichida JSON boʻlishini soʻraydi. Natijada oddiy koʻrinadigan
soʻrov ishlamaydi:

```
{"detail":[{"type":"missing","loc":["body","data"],"msg":"Field required"}]}
```

Shuning uchun maydonlar alohida yozilgan. Cheklovlar (`min_length`, `ge`,
`gt`) sxemadagi bilan bir xil qilib takrorlangan — shunda xato javobi 422
boʻlib, qaysi maydon notoʻgʻriligini aniq koʻrsatadi.

**Sxema baribir yasaladi.** Router forma maydonlaridan `CreateBookschema`
obyektini yigʻadi va servisga oʻshani beradi. Servis soʻrov formati haqida
hech narsa bilmaydi: unga JSON keldimi, forma keldimi — farqi yoʻq. Ertaga
endpoint yana JSON'ga qaytsa, servis kodiga tegilmaydi.

**Fayllar `File(default=None)`.** Yaʼni ixtiyoriy: `image` yubormasangiz,
kitob shunchaki rasmsiz yaratiladi. `File(...)` deb yozilsa, u majburiy
boʻlib qolardi.

Servis tomonida bu 8.1-boʻlimdagi tartib bilan bajariladi: avval muallif
tekshiriladi, keyin fayllar diskka yoziladi, undan keyingina bazaga yozuv
tushadi. Fayl rad etilsa — kitob umuman yaratilmaydi va diskda hech narsa
qolmaydi.

### 9.3. Alohida endpoint kodi

```python
# src/api/v1/routers/book.py

@router.post("/{book_id}/image", response_model=BookDetailSchema)
async def upload_book_image(
    book_id: int,
    image: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    current_member: Members = Depends(get_current_member),
):
    """Kitobga muqova rasmini yuklaydi.

    So'rov `multipart/form-data` ko'rinishida yuboriladi, fayl maydoni
    `image` deb nomlanadi. Ruxsat etilgan formatlar: jpg, jpeg, png, webp.

    Kitobda avvaldan rasm bo'lsa, u yangisiga almashtiriladi va eskisi
    diskdan o'chiriladi — bitta kitobning ikkita muqovasi bo'lmaydi.
    """
    return await service.set_image(
        session=session,
        book_id=book_id,
        upload=image,
    )
```

`current_member` funksiya tanasida ishlatilmaydi — u faqat
autentifikatsiyani majburlaydi. Bu FastAPI'dagi odatiy naqsh va loyihaning
qolgan yozuv amallarida ham shunday.

### 9.4. Xatolar qanday qaytadi

`UploadError` — `AppError` dan meros olgan:

```python
# src/core/storage.py

class UploadError(AppError):
    """Yuklangan fayl talablarga javob bermadi.

    `AppError` dan meros olgani uchun `src.main` dagi handler uni avtomatik
    HTTP javobga o'giradi — router'da alohida `try/except` yozish shart emas.
    """

    status_code = 400
    detail = "Invalid upload"
```

Shuning uchun router'da `try/except` yoʻq. Xato oʻz-oʻzidan javobga aylanadi:

```json
{"detail": "Ruxsat etilmagan format: .exe. Mumkin: .jpeg, .jpg, .png, .webp"}
```

| Holat | Kod |
|---|---|
| Format roʻyxatda yoʻq | `400` |
| Fayl chegaradan katta | `400` |
| Fayl boʻsh | `400` |
| Token yoʻq yoki yaroqsiz | `401` |
| Kitob topilmadi | `404` |
| `image` maydoni umuman yuborilmagan | `422` |

Oxirgisini FastAPI oʻzi tekshiradi — bizning kodimizgacha yetib kelmaydi.

---

## 10. Fayllarni tarqatish: `StaticFiles` va nginx

Fayl saqlandi. Endi uni brauzerga qanday berish kerak?

```python
# src/main.py

app.mount(
    settings.MEDIA_URL_PREFIX,
    StaticFiles(directory=settings.media_root_path, check_dir=False),
    name="media",
)
```

### 10.1. `mount` nima qiladi

`mount` — «bu manzil ostidagi hamma soʻrov boshqa ilovaga oʻtsin» degani.
`/media/...` bilan kelgan soʻrov router'largacha umuman yetib bormaydi:

```
GET /books/1                 -> router  -> service -> baza
GET /media/books/covers/a.jpg -> StaticFiles -> diskdan fayl
```

`check_dir=False` kerak, chunki `StaticFiles` papka mavjud boʻlmasa ishga
tushishdayoq xato beradi. Bizda `media/` birinchi fayl yuklanganda yaratiladi
— toza klonda esa u umuman yoʻq.

### 10.2. Prod'da bu ish Python'niki emas

`StaticFiles` — qulay, lekin ishlab chiqarishda statik fayllarni odatda
nginx yoki CDN tarqatadi:

```nginx
location /media/ {
    alias /srv/kutibxona/media/;
    expires 30d;
}
```

Farqi jiddiy: nginx faylni operatsion tizim darajasida (`sendfile`) uzatadi,
Python jarayoni umuman ishtirok etmaydi. Yaʼni rasm yuklanayotgan paytda
sizning `uvicorn` worker'ingiz boshqa soʻrovlarga xizmat qilaveradi.

Kodda buni izoh sifatida yozib qoʻyganmiz:

```python
# Ishlab chiqarishda (production) bu vazifa odatda nginx yoki CDN'ga
# beriladi — statik fayllarni tarqatishda ular Python'dan ancha tez.
```

### 10.3. Fayllar himoyalanmagan

Diqqat: `/media/...` ga **hamma** kira oladi, token kerak emas. UUID nomlari
taxmin qilib boʻlmaydigan darajada uzun (`uuid4` — 122 bit tasodif), lekin bu
himoya emas — **noaniqlik orqali himoya** (*security through obscurity*).
Havolani bilgan har kim faylni ocha oladi.

Muqova rasmi uchun bu normal. Agar fayl haqiqatan himoyalanishi kerak boʻlsa
(masalan, faqat ijaraga olgan aʼzo pdf'ni yuklab olsin), boshqa yoʻl kerak:
fayl web-serverdan tashqaridagi papkada yotadi, endpoint esa huquqni
tekshirib, `FileResponse` bilan oʻzi beradi. Bu — 15-boʻlimdagi mashq.

---

## 11. URL javobda qanday paydo boʻladi

Bazada nisbiy yoʻl, mijozga esa toʻliq URL kerak. Bu tarjima javob
sxemasida bajariladi:

```python
# src/schemas/book.py

class BookDetailSchema(DateTimeSchema):
    """Kitob haqidagi javob.

    Fayllar javobga ikki ko'rinishda tushadi:

    * `image_path` / `file_path` — bazadagi ichki yo'l;
    * `image_url` / `file_url` — mijoz to'g'ridan-to'g'ri ochadigan manzil.

    Ikkinchisi bazada saqlanmaydi, har bir javobda hisoblanadi. Shu tufayli
    `MEDIA_URL_PREFIX` sozlamasi o'zgarsa, eski yozuvlarni tuzatish shart
    emas — URL keyingi javobdayoq yangi prefiks bilan chiqadi.
    """

    ...
    image_path: str | None = None
    file_path: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def image_url(self) -> str | None:
        """Muqova rasmining to'liq manzili (rasm yo'q bo'lsa — `None`)."""
        return build_media_url(self.image_path)
```

`computed_field` — pydantic'ning imkoniyati: `property` javobga **oddiy
maydon kabi** qoʻshiladi va OpenAPI hujjatida ham koʻrinadi. Usiz bu
`property` javobga umuman tushmasdi.

Natija:

```json
{
  "id": 1,
  "title": "Media Kitob",
  "author_id": 6,
  "image_path": "books/covers/bd0738b4ef0441668c2807e89bfea1f6.png",
  "file_path": "books/files/f612c3fb037f4264842cecafa066261a.pdf",
  "image_url": "/media/books/covers/bd0738b4ef0441668c2807e89bfea1f6.png",
  "file_url": "/media/books/files/f612c3fb037f4264842cecafa066261a.pdf"
}
```

`build_media_url` ning oʻzi — uch qatorlik funksiya:

```python
# src/core/storage.py

def build_media_url(relative_path: str | None) -> str | None:
    if not relative_path:
        return None

    return f"{settings.MEDIA_URL_PREFIX}/{relative_path}"
```

`None` uchun `None` qaytadi — frontend `if (book.image_url)` deb tekshiradi
va rasm boʻlmasa oʻrnini bosuvchi (placeholder) koʻrsatadi.

---

## 12. Amaliyot: `curl` va Swagger UI

### 12.1. Tayyorgarlik

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8888/members/login \
  -H "Content-Type: application/json" \
  -d '{"email": "student@test.uz", "password": "Parol12345"}' \
  | python -c "import sys, json; print(json.load(sys.stdin)['access_token'])")
```

### 12.2. Kitobni rasm bilan birga qoʻshish

```bash
curl -X POST http://127.0.0.1:8888/books \
  -H "Authorization: Bearer $TOKEN" \
  -F "title=Oʻtkan kunlar" \
  -F "author_id=1" \
  -F "publish_year=1926" \
  -F "image=@muqova.png" \
  -F "file=@kitob.pdf"
```

Bu yerda `-F` ham matn maydonlari, ham fayllar uchun ishlatilgan — hammasi
bitta `multipart` soʻrovda ketadi. `-d` bilan aralashtirib boʻlmaydi: `curl`
bitta soʻrovda faqat bitta tana formatini yuboradi.

Fayllarsiz ham ishlaydi:

```bash
curl -X POST http://127.0.0.1:8888/books \
  -H "Authorization: Bearer $TOKEN" \
  -F "title=Faylsiz kitob" -F "author_id=1"
```

Sinab koʻring: `image` oʻrniga `.exe` fayl bering. Javob — `400`, kitob esa
bazada paydo boʻlmaydi.

### 12.3. Rasm yuklash

```bash
curl -X POST http://127.0.0.1:8888/books/1/image \
  -H "Authorization: Bearer $TOKEN" \
  -F "image=@muqova.png"
```

`-F` — aynan `multipart/form-data` yuborishni bildiradi (`--form`). `@`
belgisi esa «bu matn emas, fayl nomi» degani. `@` ni unutsangiz, `curl`
`muqova.png` degan **matnni** yuboradi va server kengaytmasiz nom haqida
shikoyat qiladi.

Javob:

```json
{"id":1,"title":"Media Kitob","image_path":"books/covers/bd0738b4....png",
 "image_url":"/media/books/covers/bd0738b4....png","file_url":null, ...}
```

### 12.4. Faylni tekshirish

```bash
curl -s -o /dev/null -w "%{http_code} %{content_type} %{size_download}\n" \
  http://127.0.0.1:8888/media/books/covers/bd0738b4....png
```

```
200 image/png 70
```

Diskda esa:

```bash
find media -type f
```

```
media/books/covers/bd0738b4ef0441668c2807e89bfea1f6.png
media/books/files/f612c3fb037f4264842cecafa066261a.pdf
```

### 12.5. Himoyani sinash

Taqiqlangan format:

```bash
curl -X POST http://127.0.0.1:8888/books/1/image \
  -H "Authorization: Bearer $TOKEN" \
  -F "image=@zararli.exe"
```

```json
{"detail": "Ruxsat etilmagan format: .exe. Mumkin: .jpeg, .jpg, .png, .webp"}
```

Hajm chegarasi (5 MB dan katta fayl yasaymiz):

```bash
python -c "open('katta.png','wb').write(b'\x00' * 6 * 1024 * 1024)"
curl -X POST http://127.0.0.1:8888/books/1/image \
  -H "Authorization: Bearer $TOKEN" -F "image=@katta.png"
```

```json
{"detail": "Fayl juda katta: chegara 5 MB"}
```

Va eng muhimi — diskda hech narsa qolmaganini tekshiring:

```bash
find media -type f      # yarim yozilgan fayl bo'lmasligi kerak
```

Tokensiz:

```bash
curl -o /dev/null -w "%{http_code}\n" -X POST \
  http://127.0.0.1:8888/books/1/image -F "image=@muqova.png"
```

```
401
```

### 12.6. Almashtirish

Yana bir rasm yuklang va `find media -type f` ni qayta bajaring: fayl soni
oshmasligi kerak — eski rasm oʻchgan, oʻrnida yangisi turibdi.

### 12.7. Swagger UI

`http://127.0.0.1:8888/docs` ni oching. `POST /books/{book_id}/image` da
FastAPI avtomatik **Choose File** tugmasini chizadi — chunki
`response_model` va `UploadFile` dan u soʻrov formatini oʻzi biladi. Avval
oʻng yuqoridagi **Authorize** tugmasi orqali token kiriting.

---

## 13. Tez-tez uchraydigan xatolar

**1. `python-multipart` oʻrnatilmagan.** Ilova ishga tushmaydi:
`Form data requires "python-multipart" to be installed`. Sabab tushunarli,
lekin birinchi marta uchraganda chalkashtiradi.

**2. Original fayl nomi diskka yozilgan.** Path traversal va toʻqnashuv —
6.1-boʻlim. Har doim yangi nom yasang.

**3. `Content-Type` ga ishonilgan.** Uni mijoz yozadi. Kengaytma va magic
bytes — ishonchliroq.

**4. Hajm `Content-Length` boʻyicha tekshirilgan.** Bu sarlavha ham
mijozniki. Baytlarni sanang.

**5. Butun fayl xotiraga oʻqilgan.** `await file.read()` parametrsiz — katta
fayl bilan server xotirasi tugaydi.

**6. Fayl bazadan oldin oʻchirilgan.** `commit` xato bersa, fayl yoʻq,
ishora bor. 8.2-boʻlim.

**7. Eski fayl oʻchirilmagan.** Rasm 10 marta almashtirilsa, diskda 10 ta
fayl yotadi va faqat bittasi ishlatiladi.

**8. Kaskad hisobga olinmagan.** Muallif oʻchganda uning kitoblari fayllari
diskda qolib ketadi — 8.3-boʻlim.

**9. `media/` git'ga qoʻshilgan.** Repozitoriy bir necha oyda gigabaytga
aylanadi va bu deyarli qaytarib boʻlmaydigan holat.

**10. Bir nechta serverda lokal disk ishlatilgan.** `server-1` ga yuklangan
rasm `server-2` da yoʻq. Foydalanuvchi sahifani yangilaganda rasm goh
koʻrinadi, goh yoʻq. Bunday holatda S3 yoki umumiy disk (NFS) kerak.

**11. Zaxira nusxada faqat baza olingan.** Fayllar boshqa joyda va ular
ham zaxiralanishi kerak. Aks holda tiklashdan keyin barcha rasmlar yoʻqoladi.

**12. Sxema `Form()` bilan yoyiladi deb oʻylangan.** `Annotated[Schema,
Form()]` soʻrov tanasida fayl ham boʻlsa ishlamaydi — FastAPI sxema nomidagi
bitta forma maydonini talab qiladi. Maydonlarni qoʻlda sanang — 9.2-boʻlim.

---

## 14. Savol-javob

### Umumiy

**S: Nega S3 emas?**
Bitta serverli loyiha uchun disk yetarli, sozlash ham, toʻlov ham talab
qilmaydi. S3 ikki holatda kerak boʻladi: bir nechta ilova serveri ishlaganda
va fayllar hajmi diskka sigʻmay qolganda. Kodimizda bunday oʻtish bitta
modulni qayta yozish bilan cheklanadi.

**S: Rasmni bazada saqlash umuman notoʻgʻrimi?**
Yoʻq. Fayllar juda kichik (masalan, 20 KB avatar) va soni kam boʻlsa,
BLOB — mutlaqo normal tanlov, ustiga tranzaksiya bepul keladi. Muammo
faqat hajm oʻsganda boshlanadi.

**S: Rasm oʻlchamini kichraytirish (thumbnail) kerakmi?**
Roʻyxatda 3000×2000 muqova koʻrsatish — foydalanuvchi trafigini behuda
sarflash. Amalda odatda 2–3 oʻlcham saqlanadi: `thumb`, `medium`,
`original`. Buni `Pillow` bilan yuklash paytida qilish mumkin.

**S: Bir nechta rasm kerak boʻlsa-chi?**
Unda `image_path` ustuni yetmaydi — alohida `book_images` jadvali kerak
boʻladi (`book_id`, `path`, `order`). Bizda bitta muqova, shuning uchun
ustun yetarli. «Bittadan koʻp boʻlishi mumkinmi?» — bu savol har doim
jadval sxemasini tanlashdan **oldin** beriladi.

### Xavfsizlik

**S: `.jpg` deb nomlangan skript xavflimi?**
Fayl diskda `.jpg` bilan yotadi va web-server uni oddiy rasm sifatida
uzatadi — bajarmaydi. Xavf faqat server `media/` papkasida PHP/CGI ishlov
berishga sozlangan boʻlsa yuzaga keladi. Shuning uchun yuklash papkasida
bajarilishi mumkin boʻlgan hech narsa boʻlmasligi kerak.

**S: SVG nega ruxsat etilmagan?**
SVG — bu XML, uning ichida `<script>` boʻlishi mumkin. Brauzer uni bevosita
ochganda skript ishlaydi — yaʼni saytingizda XSS. SVG kerak boʻlsa, uni
tozalash (sanitize) yoki alohida domendan berish shart.

**S: `filename` ni tozalab (`secure_filename` kabi) ishlatsa boʻladimi?**
Boʻladi, koʻp freymvorklarda shunday funksiya bor. Lekin UUID soddaroq va
ishonchliroq: tozalash funksiyasida xato boʻlishi mumkin, UUID'da esa
foydalanuvchi maʼlumoti umuman ishtirok etmaydi. Original nom kerak boʻlsa —
uni **bazadagi alohida ustunga** yozing, diskka emas.

**S: Antivirus tekshiruvi kerakmi?**
Fayllar boshqa foydalanuvchilarga tarqatilsa — ha, bu jiddiy savol. Odatiy
yechim — ClamAV bilan navbatda tekshirish. Dars loyihasi uchun ortiqcha.

**S: Yuklashni cheklash (rate limit) kerakmi?**
Ha. Hajm chegarasi bitta soʻrovni cheklaydi, minglab soʻrovni emas. Amalda
nginx darajasida `client_max_body_size` va soʻrov soni cheklovi qoʻyiladi.

### Kod

**S: `UploadFile` servis qatlamiga oʻtkazilgani — qatlamlarni buzish emasmi?**
Adolatli savol. `UploadFile` — Starlette obyekti, yaʼni servis qatlami
web-freymvork tipini koʻradi. Muqobil yechim — router'da faylni saqlab,
servisga faqat yoʻl berish. Lekin unda «baza xato bersa faylni oʻchirish»
mantigʻi router'ga koʻchadi va u yerda unutilishi ehtimoli katta. Biz
mantiqning bir joyda turishini afzal koʻrdik.

**S: `_attach_media` da `getattr`/`setattr` nega kerak?**
Rasm va fayl bir xil tartibda biriktiriladi, farqi faqat ustun nomida.
Kodni ikki marta yozish oʻrniga ustun nomi parametr sifatida beriladi.
Buning narxi — IDE bu joyda maydon nomini tekshira olmaydi; foydasi —
mantiq bitta joyda va tuzatish ham bitta joyda boʻladi.

**S: `session.refresh(book)` nega kerak?**
`commit` dan keyin SQLAlchemy obyekt maydonlarini «eskirgan» deb belgilaydi
va ularga murojaat qilganda qayta soʻrov yuboradi. Asinxron kodda bu
kutilmagan joyda xato beradi, shuning uchun maʼlumot ataylab, aniq joyda
yangilanadi.

**S: Fayl yozish `async` emas-ku — bu event loop'ni bloklamaydimi?**
Bloklaydi, qisman. `disk_file.write(chunk)` — sinxron amal. Lokal SSD'da
1 MB yozish juda tez (millisekundning ulushi), shuning uchun dars loyihasi
uchun bu maqbul. Katta yuklamada `aiofiles` yoki `run_in_threadpool`
ishlatiladi.

**S: `frozenset` nega, oddiy `set` emas?**
`frozenset` — oʻzgarmas toʻplam. Bu modul darajasidagi konstanta boʻlgani
uchun uni tasodifan oʻzgartirib qoʻyish imkonini yopadi. Tezligi bir xil.

**S: `mkdir` har safar chaqirilishi ortiqcha emasmi?**
`exist_ok=True` bilan bu deyarli bepul tekshiruv. Muqobili — ishga tushishda
bir marta yaratish, lekin unda papka qoʻlda oʻchirilsa yuklash buziladi.

**S: `delete_stored_file` xato boʻlsa nega `raise` qilmaydi?**
Chunki bu — asosiy amal emas, tozalash. Baza yozuvi allaqachon oʻchgan;
fayl oʻchmagani uchun foydalanuvchiga xato qaytarish uni chalkashtirardi.
Xato log'ga `error` darajasida yoziladi va keyin qoʻlda tekshirish mumkin.

**S: Ikki foydalanuvchi bir kitobga bir vaqtda rasm yuklasa nima boʻladi?**
Ikkalasi ham diskka yozadi, keyin biri ikkinchisidan keyin `commit` qiladi.
Bazada oxirgisining yoʻli qoladi, birinchisining fayli esa diskda yetim
boʻlib qoladi. Toʻliq himoya uchun qator darajasida qulf
(`SELECT ... FOR UPDATE`) kerak boʻlardi. Bizning miqyosda bu ehtimol juda
kichik.

---

## 15. Mashqlar

Oson:

1. Kichik `.png` yuklang va `find media -type f` bilan diskdagi nomga qarang.
   U original nomdan nimasi bilan farq qiladi va nega?
2. `.exe` yuklashga urinib, xabar matnini oʻqing. Xabarda ruxsat etilgan
   formatlar qayerdan kelyapti?
3. Bir kitobga ketma-ket ikkita rasm yuklang. Diskdagi fayllar soni
   qanchaligini tekshiring va nega shundayligini tushuntiring.
4. `MAX_IMAGE_SIZE_MB` ni 1 ga tushiring va 2 MB rasm yuklang. Diskda yarim
   yozilgan fayl qoldimi?

Oʻrta:

5. `_validate_extension` dagi `PurePosixPath(...).suffix` ni olib tashlab,
   `filename` ni toʻgʻridan-toʻgʻri ishlating. `filename="../../.env"` bilan
   nima boʻlishini **oldindan ayting**, keyin tekshiring. Soʻng kodni
   qaytaring.
6. `IMAGE_EXTENSIONS` ga `.gif` qoʻshing va ishlashini tekshiring. Yana
   qaysi joyni oʻzgartirish kerak boʻldi?
7. `save_upload` ga original fayl nomini bazaga yozishni qoʻshing:
   `Books` ga `image_original_name` ustuni va migratsiya. Nega bu nom diskda
   emas, bazada saqlanishi kerak?
8. `set_image` dagi tartibni buzing: eski faylni `commit` dan **oldin**
   oʻchiring. Keyin `commit` ni sunʼiy ravishda xato qildiring
   (`raise Exception` qoʻyib) va natijani koʻring.

Qiyin:

9. Magic bytes tekshiruvini qoʻshing: faylning birinchi 8 baytini oʻqib,
   PNG/JPEG imzosiga mos kelishini tekshiring. Kengaytma bilan mos
   kelmasa — `400`. Diqqat: tekshirgandan keyin `await upload.seek(0)`
   qilishni unutmang.
10. `Pillow` bilan yuklangan rasmdan 200×200 thumbnail yasang va uni
    `books/covers/thumbs/` ga saqlang. Sxemaga `thumb_url` qoʻshing.
11. Kitob faylini himoyalang: `media/` dan chiqarib, `GET
    /books/{id}/file/download` endpoint'i qiling. U aʼzoning shu kitobga
    faol ijarasi borligini tekshirib, `FileResponse` qaytarsin.
12. «Yetim» fayllarni topadigan skript yozing: `media/` dagi barcha
    fayllarni bazadagi yoʻllar bilan solishtirib, ishlatilmayotganlarini
    roʻyxatlasin. `--delete` bayrogʻi bilan oʻchirsin ham.
13. `save_upload` ni S3 ga oʻtkazing (`boto3` yoki MinIO). Servis va router
    qatlamiga **umuman tegmasdan** buni qila olasizmi? Agar yoʻq boʻlsa,
    interfeysning qaysi joyi diskka bogʻlanib qolgan?

---

## Qisqacha xulosa

* Fayl **diskda**, bazada esa faqat **nisbiy yoʻl** saqlanadi.
* Fayl `multipart/form-data` bilan yuboriladi; JSON + base64 — 33% ortiqcha
  hajm va keraksiz ish.
* `UploadFile` katta faylni oʻzi diskka tushiradi, `bytes` esa xotirada
  ushlab turadi.
* Foydalanuvchi bergan **nom ham, `Content-Type` ham, `Content-Length` ham**
  ishonchsiz. Nom UUID'dan yasaladi, format oq roʻyxat bilan tekshiriladi,
  hajm baytlab sanaladi.
* Amallar tartibi: **fayl → baza → eski faylni oʻchirish**. Bazada ortiqcha
  ishora emas, diskda ortiqcha fayl qolsin.
* Kaskad oʻchirish Python kodini chaqirmaydi — fayllarni qoʻlda hisobga
  oling.
* `StaticFiles` — dev uchun; prod'da nginx yoki CDN.
* URL bazada emas, `computed_field` bilan har javobda hisoblanadi.
