# Autentifikatsiya va avtorizatsiya: Basic Auth, JWT va RBAC

> Kutubxona API (`fastapi-kutibxona`) misolida.
> Bu hujjat dars materiali sifatida yozilgan: har bir mavzu avval nazariy,
> keyin loyihadagi haqiqiy kod bilan koʻrsatilgan. Oxirida savol-javob boʻlimi bor.
>
> Dars ikki qismdan iborat. **1–7-boʻlimlar — autentifikatsiya**: «sen
> kimsan?» degan savol va uning ikki xil javobi (Basic Auth, JWT).
> **8–9-boʻlimlar — avtorizatsiya**: «senga nima mumkin?» degan savol va
> uning javobi (RBAC: rollar va ruxsatlar). Ikkinchi qism birinchisiga
> tayanadi, shuning uchun tartib bilan oʻqilgani maʼqul.

## Mundarija

1. [Autentifikatsiya va avtorizatsiya — farqi nimada?](#1-autentifikatsiya-va-avtorizatsiya--farqi-nimada)
2. [Parolni saqlash: hash, salt, Argon2](#2-parolni-saqlash-hash-salt-argon2)
3. [HTTP Basic Auth — nazariya](#3-http-basic-auth--nazariya)
4. [Loyihada Basic Auth: admin qismi](#4-loyihada-basic-auth-admin-qismi)
5. [JWT — nazariya](#5-jwt--nazariya)
6. [Loyihada JWT: aʼzo (member) qismi](#6-loyihada-jwt-aʼzo-member-qismi)
7. [Basic Auth va JWT — taqqoslash](#7-basic-auth-va-jwt--taqqoslash)
8. [Avtorizatsiya — nazariya: RBAC](#8-avtorizatsiya--nazariya-rbac)
9. [Loyihada RBAC: admin rollari va ruxsatlar](#9-loyihada-rbac-admin-rollari-va-ruxsatlar)
10. [Amaliyot: curl va Swagger UI](#10-amaliyot-curl-va-swagger-ui)
11. [Xavfsizlik nazorat roʻyxati](#11-xavfsizlik-nazorat-roʻyxati)
12. [Tez-tez uchraydigan xatolar](#12-tez-tez-uchraydigan-xatolar)
13. [Savol-javob](#13-savol-javob)
14. [Mashqlar](#14-mashqlar)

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

Keyingi olti boʻlim — faqat **autentifikatsiya** haqida: parolni qanday
saqlash, Basic Auth va JWT qanday ishlashi. Avtorizatsiyaga esa
**8-boʻlimda** qaytamiz: u yerda «senga nima mumkin?» degan savolga
rollar va ruxsatlar orqali javob beramiz.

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

    # Admin nima qila olishi shu yerda aniqlanadi — 9-boʻlimga qarang.
    roles: Mapped[list["Roles"]] = relationship(
        secondary=admin_roles, lazy="selectin",
    )
```

**Nega `Members` jadvaliga `is_admin` bayrogʻi qoʻyilmadi?**
Chunki bitta unutilgan `WHERE` sharti oddiy foydalanuvchini adminga
aylantirib qoʻyishi mumkin. Alohida jadval — alohida autentifikatsiya oqimi,
alohida router, alohida dependency. Xatoning tasodifan sodir boʻlish ehtimoli
keskin kamayadi.

**`roles` maydoni nima qiladi?** Bu — avtorizatsiya qismi va u shu darsning
8–9-boʻlimlarida batafsil koʻriladi. Hozircha shuni bilish yetarli: jadvalda
`role` degan **ustun yoʻq**, adminning huquqlari alohida jadvallarda
saqlanadi. Hozir esa autentifikatsiyaning oʻziga qaytamiz — quyidagi kod
`roles` bilan umuman ishlamaydi.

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
Aslida bu — loyihadagi **eng sodda avtorizatsiya**: bor-yoʻgʻi «faol /
nofaol» degan ikki holat. Adminlarni bir-biridan ajratadigan granular
ruxsatlar 8–9-boʻlimlarda qoʻshiladi.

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

## 8. Avtorizatsiya — nazariya: RBAC

Birinchi boʻlimda avtorizatsiya «senga nima mumkin?» degan savolga javob
berishini aytgan edik va shu bilan uni yopib qoʻygan edik. Endi shu savolga
qaytamiz — chunki 4- va 6-boʻlimlarda qurgan tizimimizda jiddiy kamchilik
bor:

> **Har qanday faol admin — hamma narsani qila oladi.**

Kutubxonachi ham, moderator ham, bosh admin ham bir xil huquqqa ega.
Kitob qoʻshadigan xodimga admin hisobi berilgan zahoti u boshqa adminlarni
oʻchira olish huquqini ham olib qoʻyadi. Bu boʻlim — aynan shu muammoni
hal qiladigan **RBAC** haqida.

### 8.1. Uchta yondashuv: ACL, RBAC, ABAC

Avtorizatsiyani qurishning uchta keng tarqalgan usuli bor.

| | Qoida shakli | Misol | Kuchli tomoni | Zaif tomoni |
|---|---|---|---|---|
| **ACL** (Access Control List) | Kim → nima ustida | «Ali 5-kitobni tahrirlay oladi» | Eng aniq: har bir obyekt uchun alohida | Foydalanuvchi va obyekt koʻpaysa, qoidalar soni koʻpaytmaday oʻsadi |
| **RBAC** (Role-Based) | Kim → **rol** → nima qila oladi | «Ali — kutubxonachi, kutubxonachilar kitob tahrirlaydi» | Boshqarish oson: bitta rolni oʻzgartirsang, hamma egasi uchun oʻzgaradi | «Faqat **oʻz** boʻlimidagi kitobni» degan shartni ifodalay olmaydi |
| **ABAC** (Attribute-Based) | Shart → ruxsat | «Ish vaqtida, oʻz filialidagi kitobni tahrirlashi mumkin» | Eng moslashuvchan | Murakkab: qoidalarni oʻqish, sinash va nosozlikni topish qiyin |

Amalda koʻpchilik loyiha **RBAC** dan boshlaydi va kerak boʻlgan joyda
ustiga ABAC uslubidagi bitta-ikkita shart qoʻshadi. Bizning loyihada ham
shunday: asosiy tizim RBAC, lekin `/loans` da «faqat oʻz ijaralaring»
degan qoida allaqachon bor — u ABAC uslubidagi shart, faqat u rol emas,
kodda qattiq yozilgan (`member_id` tokendan olinadi).

> **Qaysi birini tanlash kerak?** Savol shunday: «huquq **kim ekaningga**
> bogʻliqmi yoki **qaysi obyektga tegayotganingga**?» Birinchisi — RBAC,
> ikkinchisi — ACL yoki ABAC. Kutubxonada kitob tahrirlash huquqi qaysi
> kitob ekaniga bogʻliq emas, shuning uchun RBAC yetarli.

### 8.2. Subject — Role — Permission uchligi

RBAC'ning butun gʻoyasi bitta jumlada: **foydalanuvchini huquqqa
toʻgʻridan-toʻgʻri bogʻlamaymiz, orasiga rol qoʻyamiz.**

```
   Admin              admin_roles              Role           role_permissions        Permission
(«kim»)          (kimda qaysi rol)          («maqom»)        (rolda qaysi huquq)      («nima mumkin»)

  root      ──────<  admin_id, role_id  >──  SUPERADMIN  ──<  role_id, perm_id  >──  book:write
  kotib     ──────<                    >──  LIBRARIAN   ──<                    >──  book:delete
  nazorat   ──────<                    >──  MODERATOR   ──<                    >──  author:write
                                                                                    ...
```

Uchta atama:

* **Subject** («kim») — huquq beriladigan tomon. Bizda bu `Admins`.
* **Role** («maqom») — nomlangan huquqlar toʻplami: `LIBRARIAN`, `MODERATOR`.
  Roldan foydalanuvchining ish oʻrnini oʻqish mumkin.
* **Permission** («nima mumkin») — bitta aniq amal: `book:delete`.
  Ruxsat rol haqida hech narsa bilmaydi.

Ikkala bogʻlanish ham **koʻpga-koʻp** (many-to-many): bitta adminda bir
nechta rol boʻlishi mumkin, bitta rol koʻp adminlarga berilishi mumkin;
bitta rolda koʻp ruxsat, bitta ruxsat koʻp rolda boʻladi. Shuning uchun
toʻrtta jadval kerak: ikkita asosiy va ikkita bogʻlovchi.

Adminning yakuniy huquqlari — **barcha rollari ruxsatlarining birlashmasi**
(union). Ikki rolda bir xil ruxsat boʻlsa, u shunchaki takrorlanadi, hech
qanday ziddiyat chiqmaydi. RBAC'ning klassik shaklida «taqiqlovchi ruxsat»
(negative permission) yoʻq — faqat berish bor, tortib olish yoʻq. Bu
ataylab: taqiqlar qoʻshilsa, «nega bu odam kira olmayapti?» degan savolga
javob topish keskin qiyinlashadi.

### 8.3. Nega `admin.role` ustuni emas?

Eng sodda yechim koʻrinib turibdi: `admins` jadvaliga bitta ustun qoʻshamiz.

```python
# Vasvasa — lekin shunday qilmaymiz
class Admins(TimestampMixin, Base):
    role: Mapped[str] = mapped_column(String(20), default="moderator")
```

Keyin kodda `if admin.role == "superadmin":` deb yozamiz. Bu 4.1-boʻlimdagi
«nega `Members` ga `is_admin` qoʻshmadik?» savolining aynan oʻzi, faqat bir
qadam yuqorida. Javob ham oʻsha:

**(1) Rol nomi kod boʻylab tarqalib ketadi.** `if admin.role == "moderator"`
degan satr oʻn joyda paydo boʻladi. Rol nomini oʻzgartirmoqchi boʻlsangiz,
oʻnalasini topishingiz kerak — bittasini unutsangiz, xato faqat ishlab
turgan tizimda bilinadi. Ruxsat kodi (`book:write`) esa rol nomiga emas,
**amalga** bogʻlanadi: rollarni istagancha qayta nomlash, birlashtirish,
boʻlish mumkin, kod tegilmaydi.

**(2) Yangi huquq — kod oʻzgarishi.** «Moderator endi kitob oʻchira olsin»
degan talab kelsa, `if` shartlarini qayta yozish, testlarni yangilash,
deploy qilish kerak. RBAC'da esa bu — bitta `PATCH /roles/3` soʻrovi.
Huquqlar **maʼlumot**, kod emas.

**(3) Bitta odam — bitta rol.** Ustun bitta qiymat saqlaydi. Kutubxonachi
ayni paytda moderator ham boʻlishi kerak boʻlsa, `"librarian,moderator"`
deb yozib, uni vergul boʻyicha ajratishga tushib qolasiz — bu allaqachon
buzilgan bogʻlovchi jadval, faqat yomonrogʻi.

**(4) Tekshirib boʻlmaydi.** «Kim `book:delete` qila oladi?» degan savolga
`admins` jadvalidan javob olib boʻlmaydi — kodni oʻqish kerak. Toʻrt jadvalda
esa bu oddiy `SELECT`.

Narxi: toʻrtta jadval, bitta migratsiya, ~200 satr kod. Kichik skriptga
ortiqcha, bir necha xodimli tizimga esa — arzon.

### 8.4. `resurs:amal` konvensiyasi

Ruxsat kodini xohlagancha nomlash mumkin (`can_delete_books`,
`DELETE_BOOK`, `perm_17`), lekin izchil konvensiya ishni ancha
yengillashtiradi. Loyihada quyidagi shakl ishlatiladi:

```
resurs : amal [ : qamrov ]

author:write        muallif qoʻshish va tahrirlash
author:delete       muallifni oʻchirish
book:write          kitob qoʻshish, tahrirlash, fayl biriktirish
book:delete         kitobni oʻchirish
loan:read:all       oʻzinikini emas, BARCHA ijaralarni oʻqish
admin:manage        adminlarni yaratish, tahrirlash, oʻchirish
```

Bu shaklning uchta foydasi bor: kodlar alifbo boʻyicha tartiblansa,
bitta resursnikilar yonma-yon turadi; prefiks boʻyicha qidirish oson
(`book:` bilan boshlanadiganlarning hammasi); va yangi ruxsat qoʻshishda
uni qanday nomlashni oʻylab oʻtirmaysiz.

**Nega `write` va `delete` alohida?** Chunki notoʻgʻri qoʻshilgan kitobni
tahrirlab tuzatish mumkin, oʻchirilganini esa — yoʻq. Muallifni oʻchirish
esa bundan ham qimmat: kaskad boʻyicha uning barcha kitoblari ham ketadi.
Umumiy qoida: **orqaga qaytarib boʻlmaydigan amal alohida ruxsat boʻlsin.**
Shu tufayli `MODERATOR` roli maʼlumot kiritadi, lekin hech narsa oʻchira
olmaydi.

**Nega `loan:read:all` da uchinchi qism bor?** Chunki «ijarani oʻqish»
huquqi har bir aʼzoda allaqachon bor — faqat oʻzinikini. Uchinchi qism —
qamrov (scope): `all` aynan «oʻzganikini ham» degan **qoʻshimcha** huquqni
bildiradi. Bu naqsh koʻp tizimda uchraydi: `read:own` / `read:all`.

### 8.5. `require_permission()` — deny by default

Ruxsatlar bazada turgani bilan hech narsa oʻzgarmaydi; ular endpoint'da
**tekshirilishi** kerak. Gʻoya sodda:

```python
@router.delete("/{book_id}")
async def delete_book(
    admin: Admins = Depends(require_permission(Permission.BOOK_DELETE)),
): ...
```

Bu satr shunday oʻqiladi: «bu endpoint'ga faqat `book:delete` ruxsatiga
ega admin kiradi». Tekshiruv funksiya tanasida emas, **imzosida** turadi —
demak uni tasodifan tushirib qoldirib boʻlmaydi va Swagger hujjatida ham
koʻrinadi.

Bu yerda muhim prinsip bor — **deny by default** («taqiq — birlamchi
holat»). Kod «bu ruxsat yoʻq boʻlsa taqiqla» demaydi; u «bu ruxsat **bor**
boʻlsagina oʻtkaz» deydi. Farq shunda: ruxsatlar roʻyxati **oq roʻyxat**
(whitelist), qora roʻyxat emas. Yangi ruxsat kodi qoʻshilganda u hech bir
rolda boʻlmaydi, yaʼni **hech kim** — hatto `SUPERADMIN` ham — undan
foydalana olmaydi, toki kimdir uni ataylab biror rolga bermaguncha.
Yangi huquq oʻz-oʻzidan tarqalmaydi.

Lekin bu prinsipning chegarasini ham bilib qoʻying: **FastAPI'ning oʻzi
deny by default emas.** Dependency yozilmagan endpoint — ochiq endpoint.
Bu shunchaki nazariy ogohlantirish emas: shu loyihaning oʻzida
`POST /authors` va `DELETE /authors/{id}` uzoq vaqt **hech qanday**
tekshiruvsiz turgan edi. Anonim `DELETE /authors/1` soʻrovi muallifni ham,
uning barcha kitoblarini ham oʻchirib yuborardi. Kod ishlayotgan edi,
testlar (agar boʻlganda) oʻtgan boʻlardi, hech qanday xato koʻrinmasdi —
chunki **unutilgan tekshiruv jimgina xato**.

Shundan ikkita amaliy xulosa:

* Yangi yozuv endpoint'i qoʻshganda birinchi savol — «bunga qaysi ruxsat
  kerak?», oxirgi emas.
* Vaqti-vaqti bilan OpenAPI hujjatini koʻzdan kechiring: `security`
  maydonisiz qolgan `POST`/`PATCH`/`DELETE` bor-yoʻqligini tekshirish
  bir necha daqiqalik ish (14-boʻlimdagi mashqlarga qarang).

Umumiy qoida esa oʻzgarmaydi: xavfsizlik tizimi notoʻgʻri ishlaganda
**ortiqcha yopishi** kerak, ortiqcha ochishi emas.

Va nihoyat, 1-boʻlimdagi qoidaga qaytamiz. Endi uning ikkala yarmi ham
haqiqiy kodga ega:

| Holat | Kod | Kim qaytaradi |
|---|---|---|
| Basic Auth sarlavhasi yoʻq / parol notoʻgʻri | `401` | `get_current_admin` |
| Admin bloklangan (`is_active=false`) | `403` | `get_current_admin` |
| Admin faol, lekin kerakli ruxsat yoʻq | `403` | `require_permission` |

Ikkinchi va uchinchi qatorning ikkalasi ham `403` — va bu toʻgʻri: ikkalasida
ham «kim ekaning aniq, lekin bunga haqqing yoʻq». Qayta login qilish
ikkalasida ham yordam bermaydi. Aynan shu — `401` bilan `403` ni ajratuvchi
chegara.

---

## 9. Loyihada RBAC: admin rollari va ruxsatlar

Endi nazariyani kodga aylantiramiz. Diqqat qiling: bu boʻlimda
**autentifikatsiya umuman oʻzgarmaydi**. Basic Auth qanday boʻlsa shunday
qoladi, `get_current_admin` ham. Faqat uning ustiga yangi qatlam qoʻshiladi.

### 9.1. Modellar — toʻrtta jadval

```python
# src/database/models/role.py

role_permissions = Table(                                    # (1)
    "role_permissions",
    Base.metadata,
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"),
           primary_key=True),
    Column("permission_id", ForeignKey("permissions.id", ondelete="CASCADE"),
           primary_key=True),
)

admin_roles = Table(
    "admin_roles",
    Base.metadata,
    Column("admin_id", ForeignKey("admins.id", ondelete="CASCADE"),
           primary_key=True),
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"),
           primary_key=True),
    Column("granted_at", DateTime(),
           server_default=text("TIMEZONE('utc', now())"), nullable=False),
)


class Roles(TimestampMixin, Base):
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True,
                                      nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(255), default=None)
    is_protected: Mapped[bool] = mapped_column(default=False)        # (2)

    permissions: Mapped[list["Permissions"]] = relationship(
        secondary=role_permissions, lazy="selectin",                 # (3)
    )


class Permissions(TimestampMixin, Base):
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(100), unique=True,
                                      nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(255), default=None)
```

```python
# src/database/models/admin.py

class Admins(TimestampMixin, Base):
    # ... eski maydonlar oʻzgarmagan ...

    roles: Mapped[list["Roles"]] = relationship(
        secondary=admin_roles, lazy="selectin",
    )
```

**(1) Nega bogʻlovchi jadvallar `Table`, ORM klass emas?** Chunki
`role_permissions` yozuvining mustaqil «shaxsi» yoʻq — u faqat ikkita
tashqi kalitni bogʻlaydi. Uni `class RolePermissions(Base)` qilib yozsak,
kodda hech qachon toʻgʻridan-toʻgʻri ishlatmaydigan obyekt turi paydo
boʻlardi. SQLAlchemy'da bunday jadvallar uchun Core `Table` — standart
yechim, `relationship(secondary=...)` esa uni oʻzi boshqaradi.

Qoida sodda: **bogʻlanishning oʻzida maʼlumot boʻlsa — ORM klass, boʻlmasa —
`Table`.** `admin_roles` da `granted_at` bor, lekin u shunchaki xizmat
belgisi: hech qayerda oʻqilmaydi, biznes mantiqda ishtirok etmaydi.

**(2) `is_protected` nega kerak?** Bu — `SUPERADMIN` rolini oʻchirishdan
va tarqatishdan himoya qiladigan bayroq. Uni rol **nomi** bilan tekshirmadik
(`if role.name == "SUPERADMIN"`), chunki nom oʻzgarsa himoya jimgina
yoʻqolardi. Bayroq esa nomdan mustaqil.

**(3) `lazy="selectin"`** — keyingi boʻlimning butun mavzusi.

> **`__tablename__` qani?** Loyihada u avtomatik yasaladi: `src/database/base.py`
> dagi `declared_attr` klass nomini snake_case'ga oʻgiradi, shuning uchun
> `Roles` → `roles`. Bogʻlovchi `Table` lar esa ORM klass emas, ularning nomi
> birinchi argument sifatida qoʻlda beriladi.

### 9.2. `lazy="selectin"` va N+1 muammosi

Bu — RBAC'ni async SQLAlchemy'da qurishdagi eng koʻp qoqiladigan joy.

Ruxsat tekshiruvi `admin.roles` ga tegadi, u esa oʻz navbatida
`role.permissions` ga. SQLAlchemy standart holatda bogʻlanishlarni
**yalqov** (lazy) yuklaydi: obyektga tegilgan paytda yangi `SELECT`
yuboradi. Sinxron kodda bu shunchaki sekin ishlaydi, **async kodda esa
umuman ishlamaydi**:

```
sqlalchemy.exc.MissingGreenlet: greenlet_spawn has not been called;
can't call await_only() here.
```

Sabab: yalqov yuklash oddiy atribut oʻqish paytida sodir boʻladi
(`admin.roles`), u yerda esa `await` yozib boʻlmaydi. Async drayver esa
`await` siz soʻrov yubora olmaydi.

Ikkita yechim bor va biz ikkinchisini tanladik:

| | Yechim | Kamchiligi |
|---|---|---|
| a | Har bir soʻrovda `selectinload(Admins.roles)` yozish | Bitta repo metodida unutilsa — ish vaqtida qulaydi. `session.refresh()` dan keyin esa baribir yoʻqoladi |
| b | Modelda `lazy="selectin"` eʼlon qilish | Har doim ishlaydi, unutib boʻlmaydi. Narxi: `Admins` yuklangan har safar +2 soʻrov |

(a) variantining qoqinadigan joyi aniq: `AdminService.create()` va
`update()` `session.refresh(admin)` chaqiradi, u esa obyektning barcha
atributlarini «eskirgan» deb belgilaydi. Keyin `admin.roles` ga tegilsa —
yana oʻsha `MissingGreenlet`. Modelda eʼlon qilingan `lazy="selectin"` esa
`refresh()` dan keyin ham amal qiladi.

`selectin` strategiyasi N+1 ni ham yoʻq qiladi. Nomi shundan: SQLAlchemy
avval asosiy obyektlarni oladi, keyin ularning ID'lari boʻyicha **bitta**
`WHERE id IN (...)` soʻrovi yuboradi. Rol soni nechta boʻlishidan qatʼi
nazar soʻrovlar soni oʻzgarmaydi:

```
SELECT ... FROM admins WHERE username = $1        -- adminning oʻzi
SELECT ... FROM roles JOIN admin_roles WHERE admin_id IN ($1)   -- rollari
SELECT ... FROM permissions JOIN role_permissions WHERE role_id IN ($1,$2)
```

Aynan **uchta** soʻrov. Buni oʻzingiz koʻrishingiz mumkin: `.env` da
`DB_ECHO=True` qoʻying va `GET /admins/me` ga bitta soʻrov yuboring.

> **Nega rollarni Redis'ga keshlamaymiz?** Loyihada kitob va muallif
> roʻyxatlari keshlanadi — ular kam oʻzgaradi. Ruxsatlar ham kam
> oʻzgaradi, lekin bu yerda eskirgan kesh — shunchaki eski maʼlumot emas,
> **xavfsizlik teshigi**: rol bekor qilinganidan keyin ham olib tashlangan
> huquq TTL tugaguncha ishlab turardi. Ustiga-ustak, Basic Auth har soʻrovda
> Argon2 tekshiruvi qiladi (~50 ms) — uning yonida uchta indeksli `SELECT`
> (~1 ms) sezilmaydi ham.

### 9.3. Migratsiya: jadvallar va boshlangʻich maʼlumot

```python
# alembic/versions/e3a7c81d5b42_add_rbac_tables.py

PERMISSIONS: list[tuple[str, str]] = [
    ("author:write",  "Muallif qoʻshish va tahrirlash"),
    ("book:delete",   "Kitobni oʻchirish"),
    # ... jami 11 ta ...
]

ROLES: dict[str, dict] = {
    "SUPERADMIN": {"is_protected": True,  "permissions": [...barchasi...]},
    "LIBRARIAN":  {"is_protected": False, "permissions": [...5 ta...]},
    "MODERATOR":  {"is_protected": False, "permissions": [...3 ta...]},
}


def upgrade() -> None:
    op.create_table("roles", ...)
    op.create_table("permissions", ...)
    op.create_table("role_permissions", ...)
    op.create_table("admin_roles", ...)
    _seed()                                                   # (1)


def _seed() -> None:
    op.bulk_insert(permissions_table, [...])
    op.bulk_insert(roles_table, [...])

    connection = op.get_bind()                                # (2)
    permission_ids = dict(connection.execute(
        sa.select(permissions_table.c.code, permissions_table.c.id)).all())
    role_ids = dict(connection.execute(
        sa.select(roles_table.c.name, roles_table.c.id)).all())

    op.bulk_insert(role_permissions_table, [...])

    existing_admin_ids = [...]                                # (3)
    op.bulk_insert(admin_roles_table, [
        {"admin_id": aid, "role_id": role_ids["SUPERADMIN"]}
        for aid in existing_admin_ids
    ])
```

**(1) Nega seed alohida skriptda emas, migratsiyada?** Chunki boʻsh
`roles` jadvali bilan tizim **oʻzini oʻzi qulflab qoʻyadi**: birorta adminda
rol boʻlmaydi, demak hech kim `require_permission` dan oʻta olmaydi, demak
`POST /roles` ham ishlamaydi — birinchi rolni yaratishning yoʻli qolmaydi.
`alembic upgrade head` dan keyin tizim **darrov ishlaydigan** holatda
boʻlishi kerak.

**(2) Nega ID'lar bazadan oʻqiladi?** `id` avtoinkrement, yaʼni qiymatlari
oldindan nomaʼlum. `op.get_bind()` migratsiya ishlayotgan ulanishni beradi;
`code → id` va `name → id` lugʻatlari shu orqali olinadi va bogʻlovchi
jadval ular bilan toʻldiriladi.

**(3) Mavjud adminlar.** Migratsiyadan oldin bazada allaqachon adminlar bor
edi — va ular RBAC joriy qilingan zahoti **rolsiz**, yaʼni huquqsiz qolardi.
Shuning uchun migratsiya oxirida ularning hammasiga `SUPERADMIN` beriladi.
Umumiy qoida: **migratsiya mavjud maʼlumotni ishlamaydigan holatga
tushirmasligi kerak.**

> **Nega migratsiya `src.core.permissions` ni import qilmaydi?** Ruxsat
> kodlari fayl ichida qoʻlda takrorlangan — bu ataylab. Migratsiya —
> **tarixiy hujjat**: u yozilgan paytdagi holatni ifodalaydi. Enum'dan
> import qilinsa, kelajakda kimdir enum qiymatini oʻzgartirgan zahoti bu
> eski migratsiya boshqa muhitda boshqacha natija berib qolardi. Migratsiya
> hech qachon «bugungi kod» ga tayanmasligi kerak.

`downgrade()` esa teskari tartibda ishlaydi: avval bogʻlovchi jadvallar,
keyin asosiylari — chunki tashqi kalitlar shunga majbur qiladi.

### 9.4. Ruxsat kodlari: `Permission(StrEnum)`

```python
# src/core/permissions.py

class Permission(StrEnum):
    AUTHOR_WRITE = "author:write"
    BOOK_DELETE = "book:delete"
    LOAN_READ_ALL = "loan:read:all"
    # ...


def admin_has_permission(admin: "Admins", code: str) -> bool:
    return any(
        permission.code == code
        for role in admin.roles
        for permission in role.permissions
    )
```

`StrEnum` (Python 3.11+) — aʼzolari bir vaqtning oʻzida haqiqiy `str`.
Yaʼni `Permission.BOOK_WRITE == "book:write"` rost, bazaga oddiy satr
boʻlib yoziladi, lekin Pydantic sxemasida maydon turi sifatida ham
ishlaydi. Buning foydasi darrov koʻrinadi: `POST /roles` ga
`{"permission_codes": ["book:fly"]}` yuborilsa, soʻrov servisga yetib
bormasdan `422` bilan rad etiladi va javobda mavjud qiymatlar roʻyxati
koʻrsatiladi.

`admin_has_permission()` da **birorta SQL soʻrovi yoʻq** — 9.2-boʻlimdagi
`lazy="selectin"` tufayli rollar ham, ruxsatlar ham admin oʻqilgan paytda
birga yuklangan. Bu oddiy Python siklidan iborat funksiya.

> **Diqqat:** enum'ga yangi qiymat qoʻshish yetarli emas — u bazaga ham
> tushishi kerak (yangi migratsiya orqali). Aks holda enum'da bor, lekin
> hech bir rolga biriktirib boʻlmaydigan «oʻlik» ruxsat paydo boʻladi.

### 9.5. `require_permission()` — dependency yasovchi fabrika

```python
# src/api/v1/dependencies.py

def require_all(*codes: Permission):                              # (1)
    async def dependency(
        current_admin: Admins = Depends(get_current_admin),       # (2)
    ) -> Admins:
        missing = [c for c in codes
                   if not admin_has_permission(current_admin, c)]

        if missing:
            logger.warning("Ruxsat yetarli emas: admin_id=%s kerak=%s",
                           current_admin.id, missing)
            raise HTTPException(                                  # (3)
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permissions: {', '.join(missing)}",
            )

        return current_admin

    return dependency


def require_any(*codes: Permission): ...      # kamida bittasi yetarli
def require_permission(code: Permission):     # bitta ruxsat — qulay qoplama
    return require_all(code)
```

**(1) Bu dependency emas, dependency YASOVCHI.** Funksiya chaqirilganda
ichkaridagi `dependency` ni qaytaradi, FastAPI esa aynan oʻshani bajaradi.
Shuning uchun `Depends()` ichida qavs bor:

```python
Depends(get_current_admin)                      # qavssiz — tayyor dependency
Depends(require_permission(Permission.BOOK_WRITE))   # qavsli — avval yasaymiz
```

Nega shunday kerak? Chunki dependency'ga parametr (ruxsat kodi) uzatish
kerak, FastAPI esa dependency'ni argumentsiz chaqiradi. Ichkaridagi
funksiya tashqi funksiyaning parametrini «eslab qoladi» — bu **closure**
(yopilma) deb ataladi va Python'da dekoratorlar ham xuddi shu tarzda
ishlaydi.

**(2) `Depends` ichida `Depends`.** Ichkaridagi `dependency` ning oʻzi ham
`get_current_admin` ga tayanadi — FastAPI dependency'lar **zanjirini** oʻzi
yigʻadi: avval Basic Auth tekshiriladi, natija ichkariga uzatiladi, keyin
ruxsat tekshiriladi.

Muhim tafsilot: FastAPI bitta soʻrovda bir xil dependency'ni **faqat bir
marta** bajaradi (`use_cache=True`, standart qiymat). Yaʼni bitta
endpoint'da bir nechta `require_*` boʻlsa ham, Argon2 parol tekshiruvi
(~50 ms) bir martagina ishlaydi.

**(3) `HTTPException`, `ForbiddenError` emas.** Loyihada odatda domen
xatolari (`AppError` merosxoʻrlari) ishlatiladi va ularni global handler
HTTP javobiga aylantiradi. Lekin auth qatlami — istisno: `get_current_admin`
ham xuddi shunday `HTTPException` qaytaradi (4.4-boʻlimga qarang). Sabab:
bu qatlam allaqachon HTTP semantikasi bilan ishlaydi (`WWW-Authenticate`
sarlavhasi, sxema turi), domen mantiqi bilan emas. `require_*` esa umuman
hech qanday servisga murojaat qilmaydi — undan `AppError` kelib chiqishi
mumkin ham emas.

### 9.6. `RoleRepo` va `RoleService`

Repozitoriy odatdagidek: faqat SQL, `commit` yoʻq. Ikkita metodga eʼtibor
bering.

```python
# src/repositories/role.py

async def set_role_permissions(self, session, role_id, permission_ids):
    await session.execute(
        delete(role_permissions).where(role_permissions.c.role_id == role_id)
    )
    if permission_ids:
        await session.execute(insert(role_permissions), [...])
    await session.flush()


async def count_admins_with_role(self, session, role_id) -> int:
    stmt = select(func.count()).where(admin_roles.c.role_id == role_id)
    ...
```

`set_role_permissions()` ORM kolleksiyasi (`role.permissions`) bilan
ishlamaydi — bitta `DELETE` va bitta `INSERT` yuboradi. Sabab: kolleksiyani
oʻzgartirish uchun u avval yuklangan boʻlishi kerak va SQLAlchemy farqni
oʻzi hisoblab, bir nechta soʻrov yuboradi. Bu yerda esa natija oldindan
maʼlum.

`count_admins_with_role()` bogʻlovchi jadvaldan toʻgʻridan-toʻgʻri sanaydi.
Nega `Roles.admins` relationship'i yoʻq? Chunki u ikki tomonlama
(`back_populates`) qilinsa, `selectin` yuklash **sikli** paydo boʻlardi:
`Roles.permissions` → `Permissions.roles` → yana `Roles.permissions`.
Shuning uchun bogʻlanishlar bir tomonlama: `Admins → Roles → Permissions`.

Servisdagi asosiy narsa esa — **xavfsizlik qopqonlari**. Ular
`AdminService.delete()` dagi «oʻzini oʻchira olmaydi / oxirgi adminni
oʻchira olmaydi» himoyalari bilan bir xil gʻoyada (4.7-boʻlim).

| Qopqon | Nima boʻladi | Nega |
|---|---|---|
| Himoyalangan rolni oʻchirish | `409 Conflict` | `SUPERADMIN` yoʻqolsa, tizimni hech kim boshqara olmaydi |
| **Imtiyoz eskalatsiyasi** | `403 Forbidden` | Eng jiddiysi — pastda alohida |
| Oʻzidan himoyalangan rolni olib tashlash | `409` | «Eshikni ichkaridan qulflab, kalitni tashqariga tashlash» |
| Himoyalangan rolning oxirgi egasi | `409` | Tizim boshqaruvsiz qolmasin |
| Bazada yoʻq ruxsat kodi | `404` + roʻyxat | Jim qolib kamroq ruxsat berishdan koʻra aniq xato afzal |
| Rol oʻchirilganda uning egalari | Hisoblari saqlanadi | `CASCADE` faqat `admin_roles` qatorini oʻchiradi. Taʼsirlangan adminlar soni logga yoziladi |

Imtiyoz eskalatsiyasi (privilege escalation) — alohida eʼtiborga loyiq:

```python
# src/services/role_service.py

def _guard_protected_role(self, role: Roles, current_admin: Admins) -> None:
    if not role.is_protected:
        return
    if admin_has_role(current_admin, SUPERADMIN_ROLE):
        return

    logger.warning("Imtiyoz eskalatsiyasiga urinish toʻsildi: "
                   "admin_id=%s role=%s", current_admin.id, role.name)
    raise ForbiddenError("Only a SUPERADMIN can manage a protected role")
```

Muammo shunday: `role:assign` ruxsatiga ega admin **rollarni tarqata
oladi**. Agar bu tekshiruv boʻlmasa, u oʻziga `SUPERADMIN` rolini berib,
bir soʻrovda cheksiz huquqqa ega boʻlardi. Yaʼni `role:assign` amalda
«hamma narsa mumkin» degan maʼnoni anglatib qolardi.

Umumiy prinsip: **oʻzingda boʻlmagan huquqni boshqaga bera olmasliging
kerak.** Bu qoida buzilgan har qanday tizimda ruxsatlar ierarxiyasi
qogʻozda qoladi, amalda esa yoʻq.

Eʼtibor bering: bu tekshiruv `require_permission` da emas, **servisda**
turadi. Sabab: `require_permission` faqat «shu endpoint'ga kirsa
boʻladimi?» degan savolga javob beradi, «aynan shu rolni aynan shu odamga
berish mumkinmi?» degan savolga esa maʼlumotni (rolni, joriy adminni)
koʻrmasdan javob berib boʻlmaydi. Bu — biznes qoidasi, marshrut qoidasi
emas.

> **«Kim rol berdi?» qayerda saqlanadi?** `admin_roles` jadvalida
> `granted_by_admin_id` ustuni yoʻq — u boʻlsa jadvalda `admins.id` ga
> **ikkita** tashqi kalit boʻlardi va SQLAlchemy `secondary=admin_roles`
> uchun join shartini aniqlay olmay, `AmbiguousForeignKeysError` berardi.
> Shuning uchun bu maʼlumot `logger.info` orqali qayd etiladi. Toʻliq audit
> kerak boʻlsa — alohida `audit_log` jadvali kerak boʻladi (11-boʻlimdagi
> «hali qilinmaganlar» roʻyxatiga qarang).

### 9.7. Endpoint'lar va kerakli ruxsatlar

Yangi `/roles` router'i (`src/api/v1/routers/role.py`):

| Metod | Yoʻl | Kerakli ruxsat |
|---|---|---|
| `GET` | `/roles` | `role:read` |
| `GET` | `/roles/permissions` | `permission:read` |
| `GET` | `/roles/{role_id}` | `role:read` |
| `POST` | `/roles` | `role:write` |
| `PATCH` | `/roles/{role_id}` | `role:write` |
| `DELETE` | `/roles/{role_id}` | `role:delete` |
| `POST` | `/roles/{role_id}/admins/{admin_id}` | `role:assign` |
| `DELETE` | `/roles/{role_id}/admins/{admin_id}` | `role:assign` |

Mavjud endpoint'lar ham RBAC'ga koʻchirildi:

| Metod | Yoʻl | Ilgari | Endi |
|---|---|---|---|
| `POST`/`PATCH` | `/authors` | **hech qanday himoya yoʻq** | `author:write` |
| `DELETE` | `/authors/{id}` | **hech qanday himoya yoʻq** | `author:delete` |
| `POST`/`PATCH` | `/books`, rasm/fayl | aʼzo tokeni | `book:write` |
| `DELETE` | `/books/{id}` | aʼzo tokeni | `book:delete` |
| `GET`/`POST`/`PATCH`/`DELETE` | `/admins` | har qanday admin | `admin:manage` |
| `GET` | `/admins/me` | har qanday admin | **oʻzgarmadi** |
| `GET` | `/loans/all` | — (yangi) | `loan:read:all` |

Ikkita tafsilotga eʼtibor bering.

**`GET /admins/me` ataylab himoyasiz qoldirildi.** U boshqaruv amali emas,
shaxsni tasdiqlash. Rolsiz admin ham oʻz profilini koʻra olishi kerak — aks
holda «nega hamma joyda 403 olyapman?» degan savolga javob topishning yoʻli
yopilardi. Javobdagi `roles` maydoni aynan shuni koʻrsatadi:

```json
{"id": 4, "username": "kotib", "is_active": true, "roles": []}
```

**Marshrutlar tartibi muhim.** `GET /roles/permissions` `GET /roles/{role_id}`
dan **oldin** eʼlon qilingan, `GET /loans/all` esa `GET /loans/{loan_id}` dan
oldin. Starlette marshrutlarni yozilish tartibida solishtiradi: agar
`{role_id}` oldinroq boʻlsa, `"permissions"` satri unga mos kelib qolib,
`int` ga aylantirishda `422` chiqardi. Bu — FastAPI'da eng koʻp uchraydigan
«tushunarsiz 422» ning sababi.

### 9.8. Buzuvchi oʻzgarish: `/books` yozish aʼzodan adminga oʻtdi

Bu oʻzgarish mijoz kodini buzadi, shuning uchun alohida ajratib
koʻrsatamiz.

Ilgari `POST /books` `get_current_member` talab qilardi — yaʼni istalgan
roʻyxatdan oʻtgan **oddiy oʻquvchi** katalogga kitob qoʻsha, tahrirlay va
oʻchira olardi. `/authors` da esa umuman hech qanday dependency yoʻq edi:
anonim `DELETE /authors/1` soʻrovi muallifni va u bilan birga uning
**barcha kitoblarini** oʻchirib yuborardi.

Endi ikkalasi ham admin talab qiladi. Bu faqat ruxsat darajasining emas,
**autentifikatsiya sxemasining** oʻzgarishi:

```bash
# Ilgari
curl -X POST http://127.0.0.1:8888/books \
     -H "Authorization: Bearer $ACCESS" -F title=... -F author_id=1

# Endi
curl -X POST http://127.0.0.1:8888/books \
     -u kotib:kotibparol1 -F title=... -F author_id=1
```

Aʼzo tokeni bilan yuborilgan soʻrov endi `401` oladi, chunki `HTTPBasic`
`Bearer` sarlavhasini tanimaydi.

`GET` soʻrovlari oʻzgarmadi — katalogni koʻrish hamma uchun ochiq
qolaveradi va keshlanishda davom etadi.

> **Bunday oʻzgarishni qanday chiqarish kerak?** Haqiqiy loyihada uni
> darrov emas, bosqichma-bosqich joriy qilishardi: avval ikkala usulni ham
> qabul qilish, mijozlarni ogohlantirish, logda eski usul necha marta
> ishlatilayotganini kuzatish, keyin oʻchirish. Bizda bu oʻquv loyihasi va
> tashqi mijoz yoʻq, shuning uchun oʻzgarish bir qadamda qilindi.

### 9.9. Birinchi admin — yana «tovuq va tuxum»

4.6-boʻlimda birinchi adminni CLI skript orqali yaratganimizni koʻrgan
edik. RBAC qoʻshilgach, oʻsha muammoning ikkinchi qatlami paydo boʻladi:
**rolsiz admin hech narsa qila olmaydi**, rolni esa faqat mavjud
`SUPERADMIN` bera oladi.

Shuning uchun skript adminni yaratgach, unga darrov `SUPERADMIN` ni ham
biriktiradi:

```python
# scripts/create_admin.py

async with session_factory() as session:
    role = await role_repo.get_by_name(session=session, name=SUPERADMIN_ROLE)

    if role is None:                                   # (1)
        sys.exit(f"Xato: '{SUPERADMIN_ROLE}' roli topilmadi. "
                 "Avval `alembic upgrade head` ni bajaring.")

    admin = await service.create(session=session, data=data)
    await role_repo.assign_role_to_admin(session=session,
                                         admin_id=admin.id, role_id=role.id)
    await session.commit()
```

**(1) Rol adminni yaratishdan OLDIN tekshiriladi.** Migratsiyalar
bajarilmagan boʻlsa, hech narsa yozilmasin — aks holda bazada rolsiz,
yaʼni foydasiz admin qolib ketardi va uni tuzatish uchun yana oʻsha
muammoga qaytardik.

Natija:

```bash
python -m scripts.create_admin --username root --full-name "Bosh admin"
# Admin yaratildi: id=1, username=root, rol=SUPERADMIN
```

---

## 10. Amaliyot: curl va Swagger UI

Serverni ishga tushiring:

```bash
python -m src.main          # yoki: uvicorn src.main:app --port 8888 --reload
```

### 10.1. Basic Auth (admin)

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
#  "full_name":"Bosh admin","is_active":true,
#  "roles":[{"id":1,"name":"SUPERADMIN"}]}

# 4. Xuddi shu narsa, qoʻlda
curl -H "Authorization: Basic $(echo -n 'root:rootparol1' | base64)" \
     http://127.0.0.1:8888/admins/me

# 5. Yangi admin qoʻshish
curl -u root:rootparol1 -X POST http://127.0.0.1:8888/admins \
     -H "Content-Type: application/json" \
     -d '{"username":"kotib","full_name":"Ikkinchi admin","password":"kotibparol1"}'
```

### 10.2. JWT (aʼzo)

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

### 10.3. Swagger UI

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

### 10.4. RBAC: rol va ruxsat bilan ishlash

```bash
# 1. Mavjud ruxsatlar roʻyxati — migratsiya nima ekkanini koʻramiz
curl -u root:rootparol1 http://127.0.0.1:8888/roles/permissions
# [{"id":1,"code":"author:write","description":"Muallif qoʻshish va tahrirlash"}, ...]

# 2. Rollar va ularning ruxsatlari
curl -u root:rootparol1 http://127.0.0.1:8888/roles

# 3. Yangi rol yasaymiz — faqat kitob qoʻshish huquqi bilan
curl -u root:rootparol1 -X POST http://127.0.0.1:8888/roles \
     -H "Content-Type: application/json" \
     -d '{"name":"KATALOGCHI","description":"Faqat katalog","permission_codes":["book:write"]}'
# 201 Created

# 4. Enum'da yoʻq kod -> 422, servisga yetib ham bormaydi
curl -u root:rootparol1 -X POST http://127.0.0.1:8888/roles \
     -H "Content-Type: application/json" \
     -d '{"name":"XATO","permission_codes":["book:fly"]}'
# 422 Unprocessable Entity + javobda ruxsat etilgan qiymatlar roʻyxati
```

Endi rolsiz adminni sinab koʻramiz. 10.1-boʻlimda yaratilgan `kotib` da
hech qanday rol yoʻq:

```bash
# 5. Rolsiz admin -> 403, lekin xabar aniq: qaysi ruxsat yetishmayapti
curl -i -u kotib:kotibparol1 http://127.0.0.1:8888/roles
# HTTP/1.1 403 Forbidden
# {"detail":"Missing permissions: role:read"}

# 6. /admins/me esa har doim ishlaydi — u boshqaruv amali emas
curl -u kotib:kotibparol1 http://127.0.0.1:8888/admins/me
# {..., "username":"kotib", "roles":[]}

# 7. Rolni biriktiramiz (rol id = 4, admin id = 2 deb faraz qilamiz)
curl -u root:rootparol1 -X POST http://127.0.0.1:8888/roles/4/admins/2
# {..., "username":"kotib", "roles":[{"id":4,"name":"KATALOGCHI"}]}

# 8. Endi kitob qoʻsha oladi
curl -u kotib:kotibparol1 -X POST http://127.0.0.1:8888/books \
     -F "title=Oʻtkan kunlar" -F "author_id=1"
# 201 Created

# 9. Lekin oʻchira olmaydi — `book:delete` berilmagan
curl -i -u kotib:kotibparol1 -X DELETE http://127.0.0.1:8888/books/1
# HTTP/1.1 403 Forbidden
# {"detail":"Missing permissions: book:delete"}
```

Xavfsizlik qopqonlarini ham sinab koʻrish mumkin (9.6-boʻlim):

```bash
# 10. Himoyalangan rolni oʻchirish -> 409
curl -i -u root:rootparol1 -X DELETE http://127.0.0.1:8888/roles/1
# {"detail":"Protected role cannot be deleted"}

# 11. Oʻzidan SUPERADMIN ni olib tashlash -> 409
curl -i -u root:rootparol1 -X DELETE http://127.0.0.1:8888/roles/1/admins/1
# {"detail":"Cannot revoke a protected role from yourself"}

# 12. Imtiyoz eskalatsiyasi: `role:assign` bor, lekin SUPERADMIN emas -> 403
curl -i -u kotib:kotibparol1 -X POST http://127.0.0.1:8888/roles/1/admins/2
# {"detail":"Only a SUPERADMIN can manage a protected role"}
```

Va nihoyat — endi himoyalangan eski endpoint'lar:

```bash
# 13. Ilgari bu soʻrov 204 qaytarardi (!), endi 401
curl -i -X DELETE http://127.0.0.1:8888/authors/1

# 14. Ilgari aʼzo tokeni yetarli edi, endi 401
curl -i -X POST http://127.0.0.1:8888/books \
     -H "Authorization: Bearer $ACCESS" -F "title=Test" -F "author_id=1"

# 15. Ijara paneli — admin barcha aʼzolarning ijaralarini koʻradi
curl -u root:rootparol1 "http://127.0.0.1:8888/loans/all?active_only=true"
```

> **N+1 yoʻqligini oʻz koʻzingiz bilan koʻring.** `.env` da `DB_ECHO=True`
> qoʻyib serverni qayta ishga tushiring va bitta `GET /admins/me` soʻrovi
> yuboring. Logda aynan **uchta** `SELECT` boʻlishi kerak: `admins`,
> `roles`, `permissions`. Adminda nechta rol, rolda nechta ruxsat
> boʻlishidan qatʼi nazar — hamisha uchta (9.2-boʻlim).

---

## 11. Xavfsizlik nazorat roʻyxati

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
| 16 | Yozuv endpoint'i himoyasiz qolgan | `require_permission()` — ruxsat berilmagan hamma narsa taqiqlangan |
| 17 | «Har qanday admin — hamma narsani qila oladi» | Rol va ruxsat: `LIBRARIAN` ≠ `SUPERADMIN` |
| 18 | Rol biriktirish huquqi = cheksiz huquq | `_guard_protected_role()` — imtiyoz eskalatsiyasi toʻsiladi |
| 19 | Oxirgi `SUPERADMIN` roldan mahrum boʻladi | `ConflictError` — oʻzidan ham, oxirgisidan ham olib boʻlmaydi |
| 20 | Ruxsatlar keshlangan | Keshlanmaydi: bekor qilingan huquq darrov ishlamay qolishi kerak |

### Hali qilinmaganlar (keyingi qadamlar)

Bu — oʻquv loyihasi. Produksiyada quyidagilar ham kerak boʻladi:

* **HTTPS** — Basic Auth va JWT uchun ikkalasi ham majburiy.
* **Rate limiting** — `/members/login` va admin endpoint'lariga daqiqasiga
  N ta urinish. Busiz parol tanlash (brute force) hech narsa bilan
  cheklanmagan.
* **Refresh token rotation** — ishlatilgan refresh token bekor qilinsin.
* **Token denylist** — «hoziroq chiqarish» (force logout) uchun.
* **Audit log** — kim, qachon, qaysi adminni oʻzgartirdi va kim kimga
  qaysi rolni berdi. Hozir bu faqat `logger.info` ga yoziladi; jiddiy
  tizimda alohida `audit_log` jadvali boʻladi (9.6-boʻlimga qarang).
* **Parol siyosati** — hozir faqat uzunlik tekshiriladi; ommabop parollar
  roʻyxati (`have i been pwned`) ham foydali.

---

## 12. Tez-tez uchraydigan xatolar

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

### `403 Missing permissions: ...`

Autentifikatsiya oʻtdi, ruxsat yetmadi. Xabarda qaysi kod kerakligi aniq
yozilgan. Tekshiring: `GET /admins/me` javobidagi `roles` boʻsh emasmi,
`GET /roles` da oʻsha rolda kerakli ruxsat bormi.

### `MissingGreenlet: greenlet_spawn has not been called`

Bogʻlanish yalqov yuklanmoqchi boʻlgan, lekin async kontekstda buni qilib
boʻlmaydi. Odatda sabab — yangi `relationship` da `lazy="selectin"` yozish
unutilgan (9.2-boʻlim).

### `422` — `/roles/permissions` yoki `/loans/all` da

Marshrutlar tartibi buzilgan: literal yoʻl `{param}` li yoʻldan **keyin**
turibdi va Starlette `"permissions"` ni `role_id` deb oʻqimoqchi boʻlyapti.
Literal yoʻlni yuqoriga koʻtaring (9.7-boʻlim).

### `AmbiguousForeignKeysError` — `secondary` jadvalda

Bogʻlovchi jadvalda bitta jadvalga **ikkita** tashqi kalit bor (masalan
`admin_id` va `granted_by_admin_id`). SQLAlchemy qaysi biri boʻyicha
bogʻlashni bilmaydi. Yechim: ortiqcha ustunni olib tashlash yoki
`primaryjoin`/`secondaryjoin` ni qoʻlda yozish.

### Yangi ruxsat qoʻshdim, lekin `422` beryapti

`Permission` enum'iga qiymat qoʻshish yetarli emas — u bazaga ham tushishi
kerak. Yangi migratsiya yozing va `alembic upgrade head` ni bajaring.

---

## 13. Savol-javob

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
login/paroli `/members/me` da ishlamaydi.

**S: Nega `Members` ga `is_admin` ustuni qoʻshib qoʻymadik? Sodda-ku?**
Sodda, lekin xavfliroq. Bitta jadvalda ikki rol boʻlsa, har bir soʻrovda
«bu odam admin emasmi?» degan shartni **unutmaslik** kerak. Bitta unutilgan
joy — butun tizim ochiq. Alohida jadval + alohida dependency bilan bunday
xato qilish uchun ancha koʻp harakat kerak boʻladi.

> Bu yerdagi «rol» soʻzi kundalik maʼnoda — «aʼzomi yoki adminmi» degan
> ajratish. U 8–9-boʻlimlardagi `Roles` **jadvali** bilan chalkashtirilmasin:
> `Roles` faqat adminlar ichida ishlaydi va ular nima qila olishini
> belgilaydi, kim ekanini emas.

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

### RBAC

**S: Nega `Security` scopes ishlatilmadi? FastAPI'da tayyor mexanizm bor-ku.**
`SecurityScopes` OAuth2 uchun moʻljallangan: scope'lar **token ichida**
keladi va tokenni bergan server ularni oldindan biladi. Bizda esa adminlar
tokensiz ishlaydi (Basic Auth), ruxsatlar bazadan oʻqiladi va ish vaqtida
API orqali oʻzgaradi. Scopes bu holatda hech narsa qoʻshmasdi, faqat
Swagger'ga chalgʻituvchi ruxsat roʻyxatini chiqarardi. Oddiy dependency
fabrikasi — soddaroq va aniqroq.

**S: Adminga bir nechta rol berish mumkinmi?**
Ha, va ruxsatlar **birlashadi** (union): `admin_has_permission()` barcha
rollar boʻyicha yuguradi. Bu — RBAC ning standart xatti-harakati.
«Taqiqlovchi» rol (masalan «bu odamga hech qachon oʻchirish mumkin emas»)
tushunchasi yoʻq: RBAC faqat ruxsat qoʻshadi, ayirmaydi.

**S: Rol oʻchirilsa, undagi adminlar nima boʻladi?**
Hisoblari saqlanadi, faqat oʻsha rol ular roʻyxatidan yoʻqoladi
(`ondelete="CASCADE"` aynan `admin_roles` qatorini oʻchiradi). Boshqa
rollari tegilmaydi. Nechta admin taʼsirlangani logga yoziladi.

**S: `role:write` bilan `role:assign` nega alohida?**
Bular butunlay boshqa xavf darajasidagi amallar. `role:write` — rolning
ichini tahrirlash; `role:assign` — kimga tegishli boʻlishini hal qilish.
Ikkinchisi ancha xavfli, shuning uchun uni alohida berish yoki bermaslik
imkoni boʻlishi kerak.

**S: `require_any()` qayerda ishlatilgan?**
Hozircha hech qayerda — u kelajak uchun tayyorlab qoʻyilgan. Bitta
endpoint bir nechta stsenariyga xizmat qilganda kerak boʻladi: masalan
«oʻz ijaralarini koʻrish» va «hammanikini koʻrish» bitta yoʻlga
birlashtirilsa.

**S: Ruxsatlarni bazada emas, faqat kodda saqlasak boʻlmasmidi?**
Boʻlardi — bu «statik RBAC» deyiladi va kichik loyihalar uchun toʻliq
yetarli. Kamchiligi: yangi rol qoʻshish yoki mavjudini tahrirlash uchun
har safar deploy kerak. Bazadagi variant esa admin panelidan boshqarish
imkonini beradi. Tanlov — «kim rollarni oʻzgartiradi?» degan savolga
bogʻliq: dasturchimi yoki tizim egasimi.

**S: Aʼzolarga (`Members`) ham rol berish kerakmasmi?**
Hozircha yoʻq: aʼzoning yagona «huquqi» — oʻz ijaralari bilan ishlash, u
esa token ichidagi ID orqali hal qilinadi. Kelajakda «VIP aʼzo koʻproq
kitob ola oladi» kabi qoidalar paydo boʻlsa — oʻsha paytda RBAC emas,
ABAC (atributga asoslangan) yoki oddiy tarif ustuni toʻgʻriroq boʻladi
(8.1-boʻlim).

---

## 14. Mashqlar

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
10. `admin_roles` ga «kim berdi» maʼlumotini toʻliq audit qilib saqlang:
    alohida `audit_log` jadvali yasang va `RoleService` dagi
    `logger.info` chaqiruvlarini unga yozishga oʻtkazing. Nega buni
    `admin_roles` ning oʻziga ustun qilib qoʻshib boʻlmasligini
    tushuntiring.

RBAC (8–9-boʻlimlar):

11. **Oson:** `GET /roles` orqali `LIBRARIAN` va `MODERATOR` rollarini
    solishtiring. Qaysi ikkita ruxsat bilan farq qiladi va nega aynan
    oʻshalar tanlangan deb oʻylaysiz?
12. **Oson:** rolsiz yangi admin yarating va u bilan `GET /admins/me`,
    `GET /roles`, `DELETE /books/1` ga murojaat qiling. Uchta javob kodini
    yozib oling va har birini izohlang.
13. **Oʻrta:** `http://127.0.0.1:8888/openapi.json` ni yuklab oling va
    unda `security` maydoni **yoʻq** boʻlgan barcha `POST`/`PATCH`/`DELETE`
    yoʻllarini toping (`python3 -c` yoki `jq` bilan). Roʻyxatdagi har bir
    yoʻl uchun ayting: bu ataylabmi yoki unutilganmi?
14. **Oʻrta:** `member:read` degan yangi ruxsat qoʻshing (migratsiya +
    enum) va `GET /members` endpoint'ini shu ruxsat bilan himoyalang.
    Migratsiyani unutib, faqat enum'ga qoʻshsangiz nima boʻlishini ham
    sinab koʻring.
15. **Oʻrta:** `require_all(Permission.BOOK_WRITE, Permission.BOOK_DELETE)`
    ni biror endpoint'ga qoʻying va `DB_ECHO=True` bilan Argon2 tekshiruvi
    necha marta ishlashini kuzating. Natijani `use_cache` orqali
    tushuntiring.
16. **Oʻrta:** `Roles` modelidagi `lazy="selectin"` ni olib tashlang va
    `GET /admins/me` ga soʻrov yuboring. Qanday xato chiqdi va nega u
    aynan async kodda chiqadi?
17. **Qiyin:** `_guard_protected_role()` ni vaqtincha olib tashlang va
    `role:assign` ruxsatiga ega, lekin SUPERADMIN boʻlmagan admin bilan
    oʻzingizga `SUPERADMIN` bering. Imtiyoz eskalatsiyasini shu tarzda
    koʻrsating, keyin himoyani qaytaring.
18. **Qiyin:** ruxsatlarni Redis'da keshlang (`admin_id → set(codes)`,
    TTL 60 s). Keyin rolni bekor qilib, eski huquq necha soniya ishlab
    turishini oʻlchang. Bu narxga arziydimi — javobingizni asoslang.
19. **Qiyin:** «taqiqlovchi» ruxsat (`deny`) tushunchasini qoʻshing:
    rolda `deny_codes` boʻlsin va u `allow` dan ustun tursin. Keyin
    oʻylab koʻring — nega koʻpchilik RBAC tizimlari buni ataylab
    qilmaydi?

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
* **RBAC**: admin → rol → ruxsat. Adminda `role` ustuni yoʻq, chunki
  huquqlar maʼlumot, kod emas — ular deploysiz oʻzgarishi kerak.
* **Deny by default**: `require_permission()` qoʻyilmagan yozuv
  endpoint'i — ochiq endpoint. Ruxsat berilmagan hamma narsa taqiqlangan
  boʻlsin, aksincha emas.
* **Rol biriktirish huquqi cheksiz huquq emas.** Himoyalangan rolni faqat
  `SUPERADMIN` tarqata oladi — busiz `role:assign` «hamma narsa mumkin»
  degani boʻlib qolardi.
* Ruxsatlar **keshlanmaydi**: bekor qilingan huquq oʻsha zahoti ishlamay
  qolishi kerak.
* Muhim tanlovlar kodda **izoh bilan** yozilgan — ularni oʻqing.
