"""Yuklangan fayllarni lokal diskda saqlash.

Fayllar bazada emas, diskda saqlanadi — bazaga esa faqat **yo'l** yoziladi.
Nega shunday?

* Baza har bir zaxira nusxada (backup) fayllar bilan birga ko'chiriladi va
  bir necha megabaytlik rasmlar uni tezda o'nlab gigabaytga aylantiradi;
* rasmni bazadan berish uchun har safar SQL so'rov va ilova jarayoni kerak,
  diskdagi faylni esa web-server to'g'ridan-to'g'ri, ilovaga tegmasdan
  uzatadi.

Saqlash tuzilishi:

    media/
      books/
        covers/    <- muqova rasmlari
        files/     <- kitob fayllari (pdf, epub, ...)

Bazada `media/` gacha bo'lgan qism emas, undan keyingi nisbiy yo'l
(`books/covers/3f2a....jpg`) saqlanadi. Shunda `MEDIA_ROOT` ni
o'zgartirish uchun bazadagi yozuvlarga tegish shart emas.

Bu modul tashqi xizmatlarga (S3 va h.k.) bog'lanmagan, lekin funksiyalar
ataylab shunday ajratilgan: kelajakda saqlash joyi o'zgarsa, faqat shu
fayl qayta yoziladi, servis va router qatlamlari o'zgarishsiz qoladi.
"""

import uuid
from pathlib import Path, PurePosixPath

from fastapi import UploadFile

from loggers import get_logger
from src.config import settings
from src.core.exceptions import AppError

logger = get_logger(__name__)

# Ruxsat etilgan kengaytmalar — "oq ro'yxat" (whitelist) tamoyili bo'yicha:
# nima mumkinligi sanab o'tiladi, qolgani taqiqlanadi. Teskarisi ("qora
# ro'yxat") ishlamaydi — hamma xavfli kengaytmani oldindan bilib bo'lmaydi.
IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
FILE_EXTENSIONS = frozenset({".pdf", ".epub", ".txt", ".docx"})

# Fayl diskka bo'lak-bo'lak yoziladi. 1 MB — oqilona bo'lak: xotirada butun
# fayl saqlanmaydi, lekin disk ham juda mayda yozuvlar bilan bezovta
# qilinmaydi.
CHUNK_SIZE = 1024 * 1024

# Kitob rasmlari va fayllari uchun papkalar (`media/` ichida).
BOOK_IMAGE_DIR = "books/covers"
BOOK_FILE_DIR = "books/files"


class UploadError(AppError):
    """Yuklangan fayl talablarga javob bermadi.

    `AppError` dan meros olgani uchun `src.main` dagi handler uni avtomatik
    HTTP javobga o'giradi — router'da alohida `try/except` yozish shart emas.
    """

    status_code = 400
    detail = "Invalid upload"


def _validate_extension(filename: str | None, allowed: frozenset[str]) -> str:
    """Fayl kengaytmasini tekshiradi va uni kichik harflarda qaytaradi.

    Faqat kengaytma olinadi, foydalanuvchi bergan nomning qolgan qismi
    tashlab yuboriladi. Sabab — `../../.env` yoki `.bashrc` kabi nomlar:
    ular diskka o'sha holicha yozilsa, yuklovchi papkadan chiqib ketib,
    begona faylni almashtirib qo'yishi mumkin (*path traversal* hujumi).

    Args:
        filename: Brauzer yuborgan original nom.
        allowed: Ruxsat etilgan kengaytmalar to'plami.

    Returns:
        Nuqta bilan boshlanadigan kengaytma, masalan `.jpg`.

    Raises:
        UploadError: Kengaytma yo'q yoki ro'yxatda emas.
    """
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


async def _write_to_disk(upload: UploadFile, target: Path, max_bytes: int) -> int:
    """Faylni bo'lak-bo'lak diskka yozadi va hajmini nazorat qiladi.

    Hajm `Content-Length` sarlavhasiga qarab emas, haqiqatda yozilgan
    baytlarni sanab tekshiriladi: sarlavhani mijoz yozadi va u yolg'on
    bo'lishi mumkin.

    Chegaradan oshgani aniqlanishi bilanoq yozish to'xtaydi va yarim
    yozilgan fayl o'chiriladi — aks holda diskda "chala" fayllar to'planib
    qolardi.

    Args:
        upload: FastAPI bergan yuklangan fayl obyekti.
        target: Yozib qo'yiladigan to'liq yo'l.
        max_bytes: Ruxsat etilgan eng katta hajm.

    Returns:
        Yozilgan baytlar soni.

    Raises:
        UploadError: Fayl chegaradan katta yoki bo'sh.
    """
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


async def save_upload(
    upload: UploadFile,
    *,
    subdir: str,
    allowed_extensions: frozenset[str],
    max_size_mb: int,
) -> str:
    """Yuklangan faylni saqlaydi va bazaga yoziladigan nisbiy yo'lni qaytaradi.

    Fayl nomi original nomdan olinmaydi — u `uuid4` bilan yangidan
    yasaladi. Buning uchta sababi bor:

    1. **Xavfsizlik** — foydalanuvchi bergan nom diskka umuman tushmaydi;
    2. **To'qnashuv** — ikki foydalanuvchi `muqova.jpg` yuborsa, biri
       ikkinchisining faylini o'chirib yuborardi;
    3. **Mos kelmaslik** — kirill, bo'shliq va emoji bo'lgan nomlar ba'zi
       fayl tizimlarida muammo tug'diradi.

    Args:
        upload: FastAPI bergan yuklangan fayl.
        subdir: `media/` ichidagi papka, masalan `books/covers`.
        allowed_extensions: Ruxsat etilgan kengaytmalar.
        max_size_mb: Chegara, megabaytda.

    Returns:
        `media/` ga nisbatan yo'l, masalan `books/covers/3f2a....jpg`.

    Raises:
        UploadError: Format yoki hajm talabga mos emas.
    """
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


def delete_stored_file(relative_path: str | None) -> None:
    """Saqlangan faylni diskdan o'chiradi.

    Yo'q faylni o'chirish xato hisoblanmaydi: bu funksiya kitob
    yangilanganda va o'chirilganda chaqiriladi, u paytda fayl allaqachon
    qo'lda o'chirilgan bo'lishi mumkin. Bazadagi yozuv bilan diskdagi
    holat bir-biriga to'liq mos kelishiga kafolat yo'q, shuning uchun bu
    yerda "yo'q bo'lsa — yaxshi" tamoyili ishlaydi.

    Args:
        relative_path: `media/` ga nisbatan yo'l yoki `None`.
    """
    if not relative_path:
        return

    target = settings.media_root_path / relative_path

    try:
        target.unlink(missing_ok=True)
    except OSError as exc:
        # Diskda muammo bo'lsa ham amal to'xtamaydi: bazadagi yozuv baribir
        # o'chadi, diskda esa "yetim" fayl qoladi. Uni keyinchalik tozalash
        # mumkin, lekin foydalanuvchi so'rovini shu sababli rad etish
        # noto'g'ri bo'lardi.
        logger.error("Faylni o'chirib bo'lmadi: %s (%s)", relative_path, exc)
        return

    logger.info("Fayl o'chirildi: %s", relative_path)


def build_media_url(relative_path: str | None) -> str | None:
    """Nisbiy yo'ldan mijoz ochadigan URL yasaydi.

    Bazada `books/covers/3f2a.jpg` saqlanadi, mijozga esa
    `/media/books/covers/3f2a.jpg` kerak. Prefiksni bazaga yozmaslik
    ataylab: u sozlamada o'zgarsa, eski yozuvlar buzilmaydi.

    Args:
        relative_path: `media/` ga nisbatan yo'l yoki `None`.

    Returns:
        URL yoki fayl biriktirilmagan bo'lsa `None`.
    """
    if not relative_path:
        return None

    return f"{settings.MEDIA_URL_PREFIX}/{relative_path}"
