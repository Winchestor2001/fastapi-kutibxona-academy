# Keshlash va Redis

> Kutubxona API (`fastapi-kutibxona`) misolida.
> Bu hujjat dars materiali sifatida yozilgan: har bir mavzu avval nazariy,
> keyin loyihadagi haqiqiy kod bilan koʻrsatilgan. Oxirida savol-javob boʻlimi bor.

## Mundarija

1. [Kesh nima va u qaysi muammoni yechadi](#1-kesh-nima-va-u-qaysi-muammoni-yechadi)
2. [Kesh qayerlarda boʻladi](#2-kesh-qayerlarda-boʻladi)
3. [Redis bilan tanishuv](#3-redis-bilan-tanishuv)
4. [Keshlash strategiyalari](#4-keshlash-strategiyalari)
5. [Loyihaga Redis'ni ulash](#5-loyihaga-redisni-ulash)
6. [Kesh kaliti — eng koʻp xato qilinadigan joy](#6-kesh-kaliti--eng-koʻp-xato-qilinadigan-joy)
7. [Nimani saqlaymiz: obyekt emas, JSON](#7-nimani-saqlaymiz-obyekt-emas-json)
8. [`get_or_set` — oʻqish yoʻli](#8-get_or_set--oʻqish-yoʻli)
9. [Invalidatsiya — yozish yoʻli](#9-invalidatsiya--yozish-yoʻli)
10. [Kesh oʻlib qolsa nima boʻladi](#10-kesh-oʻlib-qolsa-nima-boʻladi)
11. [Amaliyot: `curl` va `redis-cli`](#11-amaliyot-curl-va-redis-cli)
12. [Tez-tez uchraydigan xatolar](#12-tez-tez-uchraydigan-xatolar)
13. [Savol-javob](#13-savol-javob)
14. [Mashqlar](#14-mashqlar)

---

## 1. Kesh nima va u qaysi muammoni yechadi

Kutubxona saytining bosh sahifasini tasavvur qiling: unda kitoblar roʻyxati
turadi. Kuniga ming kishi kirsa, `GET /books` ming marta bajariladi. Har safar
bir xil ish qilinadi:

```
so'rov -> FastAPI -> service -> repository -> SQL -> PostgreSQL -> diskdan o'qish
                                                          |
                                          har safar aynan bir xil natija
```

Kitoblar roʻyxati esa kuniga bir-ikki marta oʻzgaradi. Yaʼni bu ming soʻrovning
taxminan 998 tasi bazani **behuda** bezovta qiladi.

**Kesh** — bir marta hisoblangan natijani tez joyda saqlab qoʻyib, keyingi
soʻrovlarga oʻshani berish. Bizda «tez joy» — Redis, yaʼni operativ xotira.

| | Taxminiy vaqt |
|---|---|
| Operativ xotiradan oʻqish | ~100 nanosekund |
| Redis'dan tarmoq orqali oʻqish | ~0.2 millisekund |
| PostgreSQL'ga oddiy `SELECT` | ~2–20 millisekund |
| Murakkab `JOIN` + saralash | ~50–500 millisekund |

Sonlar taxminiy, lekin **tartibi** muhim: Redis bazadan oʻn baravar tez emas,
balki oʻn-yuz baravar tez.

Kesh ikki foyda beradi va ikkalasi ham qimmatli:

1. **Javob tezlashadi** — foydalanuvchi buni darrov sezadi.
2. **Bazadagi yuk kamayadi** — bu koʻpincha muhimroq. Baza — eng qimmat va eng
   qiyin kengaytiriladigan qism. Ilova serverini yana bitta qoʻshish oson,
   PostgreSQL'ni ikkiga boʻlish esa — alohida loyiha.

Buning evaziga bitta narsa toʻlanadi:

> **Kesh — bu har doim eskirish xavfi.** Bazadagi maʼlumot oʻzgardi, keshdagisi
> esa hali eski. Keshlashning butun murakkabligi ana shu bir jumlada.

Dasturchilar orasida mashhur gap bor (Phil Karlton):

> Kompyuter fanida ikkita qiyin masala bor: keshni bekor qilish va nomlarni
> tanlash.

Bu hazil emas. Keshni **toʻldirish** — oʻn qator kod. Keshni **oʻz vaqtida
tozalash** — loyihaning butun umri davomida oʻylab yuriladigan masala. Shuning
uchun bu darsning yarmi 9-boʻlimga tegishli.

---

## 2. Kesh qayerlarda boʻladi

«Kesh» degani faqat Redis emas. Bitta soʻrov yoʻlida kamida beshta kesh
uchraydi:

```
brauzer         CDN            nginx        ilova xotirasi      Redis
  |              |               |                |               |
  |-- Cache-Control            |                |               |
                 |-- chetdagi nusxa            |               |
                                |-- proxy_cache               |
                                                 |-- @lru_cache             |
                                                                 |-- bizning kesh
                                                                        |
                                                                    PostgreSQL
```

| Qayerda | Nimaga yaxshi | Kamchiligi |
|---|---|---|
| Brauzer (`Cache-Control`) | Soʻrov umuman yuborilmaydi | Nazorat sizda emas, tozalab boʻlmaydi |
| CDN | Statik fayllar, rasmlar | Dinamik maʼlumot uchun murakkab |
| Ilova xotirasi (`@lru_cache`) | Eng tez, bogʻliqliksiz | Har bir jarayonda **alohida** nusxa |
| Redis / Memcached | Barcha jarayonlar uchun **umumiy** | Qoʻshimcha xizmat, tarmoq |

Bizga aynan Redis kerak, chunki ilova bir nechta jarayonda ishlaydi:

```bash
uvicorn src.main:app --workers 4
```

Toʻrtta worker — toʻrtta alohida Python jarayoni. `@lru_cache` ishlatsak, toʻrtta
mustaqil kesh boʻladi: kitob oʻzgarganda birinchi worker oʻz keshini tozalaydi,
qolgan uchtasi eski maʼlumotni berishda davom etadi. Redis esa hammasidan
tashqarida turadi va toʻrtalasiga bitta haqiqatni koʻrsatadi.

> **Nima uchun bu muhim?** Bir jarayonli `uvicorn` bilan test qilganda
> `@lru_cache` mukammal ishlaydi. Muammo faqat prod'da, `--workers 4` bilan
> boshlanadi va uni tushunish qiyin: foydalanuvchi sahifani yangilaydi, maʼlumot
> gohida yangi, gohida eski chiqadi.

---

## 3. Redis bilan tanishuv

Redis — xotirada ishlaydigan **kalit-qiymat** (key-value) ombori. Uni oddiy
lugʻat (`dict`) deb tasavvur qiling, faqat u alohida dastur boʻlib ishlaydi va
unga tarmoq orqali murojaat qilinadi.

### 3.1. Oʻrnatish va ishga tushirish

macOS (Homebrew):

```bash
brew install redis
brew services start redis     # fonda doim ishlab tursin
redis-cli ping                # -> PONG
```

Ubuntu:

```bash
sudo apt install redis-server
sudo systemctl start redis-server
redis-cli ping
```

Docker (hech narsa oʻrnatmasdan):

```bash
docker run -d --name redis -p 6379:6379 redis:8-alpine
```

`6379` — Redis'ning standart porti.

### 3.2. Asosiy buyruqlar

`redis-cli` ni ochib, oʻzingiz sinab koʻring:

```
127.0.0.1:6379> SET salom "dunyo"
OK
127.0.0.1:6379> GET salom
"dunyo"
127.0.0.1:6379> EXISTS salom
(integer) 1
127.0.0.1:6379> DEL salom
(integer) 1
127.0.0.1:6379> GET salom
(nil)
```

Kesh uchun eng muhim qismi — **muddat**:

```
127.0.0.1:6379> SET kalit "qiymat" EX 60
OK
127.0.0.1:6379> TTL kalit
(integer) 57
127.0.0.1:6379> TTL kalit
(integer) 41
```

`EX 60` — «bu yozuv 60 soniya yashasin». `TTL` (time to live) — necha soniya
qolganini koʻrsatadi. Muddat tugagach Redis kalitni **oʻzi** oʻchiradi.

`TTL` ning maxsus javoblari:

| Javob | Maʼnosi |
|---|---|
| `n > 0` | Shuncha soniya qoldi |
| `-1` | Kalit bor, lekin muddati yoʻq (abadiy) |
| `-2` | Bunday kalit yoʻq |

### 3.3. Redis nimasi bilan boshqacha

* **Maʼlumot xotirada.** Shuning uchun tez, shuning uchun ham sigʻimi cheklangan
  va qimmat. Redis'ga «bazaning nusxasi» sifatida qaralmaydi.
* **Bir oqimli** (single-threaded). Buyruqlar navbat bilan bajariladi. Shuning
  uchun sekin buyruq butun Redis'ni ushlab qoladi — 9.3-boʻlimda buni koʻramiz.
* **Maʼlumot yoʻqolishi mumkin.** Redis'ni qayta ishga tushirsangiz, kesh
  boʻshaydi va bu **normal**. Redis'da faqat qayta hisoblash mumkin boʻlgan
  narsa saqlanadi. Foydalanuvchining yagona nusxadagi maʼlumotini emas.

> **Nima uchun bu muhim?** «Kesh yoʻqolsa nima boʻladi?» degan savolga javob
> «hech narsa, sekinlashadi, xolos» boʻlishi kerak. Agar javob «ilova buziladi»
> boʻlsa — siz keshdan emas, bazadan foydalanayotgan boʻlasiz.

---

## 4. Keshlash strategiyalari

Kesh bilan bazani sinxron ushlashning bir nechta usuli bor.

### 4.1. Cache-aside (lazy loading) — bizning tanlovimiz

Ilova keshni **oʻzi** boshqaradi:

```
                    +-----------+
   1. so'rov  --->  |  Ilova    |
                    +-----------+
                       |     ^
        2. keshdan so'ra|     | 3. bo'sh (miss)
                       v     |
                    +-----------+
                    |   Redis   |
                    +-----------+
                       ^
        5. keshga yoz  |     4. bazadan o'qi
                       |          |
                    +-----------+ v
                    | PostgreSQL |
                    +-----------+
```

Nomi shundan: kesh bazaning **yonida** (aside) turadi, ular bir-birini
bilmaydi. Kesh boʻsh boʻlsa — bu «miss», bor boʻlsa — «hit».

Afzalligi: sodda, tushunarli, kesh oʻchsa ham ilova ishlaydi.
Kamchiligi: birinchi soʻrov har doim sekin (*cold start*) va toʻldirish/tozalash
kodini oʻzingiz yozasiz.

### 4.2. Read-through / write-through

Ilova faqat kesh bilan gaplashadi, kesh esa bazaga oʻzi boradi. Yozishda ham
shunday: avval keshga, kesh esa bazaga.

Afzalligi: ilova kodida kesh mantigʻi umuman yoʻq.
Kamchiligi: buning uchun maxsus kutubxona yoki qatlam kerak, yozish sekinlashadi.

### 4.3. Write-behind (write-back)

Yozuv keshga tushadi va bazaga **keyinroq**, toʻplam-toʻplam yoziladi.
Juda tez, lekin Redis oʻchsa maʼlumot yoʻqoladi. Bank tranzaksiyasi uchun
mutlaqo yaramaydi.

### 4.4. Taqqoslash

| Strategiya | Kim boshqaradi | Qachon ishlatiladi |
|---|---|---|
| **Cache-aside** | Ilova | Koʻp oʻqiladigan, kam yoziladigan maʼlumot ✅ |
| Read-through | Kesh qatlami | Bir xil naqsh koʻp joyda takrorlanganda |
| Write-through | Kesh qatlami | Kesh doim yangi boʻlishi shart boʻlsa |
| Write-behind | Kesh qatlami | Juda koʻp yozuv, yoʻqotishga toqat qilinsa |

Biz **cache-aside** ni tanladik: u eng tarqalgan, eng sodda va oʻqishga
yoʻnaltirilgan API uchun aynan mos.

---

## 5. Loyihaga Redis'ni ulash

### 5.1. Kutubxona

```bash
pip install redis
```

`redis` paketi ichida asinxron variant ham bor — `redis.asyncio`. FastAPI
asinxron boʻlgani uchun aynan shu kerak: sinxron mijoz butun event loop'ni
ushlab qolib, tezlik uchun qoʻshgan keshimiz sekinlik manbaiga aylanardi.

### 5.2. Sozlamalar

```python
# src/config.py

REDIS_HOST: str = "localhost"
REDIS_PORT: int = 6379
REDIS_DB: int = 0
REDIS_PASSWORD: str | None = None

CACHE_ENABLED: bool = True
CACHE_TTL_SECONDS: int = 60

@property
def redis_dsn(self) -> str:
    """`redis://[:parol@]host:port/db` ko'rinishidagi ulanish satri."""
    auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
    return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
```

Eʼtibor bering: bu maydonlarning **hammasida default qiymat bor**. Bu ataylab
qilingan. `DB_HOST` da default yoʻq — u boʻlmasa ilova umuman ishlay olmaydi.
Kesh esa — qoʻshimcha qatlam, `.env` da bir soʻz yozilmasa ham loyiha ishga
tushishi kerak.

`REDIS_DB` — Redis ichidagi raqamlangan boʻlim (0 dan 15 gacha). Bitta Redis
serverida bir nechta loyiha ishlayotgan boʻlsa, ular turli raqam olishi mumkin.
Ammo ishonchli yechim bu emas, balki 6.3-boʻlimdagi prefiks.

`CACHE_ENABLED` — keshni butunlay oʻchirish kaliti. «Muammo keshdanmi yoki
kodmi?» degan savolga javobni bir daqiqada beradi.

### 5.3. Ulanish

```python
# src/core/cache.py

_redis: Redis | None = None


def get_redis() -> Redis:
    """Umumiy Redis ulanishini qaytaradi (birinchi chaqiruvda yaratadi)."""
    global _redis

    if _redis is None:
        _redis = Redis.from_url(settings.redis_dsn, decode_responses=True)

    return _redis
```

Ikkita nozik nuqta bor.

**Nega bitta obyekt?** Har soʻrovda yangi ulanish ochish — qimmat. `redis-py`
ichida ulanishlar puli (connection pool) bor: bitta `Redis` obyekti bir nechta
TCP ulanishni oʻzi boshqaradi va bir vaqtda kelgan soʻrovlarni ular orasida
taqsimlaydi. Shuning uchun bitta nusxa yetarli va u koʻp soʻrovlar uchun
xavfsiz.

**`decode_responses=True` nima qiladi?** Redis maʼlumotni bayt sifatida
saqlaydi. Bu parametrsiz `await redis.get(key)` bizga `b'{"id": 1}'` beradi va
har safar `.decode()` yozishga toʻgʻri kelardi. `True` bilan darrov `str`
qaytadi.

### 5.4. Hayot sikli

```python
# src/main.py

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Kutubxona API ishga tushdi")

    await ping_redis()

    yield

    await close_redis()

    logger.info("Kutubxona API to'xtatildi")
```

`lifespan` — ilova ishga tushganda va toʻxtaganda bir martadan bajariladigan
kod. `yield` gacha — ishga tushish, keyin — toʻxtash.

`ping_redis()` **xato koʻtarmaydi**:

```python
# src/core/cache.py

async def ping_redis() -> bool:
    if not settings.CACHE_ENABLED:
        logger.info("Kesh o'chirilgan (CACHE_ENABLED=False)")
        return False

    try:
        await get_redis().ping()
    except RedisError as exc:
        # Bu — xato emas, ogohlantirish: ilova keshsiz ham ishlaydi.
        logger.warning("Redis'ga ulanib bo'lmadi, kesh ishlamaydi: %s", exc)
        return False

    logger.info("Redis'ga ulanildi: %s", settings.redis_dsn)
    return True
```

Redis ishlamayotgan boʻlsa, logda ogohlantirish qoladi va ilova ishlashda davom
etadi. Bu — 10-boʻlimdagi asosiy tamoyilning birinchi koʻrinishi.

Toʻgʻri ishga tushgan ilovaning logi shunday boʻladi:

```
2026-08-20 20:21:39 [INFO]|[21662]| src.main: Kutubxona API ishga tushdi
2026-08-20 20:21:39 [INFO]|[21662]| src.core.cache: Redis'ga ulanildi: redis://localhost:6379/0
INFO:     Application startup complete.
```

---

## 6. Kesh kaliti — eng koʻp xato qilinadigan joy

### 6.1. Kalit nimadan iborat boʻlishi kerak

Qoida bitta va u juda qatʼiy:

> **Javobga taʼsir qiladigan har bir narsa kalitda boʻlishi shart.**

`GET /books` endpoint'ining uchta filtri bor: `q`, `author_id`, `is_available`.
Agar kalit shunchaki `books:list` boʻlsa, mana shu holat yuz beradi:

```
1) GET /books?q=alisher   -> bazadan 1 ta kitob   -> keshga "books:list" nomi bilan yozildi
2) GET /books             -> keshda "books:list" bor! -> foydalanuvchi butun
                             katalog o'rniga bitta kitobni ko'radi
```

Bu — xayoliy misol emas, keshdagi eng koʻp uchraydigan xato. Shuning uchun
kalit filtrlar bilan birga yasaladi:

```python
# src/api/v1/routers/book.py

return await get_or_set(
    key=build_key(BOOKS_PREFIX, "list", q, author_id, is_available),
    ...
)
```

### 6.2. `build_key` va `None` muammosi

```python
# src/core/cache.py

def build_key(prefix: str, *parts: Any) -> str:
    """Kesh kalitini yasaydi: `books:detail:12`."""
    tail = ":".join("-" if part is None else str(part) for part in parts)
    return f"{prefix}:{tail}" if tail else prefix
```

Natijada quyidagi kalitlar hosil boʻladi:

| Soʻrov | Kalit |
|---|---|
| `GET /books` | `books:list:-:-:-` |
| `GET /books?q=alisher` | `books:list:alisher:-:-` |
| `GET /books?author_id=3&is_available=true` | `books:list:-:3:True` |
| `GET /books/12` | `books:detail:12` |

`None` nega `-` ga almashtiriladi? Chunki `str(None)` `"None"` boʻladi va
`?q=None` deb yozgan foydalanuvchi bilan umuman filtr bermagan foydalanuvchi
bitta kalitga tushib qolardi. `-` esa soʻrovda uchramaydigan belgi.

`:` bilan ajratish — Redis'dagi umumiy kelishuv. U kalitlarni «papka» kabi
guruhlaydi va bu 9-boʻlimda juda asqotadi.

### 6.3. Amaliy maslahat: loyiha prefiksi

Bizda kalitlar `books:` va `authors:` bilan boshlanadi. Katta loyihalarda
ularning oldiga yana bir qatlam qoʻshiladi:

```
kutibxona:prod:books:detail:12
kutibxona:dev:books:detail:12
```

Sabab — bir Redis serveri koʻpincha bir nechta loyiha va muhitga xizmat
qiladi. Prefikssiz `dev` muhitidagi test `prod` keshini buzishi mumkin.
Bizning loyihada bu qatlam yoʻq, chunki dars uchun ortiqcha; lekin haqiqiy
serverga chiqarayotganda birinchi qoʻshiladigan narsa — shu.

---

## 7. Nimani saqlaymiz: obyekt emas, JSON

Redis'ga Python obyektini bevosita yozib boʻlmaydi — u faqat satr va bayt
biladi. Demak, ORM obyektini avval matnga aylantirish kerak
(*serializatsiya*), keyin qaytarib oʻqish (*deserializatsiya*).

### 7.1. Nega `pickle` emas

`pickle` — Python obyektini baytga aylantiradigan standart modul. Kesh uchun
u ishlatilmaydi:

* `pickle` ni oʻqish — **kod bajarish** degani. Redis'ga birov kirib qiymatni
  almashtirsa, sizning serveringizda uning kodi ishlaydi;
* natijani faqat Python oʻqiy oladi;
* sinf tuzilishi oʻzgarsa, eski yozuvlar buziladi va xatosi tushunarsiz boʻladi.

JSON esa oddiy matn: `redis-cli` da koʻzingiz bilan koʻrasiz, boshqa til ham
oʻqiy oladi, xavfli tomoni yoʻq.

### 7.2. `TypeAdapter`

Pydantic sxemasi bor, lekin `list[BookDetailSchema]` — sxema emas, oddiy
tip. Uni ham JSON'ga aylantirish uchun `TypeAdapter` ishlatiladi:

```python
# src/api/v1/routers/book.py

# Adapter — pydantic sxemasi ustidagi "tarjimon": ORM obyektini sxemaga,
# sxemani keshga yoziladigan JSON'ga va aksincha o'giradi. Uni yasash
# qimmat, shuning uchun modul yuklanganda bir marta tayyorlanadi va
# har bir so'rovda qayta ishlatiladi.
book_adapter = TypeAdapter(BookDetailSchema)
book_list_adapter = TypeAdapter(list[BookDetailSchema])
```

Adapter uchta ish qiladi:

| Metod | Nima qiladi |
|---|---|
| `validate_python(obj, from_attributes=True)` | ORM obyektidan sxema yasaydi |
| `dump_json(value)` | Sxemani JSON baytga aylantiradi (keshga yozish uchun) |
| `validate_json(raw)` | Keshdagi JSON'dan sxemani tiklaydi |

`from_attributes=True` shart, chunki `Books` — dict emas, SQLAlchemy obyekti.
Bu bayroqsiz pydantic uning maydonlarini koʻrmaydi.

### 7.3. Nima uchun ORM obyektini emas, sxemani saqlaymiz

ORM obyekti sessiyaga bogʻlangan: uning ichida bazaga ulanish holati, yuklanmagan
bogʻlanishlar (`lazy load`) bor. Bunday obyektni saqlab, keyin boshqa soʻrovda
tiklash — muammolar zanjiri.

Sxema esa — sof maʼlumot. Aynan mijozga ketadigan koʻrinish. Shuning uchun
keshga aynan javob sxemasi yoziladi va keshdan oʻqilgan javob bazadan
oʻqilganidan **bir belgi ham** farq qilmaydi.

---

## 8. `get_or_set` — oʻqish yoʻli

Bu — modulning yuragi. Toʻliq keltiramiz va boʻlaklab koʻrib chiqamiz.

```python
# src/core/cache.py

async def get_or_set(
    key: str,
    adapter: TypeAdapter[T],
    loader: Callable[[], Awaitable[Any]],
    ttl: int | None = None,
) -> T:
    if not settings.CACHE_ENABLED:
        return adapter.validate_python(await loader(), from_attributes=True)

    redis = get_redis()

    try:
        cached = await redis.get(key)
    except RedisError as exc:
        # Kesh o'qilmadi — bu javobning sekinlashishi, xato emas.
        logger.warning("Keshdan o'qib bo'lmadi (%s): %s", key, exc)
        cached = None

    if cached is not None:
        try:
            value = adapter.validate_json(cached)
        except ValueError as exc:
            # Keshda eski tuzilishdagi ma'lumot qolib ketgan bo'lishi mumkin
            # (masalan, sxemaga yangi maydon qo'shilgan). Bunday yozuvni
            # o'chirib, bazadan qaytadan o'qiymiz.
            logger.warning("Keshdagi yozuv sxemaga mos emas (%s): %s", key, exc)
            await delete(key)
        else:
            logger.debug("Kesh topildi: %s", key)
            return value

    logger.debug("Keshda yo'q, bazadan o'qiladi: %s", key)

    value = adapter.validate_python(await loader(), from_attributes=True)

    try:
        await redis.set(
            key,
            adapter.dump_json(value),
            ex=ttl or settings.CACHE_TTL_SECONDS,
        )
    except RedisError as exc:
        logger.warning("Keshga yozib bo'lmadi (%s): %s", key, exc)

    return value
```

### 8.1. `loader` nega funksiya

Router'da chaqiruv shunday koʻrinadi:

```python
# src/api/v1/routers/book.py

return await get_or_set(
    key=build_key(BOOKS_PREFIX, "list", q, author_id, is_available),
    adapter=book_list_adapter,
    # `loader` — kesh bo'sh bo'lgandagina chaqiriladi. Shuning uchun u
    # darrov bajariladigan chaqiruv emas, `lambda` ichiga o'ralgan.
    loader=lambda: service.get_all(
        session=session,
        q=q,
        author_id=author_id,
        is_available=is_available,
    ),
)
```

Agar `lambda` boʻlmasa va biz `loader=await service.get_all(...)` yozsak,
bazadan oʻqish **har safar** bajarilgan boʻlardi — keshga qaramasdan. Yaʼni
kesh butunlay maʼnosini yoʻqotardi, lekin kod «ishlayotgandek» koʻrinardi.
`lambda` — «buni hozir emas, kerak boʻlganda bajar» degani.

### 8.2. Buzilgan yozuvni tozalash

`validate_json` xato berishi mumkin: bugun sxemaga yangi maydon qoʻshildi,
keshda esa kechagi tuzilish yotibdi. Bunda 500 qaytarish notoʻgʻri boʻlardi —
maʼlumot bazada bor-ku. Shuning uchun buzilgan yozuv oʻchiriladi va bazadan
qayta oʻqiladi.

Amalda bu deploy'dan keyingi bir necha soniya davom etadi: TTL tugagach eski
yozuvlar oʻzi ham yoʻqoladi.

### 8.3. Nega xato keshlanmaydi

Kitob topilmasa, `loader` `NotFoundError` koʻtaradi va u `get_or_set` dan
oʻtib ketadi — keshga hech narsa yozilmaydi. Bu ataylab:

```python
# src/api/v1/routers/book.py

"""ID bo'yicha kitob. Topilmasa — 404.

Kitob topilmaganda `loader` `NotFoundError` ko'taradi va keshga hech
narsa yozilmaydi — "mavjud emas" degan javobni keshlash noto'g'ri
bo'lardi: kitob keyingi soniyada qo'shilishi mumkin.
"""
```

Buning teskari tomoni ham bor: mavjud boʻlmagan ID bilan minglab soʻrov
kelsa, har biri bazaga tushadi (*cache penetration*). Katta loyihalarda buni
qisqa TTL bilan «yoʻq» degan belgini keshlab hal qilishadi. Bizning
miqyosda bu ortiqcha murakkablik.

---

## 9. Invalidatsiya — yozish yoʻli

Kesh toʻldirildi. Endi eng qiyin savol: uni **qachon** tozalash kerak?

### 9.1. Ikki yoʻl: TTL va aniq tozalash

**TTL** — «60 soniyadan keyin oʻzi oʻchadi». Sodda va ishonchli, lekin
foydalanuvchi kitob qoʻshgandan keyin uni roʻyxatda koʻrmasligi mumkin.

**Aniq tozalash** — maʼlumot oʻzgarganda darrov oʻchirish. Toʻgʻri, lekin
bir joyni unutsangiz — foydalanuvchi eskirgan maʼlumotni **cheksiz** koʻradi.

Toʻgʻri yechim — ikkalasi birga. TTL — himoya toʻri: qayerdadir tozalashni
unutgan boʻlsak ham, eskirish 60 soniyadan oshmaydi.

### 9.2. Prefiks boʻyicha tozalash

```python
# src/core/cache.py

async def invalidate(prefix: str) -> None:
    """Berilgan prefiksdagi barcha kesh yozuvlarini o'chiradi."""
    if not settings.CACHE_ENABLED:
        return

    redis = get_redis()
    removed = 0

    try:
        async for key in redis.scan_iter(match=f"{prefix}:*", count=100):
            await redis.delete(key)
            removed += 1
    except RedisError as exc:
        logger.warning("Keshni tozalab bo'lmadi (%s): %s", prefix, exc)
        return

    if removed:
        logger.info("Kesh tozalandi: %s (%s ta yozuv)", prefix, removed)
```

Nega butun boʻlim tozalanadi? 12-raqamli kitob oʻzgarganda `books:detail:12`
ni oʻchirish oson. Ammo u qaysi roʻyxatlarga kirgan? `books:list:-:-:-` ga
albatta, `books:list:alisher:-:-` ga — sarlavhasiga qarab, `books:list:-:3:True`
ga — muallifi va holatiga qarab. Buni hisoblash mumkin, lekin har bir yangi
filtr bilan bu hisob murakkablashadi va bir kun xato qiladi.

Butun boʻlimni tozalash esa **har doim toʻgʻri**. Evaziga bir necha soʻrov
bazadan oʻqiydi — arzon narx.

### 9.3. `KEYS` emas, `SCAN`

Bu — Redis'dagi klassik xato. `KEYS books:*` bir qarashda aynan kerakli ishni
qiladi, lekin:

> Redis bir oqimli. `KEYS` butun bazani **bitta buyruq ichida** koʻrib
> chiqadi va shu vaqt davomida Redis boshqa hech kimga javob bermaydi.
> Million kalit boʻlsa — bir necha yuz millisekundlik toʻliq toʻxtash.
> Butun sayt.

`SCAN` esa kursor bilan ishlaydi: har chaqiruvda bir necha oʻnlab kalit
qaytaradi va oradan boshqa soʻrovlar oʻtib ketaveradi. `scan_iter` — shu
sikl ustidagi qulay oʻram, `count=100` esa bir qadamdagi taxminiy hajm.

Buning evaziga `SCAN` kafolatlarni biroz yumshatadi: aylanish davomida
qoʻshilgan kalitni koʻrmasligi mumkin. Kesh uchun bu muammo emas.

### 9.4. Invalidatsiya qayerda turadi

Loyihada aniq taqsimot bor:

```
router      -> keshdan O'QIYDI      (get_or_set)
service     -> keshni TOZALAYDI     (invalidate)
```

Sababi mantiqiy: kesh oʻqish javob sxemasi maʼlum boʻlgan joyda qulay, tozalash
esa maʼlumot **oʻzgargan** joyda. Maʼlumot faqat servisda oʻzgaradi.

```python
# src/services/book_service.py

logger.info(
    "Kitob yangilandi: id=%s maydonlar=%s", book_id, sorted(update_data)
)

await invalidate(BOOKS_PREFIX)
```

### 9.5. Eng nozik joy: begona boʻlimga taʼsir

Baʼzi amallar bir emas, ikkita boʻlimni eskirtiradi. Bularni koʻrmaslik oson:

**Muallif oʻchirilganda** kaskad bilan uning kitoblari ham oʻchadi:

```python
# src/services/author_service.py

# Muallif bilan birga uning kitoblari ham o'chdi (kaskad), shuning
# uchun kitoblar keshi ham eskirdi. Buni unutish oson va oqibati
# noxush bo'ladi: ro'yxatda mavjud bo'lmagan kitoblar ko'rinib
# turadi, ularni ochganda esa 404 chiqadi.
await invalidate(AUTHORS_PREFIX)
await invalidate(BOOKS_PREFIX)
```

**Ijara berilganda yoki qaytarilganda** kitobning `is_available` maydoni
oʻzgaradi — yaʼni `LoanService` ham `books:` keshini tozalashi shart. Bu ayniqsa
sezilarli, chunki `GET /books?is_available=true` roʻyxati aynan shu maydonga
tayanadi.

> **Nima uchun bu muhim?** Keshni tozalashni unutish — kompilyator ham,
> testlar ham koʻrmaydigan xato. U faqat foydalanuvchining «nega oʻzgarishim
> koʻrinmayapti?» degan shikoyati bilan bilinadi. Shuning uchun har bir yangi
> yozuv amali yozilganda beriladigan savol: **bu oʻzgarish qaysi keshlarni
> eskirtiradi?**

---

## 10. Kesh oʻlib qolsa nima boʻladi

Butun modul bitta qoidaga boʻysunadi:

> **Kesh ishlamay qolsa, ilova ishlashda davom etadi.**

Shuning uchun har bir Redis chaqiruvi `RedisError` uchun himoyalangan va
`except` blokida `raise` emas, `logger.warning` turadi:

| Qayerda uzildi | Nima boʻladi |
|---|---|
| `ping` (ishga tushishda) | Log'da ogohlantirish, ilova ishga tushadi |
| `get` (oʻqish) | `cached = None` — bazadan oʻqiladi |
| `set` (yozish) | Javob baribir qaytadi, keyingi soʻrov yana bazadan oʻqiydi |
| `scan`/`delete` (tozalash) | Eskirgan yozuv TTL tugaguncha qoladi |

Buni tekshirish oson:

```bash
brew services stop redis
curl http://127.0.0.1:8888/books      # javob keladi, faqat sekinroq
```

Log'da esa:

```
[WARNING] src.core.cache: Keshdan o'qib bo'lmadi (books:list:-:-:-): Error 61 connecting to localhost:6379. Connection refused.
```

Bu yondashuv **graceful degradation** — «yumshoq ishdan chiqish» deyiladi:
tizim imkoniyatining bir qismini yoʻqotadi, lekin butunlay toʻxtamaydi.

Teskarisi ham boʻladi va u xavfli: kesh «majburiy» qilib qoʻyilsa, Redis
oʻchishi butun API ni oʻchiradi. Kesh — tezlik uchun qoʻshimcha, uni tizimning
tayanchiga aylantirmaslik kerak.

---

## 11. Amaliyot: `curl` va `redis-cli`

Serverni ishga tushiring va ikkita terminal oching. Ikkinchisida:

```bash
redis-cli monitor
```

`MONITOR` — Redis'ga kelayotgan **hamma** buyruqni jonli koʻrsatadi. Kesh
qanday ishlashini oʻz koʻzingiz bilan koʻrish uchun eng yaxshi asbob.

### 11.1. Birinchi va ikkinchi soʻrov

```bash
curl -s -w "\n%{time_total}s\n" http://127.0.0.1:8888/books
curl -s -w "\n%{time_total}s\n" http://127.0.0.1:8888/books
```

`monitor` oynasida:

```
"GET" "books:list:-:-:-"        <- birinchi so'rov: bo'sh
"SET" "books:list:-:-:-" "[...]" "EX" "60"
"GET" "books:list:-:-:-"        <- ikkinchi so'rov: topildi, SET yo'q
```

Ilova logida (`LOG_LEVEL=DEBUG` boʻlsa):

```
[DEBUG] src.core.cache: Keshda yo'q, bazadan o'qiladi: books:list:-:-:-
[DEBUG] src.core.cache: Kesh topildi: books:list:-:-:-
```

### 11.2. Kalitlarni koʻrish

```bash
redis-cli --scan --pattern 'books:*'
```

```
books:list:-:-:-
books:detail:1
```

Qiymatning oʻzi va qolgan muddati:

```bash
redis-cli GET "books:detail:1"
redis-cli TTL "books:detail:1"
```

### 11.3. Invalidatsiyani tekshirish

```bash
# 1. Ro'yxatni keshga tushiramiz
curl -s http://127.0.0.1:8888/books > /dev/null
redis-cli --scan --pattern 'books:*'        # kalitlar bor

# 2. Kitob qo'shamiz
curl -s -X POST http://127.0.0.1:8888/books \
     -H "Authorization: Bearer $TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"title": "Yangi kitob", "author_id": 1}' > /dev/null

# 3. Kalitlar yo'qolgan bo'lishi kerak
redis-cli --scan --pattern 'books:*'        # bo'sh
```

Uchinchi qadamda kalit qolib ketsa — servisda `invalidate` chaqirilmagan.

### 11.4. Keshni oʻchirib koʻrish

```bash
# .env
CACHE_ENABLED=False
```

Ilova qayta ishga tushirilgach `monitor` oynasida hech narsa koʻrinmaydi.
Javoblar esa oʻzgarmaydi — faqat sekinroq. Aynan shunday boʻlishi kerak:
kesh javob **mazmuniga** taʼsir qilmaydi.

---

## 12. Tez-tez uchraydigan xatolar

**1. Filtr kalitga qoʻshilmagan.** Eng koʻp uchraydigani, 6.1-boʻlimga qarang.

**2. Foydalanuvchiga bogʻliq maʼlumot umumiy kalit bilan keshlangan.**

```python
# XATO
key = "profile"                       # hamma bir xil profilni ko'radi
# TO'G'RI
key = build_key("profile", member_id)
```

Bu xatoning oqibati oddiy eskirish emas — **maʼlumot sizishi**. Bizning
loyihada shu sababdan `/members/me` keshlanmagan.

**3. Keshga parol yoki token tushib qolgan.** Redis'da maʼlumot ochiq
matnda yotadi va koʻpincha uning parolisiz. Nima keshlanayotganini bilib
turing.

**4. Kalitga token qoʻshilgan.** `build_key("books", token)` — har bir
foydalanuvchida yangi kalit, yaʼni kesh hech qachon topilmaydi va Redis
axlat bilan toʻlib boradi.

**5. TTL umuman qoʻyilmagan.** `SET` ni `EX` siz yozsangiz, yozuv abadiy
qoladi. Bir joyda tozalashni unutsangiz — eskirgan maʼlumot bir necha oy
yashaydi. Redis xotirasi ham asta-sekin toʻladi.

**6. `KEYS` ishlatilgan.** 9.3-boʻlim. Kichik bazada sezilmaydi, oʻsgach
xizmatni toʻxtatadi.

**7. Kesh «majburiy» qilingan.** Redis oʻchganda 500 qaytarish — keshni
tizimning zaif nuqtasiga aylantirish.

**8. Thundering herd.** Ommabop kalitning muddati tugagan onda yuzta soʻrov
birdan kelsa, yuztasi ham bazaga tushadi (*cache stampede*). Yechimlar:
qulf (lock) bilan faqat bittasini bazaga qoʻyish yoki TTL ga tasodifiy
qoʻshimcha berish (`60 + random(0, 10)`). Bizning miqyosda bu shart emas,
lekin nomini bilib qoʻyish foydali.

**9. Hamma narsa keshlangan.** Kesh — universal yechim emas. Kam soʻraladigan
yoki tez-tez oʻzgaradigan maʼlumotni keshlash faqat murakkablik qoʻshadi.
Qoida: **avval oʻlchang, keyin keshlang.**

---

## 13. Savol-javob

### Umumiy

**S: Qaysi endpoint'ni keshlash kerak?**
Uchta shart birga bajarilsa: (1) tez-tez soʻraladi, (2) kam oʻzgaradi,
(3) hamma uchun bir xil javob beradi. Bizda bunga `GET /books` va
`GET /authors` toʻgʻri keladi. `GET /members/me` — uchinchi shartni
bajarmaydi, `GET /loans` — ikkinchisini.

**S: TTL ni qanday tanlayman?**
«Foydalanuvchi qancha vaqt eskirgan maʼlumot koʻrsa toqat qilamiz?» degan
savolga javob bering. Kutubxona katalogi uchun 60 soniya — koʻp. Valyuta
kursi uchun — juda koʻp. Blog maqolasi uchun — juda kam.

**S: Kesh qancha foyda berdi, buni qanday oʻlchayman?**
`INFO stats` da `keyspace_hits` va `keyspace_misses` bor. Ularning nisbati —
*hit rate*. 80% dan yuqori — yaxshi natija; 20% — kesh deyarli ishlamayapti,
kalit tanlashda xato bor.

```bash
redis-cli INFO stats | grep keyspace
```

**S: `POST` yoki `PATCH` javobini keshlash mumkinmi?**
Yoʻq. Kesh faqat **oʻzgartirmaydigan** (`GET`) soʻrovlar uchun. Yozuv amali
har safar bajarilishi shart.

### Redis

**S: Redis oʻchsa keshdagi maʼlumot yoʻqoladimi?**
Standart sozlamada — asosan ha (RDB bilan qisman saqlanadi). Kesh uchun bu
muammo emas: maʼlumot bazadan qayta oʻqiladi. Redis'ni maʼlumotlar bazasi
sifatida ishlatmoqchi boʻlsangiz — AOF ni yoqish kerak, lekin bu boshqa
mavzu.

**S: Xotira toʻlib qolsa nima boʻladi?**
`maxmemory` va `maxmemory-policy` sozlamalariga bogʻliq. Kesh uchun odatiy
tanlov — `allkeys-lru`: joy tugaganda eng uzoq vaqt ishlatilmagan kalitlar
oʻchiriladi. Standart `noeviction` esa yozishni rad eta boshlaydi.

**S: Redis va Memcached — qaysi biri?**
Memcached sodda va faqat satr saqlaydi. Redis'da esa maʼlumot turlari
(`list`, `set`, `hash`, `sorted set`), TTL, navbat, `pub/sub` bor. Yangi
loyihada odatda Redis tanlanadi — bir xil ishni bajaradi, ustiga imkoniyati
koʻproq.

**S: `SCAN` hamma kalitni topishiga kafolat bormi?**
Aylanish boshida mavjud boʻlgan va oxirigacha turgan kalitlar — ha. Aylanish
davomida qoʻshilganlari — kafolatlanmaydi. Kesh uchun bu yetarli.

**S: Nima uchun `db=0`?**
Bu — Redis ichidagi boʻlim raqami. Bizga bittasi yetadi. Bir serverda bir
nechta loyiha boʻlsa, alohida raqam berish mumkin, lekin ishonchliroq yoʻl —
kalitlarga loyiha prefiksini qoʻshish (6.3-boʻlim). Redis Cluster'da esa
`db` umuman yoʻq, faqat 0.

### Loyiha kodi

**S: Nega `get_or_set` router'da, `invalidate` servisda?**
Oʻqish javob sxemasini talab qiladi — u router'da maʼlum. Tozalash esa
maʼlumot oʻzgargan joyda kerak — u faqat servisda oʻzgaradi. Bu chegara
qatʼiy saqlangan: servis qatlami `TypeAdapter` ni umuman bilmaydi.

**S: `TypeAdapter` ni nega har soʻrovda yasamaymiz?**
Uni yasash — sxemani tahlil qilib, tez ishlaydigan validator qurish degani.
Bu qimmat amal. Modul yuklanganda bir marta bajarilsa yetadi, keyin obyekt
faqat oʻqish uchun ishlatiladi.

**S: `lambda` oʻrniga `functools.partial` boʻladimi?**
Ha, farqi yoʻq: `partial(service.get_all, session=session, q=q, ...)`.
`lambda` qisqaroq va bu yerda tanlov didga bogʻliq.

**S: Kesh ORM obyektini qaytaradimi yoki sxemami?**
Har doim sxema. Bazadan oʻqilganda ham `adapter.validate_python(...)` orqali
sxemaga aylantiriladi — shuning uchun ikkala yoʻldagi javob bir xil, farqni
faqat vaqt boʻyicha sezish mumkin.

**S: `CACHE_ENABLED=False` boʻlsa `invalidate` nega bekorga chaqiriladi?**
Chaqiriladi, lekin funksiyaning birinchi qatorida `return` bor. Bu — chaqiruv
joylarini shartlar bilan toʻldirmaslik uchun: servis kodida `if
settings.CACHE_ENABLED:` yozilmaydi, tekshiruv bitta joyda turadi.

**S: Bir vaqtda ikkita soʻrov kelsa, ikkalasi ham bazadan oʻqiydimi?**
Ha. Bizda qulf yoʻq, shuning uchun kesh boʻsh boʻlgan onda kelgan soʻrovlar
bazaga tushadi va keyin bir xil qiymatni ustma-ust yozadi. Bu — 12-boʻlimdagi
«thundering herd». Zarar keltirmaydi, faqat oʻsha ondagi yuk oshadi.

---

## 14. Mashqlar

Oson:

1. `redis-cli monitor` ni oching va `GET /books` ni ikki marta chaqiring.
   Ikkinchi soʻrovda qaysi buyruq **yoʻqolganini** ayting.
2. `CACHE_TTL_SECONDS` ni 10 ga tushiring va `TTL` ning kamayishini
   kuzating. Nol boʻlgach kalitga nima boʻladi?
3. `GET /books?q=alisher` va `GET /books` ni chaqirib, Redis'da nechta
   kalit paydo boʻlganini sanang. Nega bitta emas?

Oʻrta:

4. `GET /authors` uchun `INFO stats` dagi `keyspace_hits` va
   `keyspace_misses` ni oʻlchang: 20 ta soʻrovdan keyin hit rate qancha?
5. `build_key` dagi `None -> "-"` almashtirishni olib tashlang va
   `?q=None` bilan soʻrov yuboring. Qanday xato yuzaga keladi?
6. `LoanService.create` dan `invalidate(BOOKS_PREFIX)` ni vaqtincha olib
   tashlang. Kitobni ijaraga bering va `GET /books?is_available=true`
   roʻyxatiga qarang. Necha soniyadan keyin oʻzi tuzaladi va nega?
7. `redis-cli` da `SET "books:list:-:-:-" "buzilgan json"` deb yozing va
   `GET /books` ni chaqiring. Log'da nima koʻrinadi, javob qanday boʻladi?

Qiyin:

8. `GET /loans/{loan_id}` ni keshlang. Diqqat: bu maʼlumot **shaxsiy**.
   Kalitni qanday yasaysiz va nima uchun aynan shunday?
9. `invalidate` ni bittalab `DELETE` oʻrniga toʻplam bilan oʻchiradigan
   qiling (kalitlarni 100 talab yigʻib, `redis.delete(*keys)`). Ming kalitda
   farqni oʻlchang.
10. Thundering herd'dan himoya qoʻshing: kesh boʻsh boʻlganda `SET NX` bilan
    qulf oling, qulfni ololmagan soʻrov esa qisqa kutib, keshni qayta
    oʻqisin.
11. Kalitlarga muhit prefiksini qoʻshing (`kutibxona:dev:books:...`) va
    uni sozlamadan oling. `invalidate` ni ham moslashtiring.

---

## Qisqacha xulosa

* Kesh — tezlik uchun **qoʻshimcha** qatlam. U oʻchsa, ilova sekinlashadi,
  lekin toʻxtamaydi.
* Biz **cache-aside** naqshidan foydalanamiz: ilova keshni oʻzi oʻqiydi va
  oʻzi tozalaydi.
* **Javobga taʼsir qiladigan har bir parametr kalitda boʻlishi shart.**
* Keshga ORM obyekti emas, **javob sxemasi JSON koʻrinishida** yoziladi.
* Tozalash — prefiks boʻyicha va **`SCAN` bilan**, hech qachon `KEYS` bilan emas.
* Oʻqish router'da, tozalash servisda. Yozuv amali yozganda savol bering:
  **bu oʻzgarish qaysi keshlarni eskirtiradi?**
* TTL — unutilgan tozalashdan himoya qiladigan toʻr. Uni har doim qoʻying.
