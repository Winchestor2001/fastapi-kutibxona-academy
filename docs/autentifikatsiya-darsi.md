# Autentifikatsiya: HTTP Basic Auth va JWT

> Kutubxona API (`fastapi-kutibxona`) misolida.
> Bu hujjat dars materiali sifatida yozilgan: har bir mavzu avval nazariy,
> keyin loyihadagi haqiqiy kod bilan koʻrsatilgan. Oxirida savol-javob boʻlimi bor.

## Mundarija

1. [Autentifikatsiya va avtorizatsiya — farqi nimada?](#1-autentifikatsiya-va-avtorizatsiya--farqi-nimada)
2. [Parolni saqlash: hash, salt, Argon2](#2-parolni-saqlash-hash-salt-argon2)
3. [HTTP Basic Auth — nazariya](#3-http-basic-auth--nazariya)
4. [Loyihada Basic Auth: admin qismi](#4-loyihada-basic-auth-admin-qismi)
5. [JWT — nazariya](#5-jwt--nazariya)
6. [Loyihada JWT: aʼzo (member) qismi](#6-loyihada-jwt-aʼzo-member-qismi)
7. [Basic Auth va JWT — taqqoslash](#7-basic-auth-va-jwt--taqqoslash)
8. [Amaliyot: curl va Swagger UI](#8-amaliyot-curl-va-swagger-ui)
9. [Xavfsizlik nazorat roʻyxati](#9-xavfsizlik-nazorat-roʻyxati)
10. [Tez-tez uchraydigan xatolar](#10-tez-tez-uchraydigan-xatolar)
11. [Savol-javob](#11-savol-javob)
12. [Mashqlar](#12-mashqlar)

---

## 1. Autentifikatsiya va avtorizatsiya — farqi nimada?

Bu ikki soʻz bir-biriga oʻxshaydi, lekin butunlay boshqa savolga javob beradi.

| | Savol | HTTP kodi | Hayotiy misol |
|---|---|---|---|
| **Autentifikatsiya** (authentication, *authn*) | **Sen kimsan?** | `401 Unauthorized` | Chegarada pasportni koʻrsatasan |
| **Avtorizatsiya** (authorization, *authz*) | **Senga nima mumkin?** | `403 Forbidden` | Pasporting bor, lekin vizang yoʻq |

Juda muhim qoida:

* **401** — «kim ekaningni bilmayapman». Foydalanuvchi **qaytadan kirishi** kerak.
* **403** — «kim ekaningni bilaman, lekin bunga ruxsating yoʻq». Qayta kirish yordam bermaydi.

Loyihada bu qoida qatʼiy saqlangan:

```python
# src/api/v1/dependencies.py

# Token yaroqsiz yoki parol notoʻgʻri  ->  401
credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, ...
)

# Kim ekani aniq, lekin hisob bloklangan  ->  403
if not member.is_active:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                        detail="Member is inactive")
```

> **Nima uchun bu muhim?** Frontend `401` ni koʻrsa foydalanuvchini login sahifasiga
> yuboradi. Agar bloklangan foydalanuvchiga ham `401` qaytarsak, u cheksiz
> qayta-qayta login qilaverib, hech qachon «hisobingiz bloklangan» degan
> xabarni koʻrmaydi.

---

## 2. Parolni saqlash: hash, salt, Argon2

### 2.1. Parol hech qachon ochiq holda saqlanmaydi

Bazani oʻgʻirlash — vaqt masalasi. Shuning uchun bazada **parol emas, uning
hash'i** saqlanadi.

Hash — bir tomonlama funksiya:

```
parol  --->  hash        (oson, tez)
hash   -/->  parol       (amalda imkonsiz)
```

Kirishda parol yana hashlanadi va bazadagi hash bilan solishtiriladi.
Server hech qachon haqiqiy parolni bilmaydi.

### 2.2. Nega MD5 yoki SHA-256 emas?

MD5 va SHA-256 **juda tez** — bu ular uchun afzallik, parol uchun esa fojia.
Oddiy videokarta sekundiga milliardlab SHA-256 hash hisoblay oladi, yaʼni
lugʻat boʻyicha barcha ommabop parollarni bir necha daqiqada topadi.

Parol uchun **ataylab sekin** algoritmlar kerak:

| Algoritm | Holati |
|---|---|
| MD5, SHA-1, SHA-256 | ❌ Parol uchun **yaramaydi** — juda tez |
| bcrypt | ✅ Yaxshi, koʻp yillik amaliyot |
| scrypt | ✅ Yaxshi, xotira talab qiladi |
| **Argon2id** | ✅✅ Hozirgi tavsiya (Password Hashing Competition gʻolibi) |

### 2.3. Salt — bir xil parollar bir xil hash bermaydi

Agar salt boʻlmasa, `12345` parolining hash'i barcha foydalanuvchilarda bir xil
boʻladi. Hujumchi bitta oldindan hisoblangan jadval (*rainbow table*) bilan
hammani ochib tashlaydi.

**Salt** — har bir parol uchun alohida generatsiya qilinadigan tasodifiy qiymat.
U hash bilan birga, ochiq holda saqlanadi (sir emas!) va uning vazifasi —
oldindan hisoblashni imkonsiz qilish.

Argon2 hash'i shunday koʻrinadi:

```
$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$RdescudvJCsgt3ub+b+dWRWJTmaaJObG
└───┬────┘ └┬─┘ └──────┬──────┘ └────┬────┘ └──────────────┬──────────────┘
 algoritm  versiya  parametrlar     salt                  hash
```

Yaʼni salt ham, parametrlar ham hash satrining **ichida**. Shuning uchun bazada
alohida `salt` ustuni kerak emas.

### 2.4. Loyihadagi kod

```python
# src/core/security.py

from pwdlib import PasswordHash

# Tavsiya etilgan algoritm (hozirda Argon2) — pwdlib versiyasi bilan birga
# yangilanadi va eski hash'larni ham tekshira oladi.
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Ochiq parolni bazada saqlash uchun hashlaydi."""
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Ochiq parol saqlangan hash'ga mos kelishini tekshiradi."""
    return password_hash.verify(password, hashed_password)
```

`PasswordHash.recommended()` ning qulayligi: ertaga Argon2 oʻrnini boshqa
algoritm egallasa, kutubxonani yangilash kifoya — **eski hash'lar ham
tekshirilaveradi**, chunki algoritm nomi hash satrining oʻzida yozilgan.

### 2.5. Parol hech qachon javobga tushmasligi kerak

Bu — eng koʻp uchraydigan xato. ORM obyektini toʻgʻridan-toʻgʻri qaytarsangiz,
FastAPI uning **barcha** maydonlarini serializatsiya qiladi — parol hash'i
bilan birga.

Yechim — `response_model`:

```python
# src/api/v1/routers/admin.py

@router.get("/me", response_model=AdminDetailSchema)   # <-- majburiy!
async def get_admin_profile(current_admin: Admins = Depends(get_current_admin)):
    return current_admin
```

```python
# src/schemas/admin.py

class AdminDetailSchema(DateTimeSchema):
    """Admin haqidagi javob — parol hash'isiz."""
    id: int
    username: str
    full_name: str
    is_active: bool
    # `password` ataylab yoʻq

    model_config = ConfigDict(from_attributes=True)
```

`response_model` — bu **oq roʻyxat** (whitelist): sxemada nima boʻlsa, javobda
faqat shu boʻladi. Modelga yangi maxfiy ustun qoʻshsangiz ham, u avtomatik
oshkor boʻlib qolmaydi.

---

## 3. HTTP Basic Auth — nazariya

### 3.1. Gʻoyasi

Eng eski va eng oddiy HTTP autentifikatsiyasi (RFC 7617). Butun mexanizm — bitta
sarlavha:

```
Authorization: Basic <base64(login:parol)>
```

Yaʼni **har bir soʻrovda** login va parol qaytadan yuboriladi. Server tomonda
hech qanday sessiya, token yoki holat saqlanmaydi.

### 3.2. Toʻliq oqim

```
Mijoz                                                Server
  │                                                     │
  │  GET /admins/me                                     │
  ├────────────────────────────────────────────────────►│
  │                                                     │  Authorization yoʻq
  │  401 Unauthorized                                   │
  │  WWW-Authenticate: Basic realm="Admin area"         │
  │◄────────────────────────────────────────────────────┤
  │                                                     │
  │  (brauzer login/parol oynasini chiqaradi)           │
  │                                                     │
  │  GET /admins/me                                     │
  │  Authorization: Basic cm9vdDpyb290cGFyb2wx          │
  ├────────────────────────────────────────────────────►│
  │                                                     │  base64 ochiladi,
  │                                                     │  parol tekshiriladi
  │  200 OK  {"id": 1, "username": "root", ...}         │
  │◄────────────────────────────────────────────────────┤
```

### 3.3. base64 — bu SHIFRLASH EMAS

Bu darsdagi eng muhim jumlalardan biri. base64 — bu shunchaki **kodlash**
(encoding), maxsus belgilarni HTTP sarlavhasiga sigʻadigan holga keltirish
uchun. Kalit yoʻq, sir yoʻq — istagan odam bir qatorda ochadi:

```bash
$ echo -n 'root:rootparol1' | base64
cm9vdDpyb290cGFyb2wx

$ echo -n 'cm9vdDpyb290cGFyb2wx' | base64 -d
root:rootparol1
```

**Xulosa:** Basic Auth HTTPS'siz ishlatilsa, parol tarmoqda deyarli ochiq
holda uchadi. HTTPS — Basic Auth uchun tanlov emas, **majburiyat**.

### 3.4. `WWW-Authenticate` sarlavhasi

`401` javobiga bu sarlavhani qoʻshish standart talabi:

```
WWW-Authenticate: Basic realm="Admin area"
```

* `Basic` — mijozga qaysi sxema kutilayotganini aytadi;
* `realm` — himoyalangan hududning nomi, brauzer oynasida koʻrsatiladi.

Aynan shu sarlavhani koʻrgach brauzer login/parol dialogini chiqaradi.
Sarlavhasiz `401` — brauzer uchun shunchaki xato.

### 3.5. Kuchli va zaif tomonlari

**Kuchli:**
* Juda sodda — qoʻshimcha kutubxona kerak emas, HTTP standartining bir qismi.
* Serverda holat saqlanmaydi.
* Parol oʻzgarsa — **darhol** kuchga kiradi (bekor qilish muammosi yoʻq).

**Zaif:**
* Parol har bir soʻrovda yuboriladi → tarmoqda tez-tez «yaltiraydi».
* Har soʻrovda Argon2 tekshiruvi → **sekin** (~50 ms qoʻshimcha).
* «Chiqish» (logout) tushunchasi yoʻq — brauzer parolni oʻzi eslab qoladi.
* Muddat (expiry) yoʻq.
* Faqat login+parol — 2FA, «Google bilan kirish» kabilar sigʻmaydi.

---

## 4. Loyihada Basic Auth: admin qismi

Loyihada **adminlar JWT ishlatmaydi**. Sabab pedagogik ham, amaliy ham:
admin paneliga soʻrovlar kam boʻladi, adminlar soni oz, va Basic Auth'ning
«har safar tekshirish» xususiyati bu yerda kamchilik emas — aksincha,
bloklangan admin **keyingi soʻrovdayoq** quvvatdan qoladi.

### 4.1. Model

```python
# src/database/models/admin.py

class Admins(TimestampMixin, Base):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True,
                                          nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password: Mapped[str] = mapped_column(String(150), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True)
```

**Nega `Members` jadvaliga `is_admin` bayrogʻi qoʻyilmadi?**
Chunki bitta unutilgan `WHERE` sharti oddiy foydalanuvchini adminga
aylantirib qoʻyishi mumkin. Alohida jadval — alohida autentifikatsiya oqimi,
alohida router, alohida dependency. Xatoning tasodifan sodir boʻlish ehtimoli
keskin kamayadi.

### 4.2. Repozitoriy — faqat SQL

```python
# src/repositories/admin.py

class AdminRepo:
    async def get_by_username(self, session: AsyncSession,
                              username: str) -> Admins | None:
        stmt = select(Admins).where(Admins.username == username)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()
```

Repozitoriy `commit` qilmaydi va biznes qoidalarini bilmaydi — bu servisning ishi.

### 4.3. Servis — autentifikatsiya mantiqi

```python
# src/services/admin_service.py

async def authenticate(self, session: AsyncSession,
                       username: str, password: str) -> Admins:
    admin = await self.admin_repo.get_by_username(session=session,
                                                  username=username)

    if admin is None:
        waste_password_time()                       # (1)
        raise UnauthorizedError("Incorrect username or password")   # (2)

    username_ok = secrets.compare_digest(           # (3)
        admin.username.encode("utf-8"), username.encode("utf-8")
    )
    password_ok = verify_password(password, admin.password)

    if not (username_ok and password_ok):
        raise UnauthorizedError("Incorrect username or password")   # (2)

    if not admin.is_active:
        raise ForbiddenError("Admin is inactive")   # (4)

    return admin
```

Toʻrtta muhim nuqta:

**(1) Vaqt boʻyicha hujumga qarshi.** Login topilmasa kod darhol `401` qaytarsa,
javob mavjud login uchun javobdan ~50 ms tez keladi (Argon2 tekshiruvi
bajarilmagani uchun). Hujumchi shu farqni oʻlchab, qaysi loginlar mavjudligini
aniqlay oladi. Shuning uchun topilmagan holatda ham xuddi shuncha ish qilinadi:

```python
# src/core/security.py

def waste_password_time() -> None:
    """Bir marta bekorga parol tekshiradi — vaqt boʻyicha hujumga qarshi."""
    verify_password(_DUMMY_PASSWORD, _dummy_hash())
```

**(2) Bir xil xabar.** «Bunday login yoʻq» va «parol notoʻgʻri» **hech qachon**
ajratilmaydi. Aks holda hujumchi avval mavjud loginlar roʻyxatini yigʻib
oladi (*user enumeration*), keyin faqat parol tanlaydi.

**(3) `secrets.compare_digest`.** Oddiy `==` birinchi mos kelmagan belgida
toʻxtaydi, yaʼni taqqoslash vaqti mos kelgan belgilar soniga bogʻliq boʻladi.
`compare_digest` esa har doim bir xil vaqt sarflaydi. Bu yerda u ortiqchadek
koʻrinadi (login baza soʻrovining oʻzida taqqoslangan), lekin odat sifatida
muhim: `.env` dagi statik login bilan solishtirganda bu **majburiy**.

**(4) 401 emas, 403.** Bloklangan admin — kim ekani aniq, lekin ruxsati yoʻq.

### 4.4. Dependency — FastAPI bilan bogʻlash

```python
# src/api/v1/dependencies.py

basic_auth_scheme = HTTPBasic(
    scheme_name="admin-basic-auth",
    realm="Admin area",
    auto_error=False,
)


async def get_current_admin(
    credentials: HTTPBasicCredentials | None = Security(basic_auth_scheme),
    session: AsyncSession = Depends(get_session),
    service: AdminService = Depends(get_admin_service),
) -> Admins:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect username or password",
        headers={"WWW-Authenticate": 'Basic realm="Admin area"'},
    )

    if credentials is None:
        raise credentials_exception

    try:
        return await service.authenticate(
            session=session,
            username=credentials.username,
            password=credentials.password,
        )
    except UnauthorizedError:
        raise credentials_exception
    except ForbiddenError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail=exc.detail)
```

`HTTPBasic` sarlavhani oʻzi parslaydi va base64'ni ochib beradi — sizga tayyor
`credentials.username` va `credentials.password` keladi.

**`auto_error=False` nega kerak?** `True` boʻlsa, FastAPI sarlavha yoʻqligida
oʻzining standart `401` ini qaytaradi va biz javob matnini nazorat qila
olmaymiz. `False` bilan — sarlavha yoʻq boʻlsa `credentials is None` boʻladi
va biz **notoʻgʻri parol bilan bir xil** javob beramiz.

**Nega `UnauthorizedError` ushlanadi?** Loyihada `src/main.py` da global
handler bor va u har qanday `401` ga `WWW-Authenticate: Bearer` qoʻshadi
(aʼzolar uchun toʻgʻri). Admin uchun bu notoʻgʻri boʻlardi, shuning uchun
xato shu yerda ushlanib, `Basic` sxemasiga mos javobga almashtiriladi.

### 4.5. Router

```python
# src/api/v1/routers/admin.py

@router.get("/me", response_model=AdminDetailSchema)
async def get_admin_profile(current_admin: Admins = Depends(get_current_admin)):
    return current_admin
```

Diqqat: bu yerda `/login` yoki `/refresh` **yoʻq**. Basic Auth'da alohida
«kirish» qadami boʻlmaydi — hisob maʼlumotlari har bir soʻrov bilan keladi.

Endpoint'lar roʻyxati:

| Metod | Yoʻl | Vazifasi |
|---|---|---|
| `GET` | `/admins/me` | Joriy admin profili |
| `GET` | `/admins` | Barcha adminlar |
| `GET` | `/admins/{id}` | Bitta admin |
| `POST` | `/admins` | Yangi admin (409 — login band) |
| `PATCH` | `/admins/{id}` | F.I.Sh. / parol / bloklash |
| `DELETE` | `/admins/{id}` | Oʻchirish (409 — oʻzini yoki oxirgisini) |

### 4.6. Birinchi admin: «tovuq va tuxum» muammosi

`POST /admins` mavjud adminni talab qiladi. Unda **birinchi** admin qayerdan
keladi?

Yomon yechim — «adminlar boʻlmasa, ochiq ruxsat ber» degan shart. U ikkita bir
vaqtda kelgan soʻrov uchun ham rost boʻlishi va begona odam oʻzini admin qilib
olishi mumkin.

Loyihadagi yechim — Django'dagi `createsuperuser` bilan bir xil gʻoya:
birinchi adminni **serverga kirish huquqi bor odam** qoʻlda yaratadi.

```bash
python -m scripts.create_admin
# Login: root
# F.I.Sh.: Bosh admin
# Parol: (koʻrinmaydi)
# Parolni takrorlang:
# Admin yaratildi: id=1, username=root
```

Skriptda parol **hech qachon** argument sifatida qabul qilinmaydi — u
`~/.zsh_history` ga va `ps` chiqishiga tushib qolardi. Faqat `getpass`.

### 4.7. Oʻzini qulflab qoʻyishdan himoya

```python
# src/services/admin_service.py

async def delete(self, session, admin_id: int, current_admin_id: int) -> None:
    if admin_id == current_admin_id:
        raise ConflictError("Admin cannot delete itself")

    admin = await self.get_by_id(session=session, admin_id=admin_id)

    if await self.admin_repo.count(session=session) <= 1:
        raise ConflictError("Cannot delete the last admin")
    ...
```

Ikkita oddiy shart, lekin ular tizimga umuman kira olmay qolish holatining
oldini oladi. Bunday holatda faqat bazaga toʻgʻridan-toʻgʻri kirish yordam berardi.

---

## 5. JWT — nazariya

### 5.1. Gʻoyasi

JWT (JSON Web Token) — bu **imzolangan maʼlumot boʻlagi**. Server foydalanuvchi
haqidagi faktni («bu foydalanuvchi #7») yozadi, imzolaydi va mijozga beradi.
Keyingi soʻrovlarda mijoz shu tokenni qaytaradi, server esa imzoni tekshirib,
maʼlumotga ishonadi — **bazaga murojaat qilmasdan**.

```
Authorization: Bearer <token>
```

`Bearer` — «tashuvchi». Yaʼni: kimda token boʻlsa, oʻsha egasi hisoblanadi.
Bu muhim: token — kalit, uni oʻgʻirlagan odam foydalanuvchi boʻlib qoladi.

### 5.2. Tuzilishi — uchta qism

```
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI3IiwidHlwZSI6ImFjY2VzcyIsImlhdCI6MTc4NzEzMjAyNCwiZXhwIjoxNzg3MTMyMDg0fQ.t8GIyfDiXgEWndgr-8Tys15KZzqDx23Row_oFGcHrf8
└──────────── header ────────────┘ └──────────────────── payload ────────────────────┘ └─────────── signature ───────────┘
```

Nuqta bilan ajratilgan, har biri base64url:

```json
// header
{"alg": "HS256", "typ": "JWT"}

// payload
{"sub": "7", "type": "access", "iat": 1787132024, "exp": 1787132084}
```

```
// signature
HMAC_SHA256(base64url(header) + "." + base64url(payload), SECRET_KEY)
```

### 5.3. JWT SHIFRLANMAGAN!

Bu yerda ham base64. Yaʼni **istagan odam** payload'ni oʻqiy oladi:

```bash
$ echo 'eyJzdWIiOiI3IiwidHlwZSI6ImFjY2VzcyIsImlhdCI6MTc4NzEzMjAyNCwiZXhwIjoxNzg3MTMyMDg0fQ' | base64 -d
{"sub":"7","type":"access","iat":1787132024,"exp":1787132084}
```

Yoki [jwt.io](https://jwt.io) saytiga tashlab koʻring.

**Xulosa:** JWT payload'iga hech qachon parol, karta raqami, passport maʼlumoti
yozmang. Imzo maʼlumotni **yashirmaydi**, faqat **oʻzgartirishdan** himoya qiladi.

### 5.4. Imzo nima beradi?

Payload'ni oʻzgartirib koʻraylik — `"sub": "7"` ni `"sub": "1"` ga (admin
boʻlishga urinish). Yangi payload'ning base64'ini yozish oson, lekin **imzoni
qayta hisoblash** uchun `SECRET_KEY` kerak. Usiz server tokenni darhol rad etadi.

Shuning uchun:

* `SECRET_KEY` — uzun, tasodifiy va faqat `.env` da (git'ga **hech qachon** emas).
* Kalit sizib chiqsa — hujumchi istalgan foydalanuvchi nomidan token yasaydi.

### 5.5. Standart claim'lar

| Claim | Toʻliq nomi | Maʼnosi |
|---|---|---|
| `sub` | subject | Token kim haqida (bizda — `member_id`) |
| `exp` | expiration time | Qachon muddati tugaydi (Unix vaqt) |
| `iat` | issued at | Qachon berilgan |
| `iss` | issuer | Kim bergan |
| `aud` | audience | Kim uchun |
| `jti` | JWT ID | Tokenning unikal ID'si |

Bizda qoʻshimcha, standart boʻlmagan claim ham bor: `type`.

### 5.6. Access va refresh — nega ikkita?

Bu ikki qarama-qarshi talab orasidagi murosa:

* Token **qisqa muddatli** boʻlsin — oʻgʻirlansa, zarar kam boʻladi.
* Foydalanuvchi har 15 daqiqada parol kiritmasin — bu azob.

Yechim — ikki xil token:

| | **Access token** | **Refresh token** |
|---|---|---|
| Muddati | Qisqa (daqiqalar) | Uzoq (kunlar/haftalar) |
| Qayerda ishlatiladi | Har bir himoyalangan soʻrovda | Faqat `/refresh` da |
| Tarmoqda qanchalik tez-tez uchraydi | Juda tez-tez | Juda kam |
| Oʻgʻirlansa | Tez «oʻladi» | Jiddiy muammo |

Oqim:

```
1. login          -> access (qisqa) + refresh (uzoq)
2. har bir soʻrov -> Authorization: Bearer <access>
3. access eskirdi -> 401
4. POST /refresh {"refresh_token": "..."} -> yangi juftlik
5. yana 2-qadamga
```

---

## 6. Loyihada JWT: aʼzo (member) qismi

### 6.1. Token yasash

```python
# src/core/security.py

ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"


def _create_token(member_id: int, token_type: str, expires_minutes: int) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(member_id),        # standart boʻyicha `sub` — satr
        "type": token_type,           # access / refresh
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY,
                      algorithm=settings.JWT_ALGORITHM)
```

### 6.2. Token tekshirish

```python
def decode_token(token: str, expected_type: str = ACCESS_TOKEN_TYPE) -> dict:
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],       # (1)
        options={"require": ["exp", "iat", "sub"]},  # (2)
    )
    if payload.get("type") != expected_type:       # (3)
        raise jwt.InvalidTokenError(f"Expected {expected_type} token")
    return payload
```

**(1) `algorithms=[...]` — majburiy roʻyxat.** Tarixdagi mashhur JWT
zaifligi: kutubxona algoritmni tokenning **oʻz header'idan** olsa, hujumchi
`"alg": "none"` yozib, imzosiz token yuborishi mumkin edi. Ruxsat etilgan
algoritmlarni **server** belgilaydi, token emas.

**(2) `require`.** `exp` siz token — abadiy token. Bu shart uni majburiy qiladi.

**(3) `type` tekshiruvi.** Busiz uzoq muddatli **refresh** tokenni oddiy
himoyalangan endpoint'da ishlatib boʻlardi va butun «qisqa access» gʻoyasi
maʼnosini yoʻqotardi.

### 6.3. Dependency

```python
# src/api/v1/dependencies.py

access_token_scheme = HTTPBearer(scheme_name="access-token", auto_error=False)


async def get_current_member(
    credentials: HTTPAuthorizationCredentials | None = Security(access_token_scheme),
    session: AsyncSession = Depends(get_session),
    service: MemberService = Depends(get_member_service),
) -> Members:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token invalid or expired",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise credentials_exception

    try:
        member_id = get_member_id_from_token(credentials.credentials)
    except jwt.PyJWTError:
        raise credentials_exception

    # Token yaroqli, lekin aʼzo oʻchirilgan boʻlishi mumkin — bu ham 401.
    try:
        member = await service.get_by_id(session=session, member_id=member_id)
    except NotFoundError:
        raise credentials_exception

    if not member.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Member is inactive")

    return member
```

**Nega baza baribir soʻraladi, agar JWT «stateless» boʻlsa?**
Chunki token berilgandan keyin foydalanuvchi oʻchirilgan yoki bloklangan
boʻlishi mumkin. «Stateless» — bu «bazaga umuman tegmaslik» degani emas,
«**sessiya holatini** serverda saqlamaslik» degani. Bu — xavfsizlik va
tezlik oʻrtasidagi ongli murosa.

**Nega barcha token xatolari bitta xabar beradi?** «Imzo notoʻgʻri»,
«muddati oʻtgan», «`sub` yoʻq» kabi aniq xabarlar hujumchiga tokenni
qanday tuzatish kerakligini aytib beradi.

### 6.4. Endpoint'lar

| Metod | Yoʻl | Auth | Vazifasi |
|---|---|---|---|
| `POST` | `/members/register` | — | Roʻyxatdan oʻtish, token juftligi |
| `POST` | `/members/login` | — | Kirish, token juftligi |
| `POST` | `/members/refresh` | refresh token (tanada) | Yangi juftlik |
| `GET` | `/members/me` | access token | Profil |

---

## 7. Basic Auth va JWT — taqqoslash

| Xususiyat | **HTTP Basic Auth** (adminlar) | **JWT Bearer** (aʼzolar) |
|---|---|---|
| Nima yuboriladi | Login + parol, **har soʻrovda** | Token |
| Sarlavha | `Authorization: Basic <b64>` | `Authorization: Bearer <jwt>` |
| Alohida login qadami | Yoʻq | Bor (`/login`) |
| Serverda holat | Yoʻq | Yoʻq |
| Har soʻrovda parol hashlash | **Ha** (~50 ms) | Yoʻq (faqat imzo tekshiruvi, ~0.1 ms) |
| Muddat (expiry) | Yoʻq | Bor (`exp`) |
| Bekor qilish (revoke) | **Oson** — parolni oʻzgartir | **Qiyin** — muddati tugashini kutish kerak |
| Chiqish (logout) | Amalda yoʻq | Tokenni oʻchirish |
| Mobil/SPA uchun | Noqulay | Qulay |
| Servislararo (S2S) | Qulay | Qulay |
| 2FA / OAuth qoʻshish | Imkonsiz | Oson |
| HTTPS | **Majburiy** | **Majburiy** |
| Murakkabligi | Juda past | Oʻrta |

### Qachon qaysi biri?

**Basic Auth** — ichki asboblar, admin paneli, servislararo chaqiruvlar,
`/metrics` va `/health` kabi texnik endpoint'lar, prototiplar.

**JWT** — ommaviy API, mobil ilova, SPA, mikroservislar (bir marta imzolab,
koʻp servisda tekshirish), uchinchi tomon integratsiyalari.

**Ikkalasi ham emas** — agar bu klassik server-rendered veb-sayt boʻlsa.
Unda `HttpOnly` cookie ichidagi **sessiya** koʻpincha eng toʻgʻri tanlov:
bekor qilinadi, XSS'ga chidamli, CSRF himoyasi standart vositalar bilan yechiladi.

---

## 8. Amaliyot: curl va Swagger UI

Serverni ishga tushiring:

```bash
python -m src.main          # yoki: uvicorn src.main:app --port 8888 --reload
```

### 8.1. Basic Auth (admin)

```bash
# 1. Birinchi adminni yaratamiz
python -m scripts.create_admin --username root --full-name "Bosh admin"

# 2. Autentifikatsiyasiz -> 401
curl -i http://127.0.0.1:8888/admins/me
# HTTP/1.1 401 Unauthorized
# www-authenticate: Basic realm="Admin area"
# {"detail":"Incorrect username or password"}

# 3. curl'ning -u bayrogʻi sarlavhani oʻzi yasaydi
curl -u root:rootparol1 http://127.0.0.1:8888/admins/me
# {"created_at":"...","updated_at":"...","id":1,"username":"root",
#  "full_name":"Bosh admin","is_active":true}

# 4. Xuddi shu narsa, qoʻlda
curl -H "Authorization: Basic $(echo -n 'root:rootparol1' | base64)" \
     http://127.0.0.1:8888/admins/me

# 5. Yangi admin qoʻshish
curl -u root:rootparol1 -X POST http://127.0.0.1:8888/admins \
     -H "Content-Type: application/json" \
     -d '{"username":"kotib","full_name":"Ikkinchi admin","password":"kotibparol1"}'
```

### 8.2. JWT (aʼzo)

```bash
# 1. Roʻyxatdan oʻtish -> access + refresh
curl -X POST http://127.0.0.1:8888/members/register \
     -H "Content-Type: application/json" \
     -d '{"full_name":"Ali","email":"ali@example.com","password":"parol123"}'

# 2. Tokenni oʻzgaruvchiga olamiz
ACCESS=$(curl -s -X POST http://127.0.0.1:8888/members/login \
     -H "Content-Type: application/json" \
     -d '{"email":"ali@example.com","password":"parol123"}' | python3 -c \
     'import sys,json; print(json.load(sys.stdin)["access_token"])')

# 3. Himoyalangan endpoint
curl -H "Authorization: Bearer $ACCESS" http://127.0.0.1:8888/members/me

# 4. Payload'ni oʻqib koʻramiz (imzo kerak emas!)
echo "$ACCESS" | cut -d. -f2 | base64 -d 2>/dev/null
```

### 8.3. Swagger UI

`http://127.0.0.1:8888/docs` ga kiring va **Authorize** tugmasini bosing.
Ikkita sxema koʻrinadi:

* `access-token` (http, bearer) — aʼzolar uchun, token qoʻyiladi;
* `admin-basic-auth` (http, basic) — adminlar uchun, login/parol qoʻyiladi.

FastAPI bularni `HTTPBearer` va `HTTPBasic` obyektlaridan avtomatik yasaydi.
OpenAPI hujjatida ular shunday koʻrinadi:

```json
"securitySchemes": {
  "access-token":     {"type": "http", "scheme": "bearer"},
  "admin-basic-auth": {"type": "http", "scheme": "basic"}
}
```

---

## 9. Xavfsizlik nazorat roʻyxati

Quyidagilarning har biri — real loyihalarda uchraydigan xato. Yonida
loyihada qanday yechilgani koʻrsatilgan.

| # | Xato | Loyihadagi yechim |
|---|---|---|
| 1 | Parol ochiq saqlanadi | Argon2 hash (`PasswordHash.recommended()`) |
| 2 | Tez hash (MD5/SHA) | Argon2 — ataylab sekin |
| 3 | Parol javobga tushadi | Har bir endpoint'da `response_model` |
| 4 | «Login yoʻq» / «parol notoʻgʻri» ajratilgan | Bitta xabar: `Incorrect username or password` |
| 5 | Vaqt boʻyicha login aniqlash | `waste_password_time()` + `secrets.compare_digest` |
| 6 | 401 va 403 chalkashtirilgan | 401 — kim ekani nomaʼlum; 403 — bloklangan |
| 7 | `WWW-Authenticate` yoʻq | Basic uchun `Basic realm=...`, JWT uchun `Bearer` |
| 8 | Muddatsiz token | `exp` majburiy (`options={"require": [...]}`) |
| 9 | `alg: none` hujumi | `algorithms=[...]` server tomonda qatʼiy |
| 10 | Refresh token access oʻrnida | `type` claim'i tekshiriladi |
| 11 | Oʻchirilgan foydalanuvchi token bilan kiraveradi | Har soʻrovda baza qayta soʻraladi |
| 12 | `SECRET_KEY` kodda | `.env` da, `.gitignore` da |
| 13 | Ochiq admin yaratish endpoint'i | Faqat mavjud admin; birinchisi — CLI skript |
| 14 | Oxirgi adminni oʻchirib qoʻyish | `ConflictError` — oʻzini ham, oxirgisini ham mumkin emas |
| 15 | Parol CLI argumentida | `getpass` — shell tarixiga tushmaydi |

### Hali qilinmaganlar (keyingi qadamlar)

Bu — oʻquv loyihasi. Produksiyada quyidagilar ham kerak boʻladi:

* **HTTPS** — Basic Auth va JWT uchun ikkalasi ham majburiy.
* **Rate limiting** — `/members/login` va admin endpoint'lariga daqiqasiga
  N ta urinish. Busiz parol tanlash (brute force) hech narsa bilan
  cheklanmagan.
* **Refresh token rotation** — ishlatilgan refresh token bekor qilinsin.
* **Token denylist** — «hoziroq chiqarish» (force logout) uchun.
* **Audit log** — kim, qachon, qaysi adminni oʻzgartirdi.
* **Parol siyosati** — hozir faqat uzunlik tekshiriladi; ommabop parollar
  roʻyxati (`have i been pwned`) ham foydali.

---

## 10. Tez-tez uchraydigan xatolar

### `401` olaman, lekin login/parol toʻgʻri

* Admin bloklangan boʻlsa `403` keladi, `401` emas — kodni yana koʻring.
* Parol `PATCH /admins/{id}` orqali oʻzgartirilganmi?
* `curl -u` da parolda `@` yoki `:` bor boʻlsa — qoʻshtirnoqqa oling.

### `Authorization` sarlavhasi yoʻqolyapti

Baʼzi proxy va load balancer'lar bu sarlavhani olib tashlaydi (ayniqsa
`redirect` dan keyin). `curl -L` ishlatsangiz, curl ham redirect'da
sarlavhani tushirib qoldiradi.

### JWT: `Not enough segments`

Token notoʻliq koʻchirilgan. JWT'da aynan 2 ta nuqta boʻlishi shart.

### JWT: `Signature verification failed`

`.env` dagi `JWT_SECRET_KEY` oʻzgargan — eski tokenlarning barchasi yaroqsiz.
Serverni qayta ishga tushirganda ham shunday boʻladi, agar kalit har safar
tasodifiy generatsiya qilinsa.

### JWT: `Signature has expired`

Muddati tugagan. `POST /members/refresh` orqali yangilang. Bu **normal**
holat, xato emas — frontend buni avtomatik bajarishi kerak.

### Brauzerda Basic Auth oynasi chiqmayapti

`WWW-Authenticate: Basic ...` sarlavhasi yoʻq. `curl -i` bilan tekshiring.

### Brauzerda Basic Auth'dan «chiqa olmayapman»

Bu — Basic Auth'ning maʼlum kamchiligi. Brauzer login/parolni oʻzi eslab
qoladi va logout tugmasi yoʻq. Yechim: brauzer profilini tozalash yoki
inkognito oyna.

---

## 11. Savol-javob

### Umumiy

**S: Basic Auth eskirganmi? Uni ishlatish uyatmi?**
Yoʻq. U eski, lekin eskirgan emas. Ichki asboblar, admin panellar,
servislararo chaqiruvlar, CI/CD, `/metrics` endpoint'lari uchun bu — hozir ham
toʻgʻri tanlov. HTTPS ustida ishlatilsa, xavfsizligi yetarli. Xato — uni
ommaviy mobil ilovada ishlatish.

**S: Bitta loyihada ikkita autentifikatsiya usuli boʻlishi gʻalati emasmi?**
Yoʻq, bu keng tarqalgan. Turli auditoriya — turli talab. Mijozlar mobil
ilovadan kiradi (JWT qulay), adminlar esa ichki tarmoqdan, kamdan-kam
(Basic yetarli). GitHub ham shunday: veb uchun sessiya, API uchun token,
git uchun Basic.

**S: Bir foydalanuvchi ikkala usul bilan ham kira oladimi?**
Bizning loyihada — yoʻq, va bu ataylab. `Members` va `Admins` — butunlay
alohida jadvallar. Aʼzoning JWT'si `/admins/me` da ishlamaydi, adminning
login/paroli `/members/me` da ishlamaydi. Buni test ham tekshiradi.

**S: Nega `Members` ga `is_admin` ustuni qoʻshib qoʻymadik? Sodda-ku?**
Sodda, lekin xavfliroq. Bitta jadvalda ikki rol boʻlsa, har bir soʻrovda
«bu odam admin emasmi?» degan shartni **unutmaslik** kerak. Bitta unutilgan
joy — butun tizim ochiq. Alohida jadval + alohida dependency bilan bunday
xato qilish uchun ancha koʻp harakat kerak boʻladi.

### Parollar

**S: Hash va shifrlash (encryption) farqi nima?**
Shifrlash — **qaytariladigan**: kalit bilan matnni tiklash mumkin.
Hash — **qaytarilmaydigan**: hash'dan parolni tiklab boʻlmaydi. Parol uchun
aynan hash kerak, chunki serverga haqiqiy parolni bilish umuman shart emas.

**S: Salt maxfiymi?**
Yoʻq. Salt hash bilan birga, ochiq holda saqlanadi. Uning vazifasi —
sirni saqlash emas, **oldindan hisoblangan jadvallarni** (rainbow table)
foydasiz qilish. Agar salt maxfiy boʻlishi kerak boʻlsa, u «pepper» deb
ataladi va bu boshqa texnika.

**S: Argon2 sekin-ku, bu muammo emasmi?**
Bu — **xususiyat**, kamchilik emas. Sekinlik hujumchiga ham tegishli: agar
bitta tekshiruv 50 ms olsa, sekundiga 20 ta urinish qilinadi, milliard emas.
Foydalanuvchi uchun esa 50 ms sezilmaydi. Lekin Basic Auth'da bu **har bir
soʻrovda** takrorlanadi — shuning uchun u yuqori yuklamali ommaviy API uchun
mos emas.

**S: Parolni frontend'da hashlab yuborsak boʻladimi?**
Yoʻq, bu yordam bermaydi. Agar server hashlangan qiymatni qabul qilsa, oʻsha
qiymatning oʻzi «parol» boʻlib qoladi — uni ushlab olgan odam baribir kiradi.
Bundan tashqari, foydalanuvchi brauzerida hisoblangan hash parametrlariga
ishonib boʻlmaydi. Toʻgʻri yechim — HTTPS + serverda hashlash.

**S: Parolni oʻzgartirganda eski tokenlar bekor boʻladimi?**
Bizning loyihada — **yoʻq** (JWT uchun). Bu JWT'ning maʼlum kamchiligi.
Basic Auth'da esa avtomatik bekor boʻladi, chunki parol har safar
tekshiriladi. JWT uchun buni hal qilish yoʻli — foydalanuvchi jadvaliga
`password_changed_at` ustunini qoʻshib, tokenning `iat` idan keyinroq
boʻlsa, tokenni rad etish.

### Basic Auth

**S: base64 nima uchun kerak, agar u himoya bermasa?**
Faqat texnik sabab: HTTP sarlavhalari ASCII belgilar bilan cheklangan.
Parolda kirill, emoji yoki boʻsh joy boʻlsa — sarlavha buziladi. base64
har qanday baytni xavfsiz belgilar toʻplamiga aylantiradi. Xavfsizlikka
umuman aloqasi yoʻq.

**S: Nega parolda `:` boʻlishi mumkin, login'da esa yoʻq?**
Chunki server birinchi `:` gacha boʻlgan qismni login deb oladi, qolganini
esa parol. Shuning uchun parolda `:` boʻlaversin, login'da esa boʻlmasligi
kerak. Bizda `username` uchun `pattern=r"^[a-zA-Z0-9_.-]+$"` shu sababdan ham foydali.

**S: `realm` nima?**
Himoyalangan hududning nomi. Brauzer uni login oynasida koʻrsatadi
(«Admin area maʼlumotlarini kiriting»). Bir saytda bir nechta mustaqil
himoyalangan boʻlim boʻlsa, brauzer ularning parollarini `realm` boʻyicha
alohida eslab qoladi.

**S: Basic Auth'da logout qanday qilinadi?**
Rasman — hech qanday. Standartda logout yoʻq. Brauzer login/parolni eslab
qoladi va har safar oʻzi yuboradi. Amaliy yechimlar: brauzerni yopish,
inkognito, yoki maxsus hiyla — `401` qaytarib brauzerni yangi parol soʻrashga
majburlash. Bu — Basic Auth'ni ommaviy sayt uchun tanlamaslikning asosiy sababi.

**S: Har soʻrovda parol tekshirish sekin emasmi?**
Sekin. Argon2 ~50 ms oladi. Sekundiga 20 ta admin soʻrovi — admin paneli
uchun yetarlidan ortiq. Lekin agar bu sonlar sizga kam tuyulsa — demak siz
JWT yoki sessiyaga oʻtishingiz kerak.

**S: `secrets.compare_digest` bu yerda haqiqatan kerakmi?**
Bizning kodda — deyarli yoʻq, chunki login bazadan aynan `WHERE username = :x`
sharti bilan olingan, yaʼni u har doim mos keladi. Lekin bu **odat** sifatida
muhim: agar login `.env` dagi statik qiymat bilan solishtirilsa (koʻp kichik
loyihalarda shunday), `==` haqiqiy zaiflik boʻlar edi. Talabalar shu odatni
oʻrgansin deb ataylab qoldirilgan.

### JWT

**S: JWT'ni shifrlash mumkinmi?**
Ha — bu JWE (JSON Web Encryption) deyiladi. Biz ishlatgani esa JWS
(imzolangan). Amalda JWE kamdan-kam kerak boʻladi: maxfiy maʼlumotni
token ichiga umuman yozmaslik osonroq va toʻgʻriroq.

**S: Nega `sub` satr, `int` emas?**
JWT standarti (RFC 7519) `sub` ni **StringOrURI** deb belgilaydi. Baʼzi
kutubxonalar `int` ni rad etadi yoki ogohlantirish beradi. Shuning uchun
yozayotganda `str(member_id)`, oʻqiyotganda `int(payload["sub"])`.

**S: Tokenni qayerda saqlash kerak — localStorage yoki cookie?**
Ikkalasining ham kamchiligi bor:
`localStorage` — XSS'ga ochiq (istalgan skript oʻqiy oladi);
cookie — CSRF'ga ochiq (lekin `HttpOnly` + `SameSite=Strict` bilan ancha yaxshi).
Amaliy tavsiya: refresh tokenni `HttpOnly` cookie'da, access tokenni esa
JS xotirasida (oʻzgaruvchida, `localStorage` da emas) saqlash.

**S: JWT'ni qanday bekor qilaman (masalan, telefon oʻgʻirlansa)?**
Bu — JWT'ning eng katta kamchiligi. Toza yechim yoʻq, faqat murosalar:
1. Access token muddatini juda qisqa qilish (5–15 daqiqa).
2. Bekor qilingan tokenlar roʻyxati (*denylist*) — Redis'da, `exp` gacha saqlanadi.
3. Foydalanuvchi jadvalidagi `token_version` ni oshirish va uni claim'ga yozish.
Diqqat: 2 va 3 — bu serverga holat qaytarish, yaʼni JWT'ning asosiy afzalligidan
qisman voz kechish.

**S: `type` claim'i standartda bormi?**
Yoʻq, bu — bizning qoʻshimchamiz (custom claim). Standart faqat `sub`, `exp`,
`iat`, `iss`, `aud`, `jti` ni belgilaydi. Custom claim qoʻshish mutlaqo normal;
odatda ularga nizolarning oldini olish uchun prefiks beriladi
(masalan, `https://kutubxona.uz/type`).

**S: Refresh token ham JWT boʻlishi shartmi?**
Yoʻq. Koʻp loyihalarda refresh token — shunchaki bazadagi tasodifiy satr.
Uning afzalligi: bazada boʻlgani uchun **oson bekor qilinadi**. Biz JWT
qilganmiz, chunki bu bir xil kod bilan ishlashga imkon beradi va dars uchun
soddaroq.

**S: `exp` ni tekshirishni oʻzim yozishim kerakmi?**
Yoʻq, PyJWT `jwt.decode()` da buni **avtomatik** qiladi va
`ExpiredSignatureError` koʻtaradi. Biz faqat `exp` ning **mavjudligini**
majburiy qildik (`options={"require": [...]}`), chunki claim yoʻq boʻlsa
tekshiradigan narsa ham qolmaydi.

**S: Agar JWT bazaga tegmasa, nega bizning kodda `get_by_id` chaqirilyapti?**
Chunki token berilgandan keyin foydalanuvchi oʻchirilgan yoki bloklangan
boʻlishi mumkin. «Stateless» — «bazaga tegmaslik» emas, «**sessiya holatini**
serverda saqlamaslik». Xohlasangiz bu soʻrovni olib tashlab, tezlikka
erishasiz — lekin bloklangan foydalanuvchi tokeni tugaguncha ishlab turadi.

### FastAPI

**S: `Depends` va `Security` farqi nima?**
Funksional jihatdan `Security` — bu `Depends` ning kengaytmasi. Farqi:
`Security` OpenAPI hujjatiga xavfsizlik sxemasini qoʻshadi (Swagger'dagi
**Authorize** tugmasi shundan paydo boʻladi) va `scopes` ni qoʻllab-quvvatlaydi.
Autentifikatsiya sxemalari uchun har doim `Security`.

**S: `auto_error=False` nega kerak?**
`True` (standart) boʻlsa, sarlavha yoʻqligida FastAPI oʻzining standart `401`
ini qaytaradi va biz javob matnini nazorat qila olmaymiz. `False` bilan —
`credentials is None` boʻladi va biz **notoʻgʻri parol bilan bir xil**
javob shakllantiramiz. Bir xillik muhim: aks holda javob matni boʻyicha
sarlavha bormi-yoʻqmi degan maʼlumot sizib chiqadi.

**S: `current_admin` router funksiyasida ishlatilmayapti — bu xato emasmi?**
Yoʻq, bu FastAPI'da odatiy naqsh. Dependency ishga tushishining oʻzi
autentifikatsiyani bajaradi; qiymat kerak boʻlmasa ham. Agar qiymat umuman
kerak boʻlmasa, muqobil yozuv bor:
```python
@router.get("", dependencies=[Depends(get_current_admin)])
```

**S: `HTTPBearer` va `OAuth2PasswordBearer` farqi nima?**
`OAuth2PasswordBearer` OAuth2 oqimini nazarda tutadi: Swagger'da
`username`/`password` formasi chiqadi va u `tokenUrl` ga
`application/x-www-form-urlencoded` yuboradi. Bizning `/members/login`
esa JSON qabul qiladi, yaʼni OAuth2 emas. Shuning uchun sodda `HTTPBearer`
toʻgʻriroq — u shunchaki `Authorization: Bearer <token>` ni parslaydi.

**S: 401 xatoni `main.py` dagi global handler ushlamaydimi?**
Bizda ikki xil yoʻl bor. Servis `UnauthorizedError` koʻtarsa — global handler
uni `401` + `WWW-Authenticate: Bearer` ga aylantiradi. Admin uchun bu
notoʻgʻri boʻlgani uchun `get_current_admin` xatoni **ushlab**, oʻzining
`HTTPException` iga (`Basic realm=...`) almashtiradi. Shuning uchun
dependency'da `try/except UnauthorizedError` bor.

---

## 12. Mashqlar

Oson:

1. `GET /admins/me` ga `curl -v` bilan murojaat qilib, `WWW-Authenticate`
   sarlavhasini toping.
2. Oʻz JWT tokeningizning payload'ini base64 orqali oching va `exp` ni
   odam oʻqiydigan sanaga aylantiring.
3. Adminni `is_active=false` qilib, javob kodi `401` emas, `403` ekanini
   tekshiring va **nega** shundayligini tushuntiring.

Oʻrta:

4. `AdminService.authenticate` dagi `waste_password_time()` ni vaqtincha
   olib tashlang va mavjud/mavjud boʻlmagan login uchun javob vaqtini
   oʻlchang (`curl -w "%{time_total}\n"`). Farqni koʻrasizmi?
5. `decode_token` dagi `type` tekshiruvini olib tashlang va refresh token
   bilan `GET /members/me` ga kiring. Nega bu xavfli?
6. `AdminDetailSchema` ga `password: str` maydonini qoʻshib koʻring va
   `GET /admins/me` javobiga qarang. Keyin qaytarib oʻchiring.

Qiyin:

7. Aʼzolar uchun ham `POST /members/logout` qiling: Redis'da denylist
   yuriting va `get_current_member` da tekshiring. Token `exp` gacha
   saqlansin.
8. Parol oʻzgarganda barcha eski JWT'lar bekor boʻlsin: `Members` ga
   `password_changed_at` ustunini qoʻshing va uni token `iat` i bilan solishtiring.
9. `/members/login` ga rate limiting qoʻshing: bir IP uchun daqiqasiga
   5 ta urinish, keyin `429 Too Many Requests`.
10. Adminlarga rol qoʻshing (`superadmin` / `moderator`) va `Security`
    scopes yordamida endpoint'larni ajrating.

---

## Qisqacha xulosa

* **Autentifikatsiya** — kimsan (`401`); **avtorizatsiya** — nima mumkin (`403`).
* Parol **hech qachon** ochiq saqlanmaydi va **hech qachon** javobga tushmaydi.
* **base64 — shifrlash emas.** Basic Auth'da ham, JWT'da ham. HTTPS majburiy.
* **Basic Auth**: sodda, holatsiz, har soʻrovda parol, bekor qilish oson,
  muddat yoʻq. Ichki asboblar uchun.
* **JWT**: imzolangan maʼlumot, tez, muddatli, bekor qilish qiyin.
  Ommaviy API uchun.
* Xato xabarlari **bir xil** boʻlsin — hujumchiga maʼlumot bermang.
* Muhim tanlovlar kodda **izoh bilan** yozilgan — ularni oʻqing.
