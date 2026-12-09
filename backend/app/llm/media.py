"""Společné zpracování příloh pro LLM klienty (obrázky, PDF)."""

from __future__ import annotations

import io

from .base import FilePart


class LLMError(RuntimeError):
    """Chyba volání LLM s hláškou srozumitelnou pro uživatele."""


SUPPORTED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}


def _to_jpeg(img, max_side: int, max_bytes: int) -> bytes:
    img.thumbnail((max_side, max_side))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    for quality in (85, 70, 55):
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        if buf.tell() <= max_bytes:
            break
    return buf.getvalue()


def prepare_image(part: FilePart, *, max_side: int, max_bytes: int, always_resize: bool = False) -> tuple[str, bytes]:
    """Vrátí (media_type, data). Velké nebo nepodporované obrázky zmenší a převede na JPEG.

    `always_resize` – vždy zmenšit na `max_side` (lokální modely: menší obrázek = rychlejší odpověď).
    """
    raw = part.path.read_bytes()
    if not always_resize and part.media_type in SUPPORTED_IMAGE_TYPES and len(raw) <= max_bytes:
        return part.media_type, raw

    from PIL import Image, ImageOps

    try:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)  # fotky z mobilu: správná orientace
    except Exception as e:  # noqa: BLE001
        raise LLMError(f"Obrázek „{part.name}“ nelze přečíst (podporované: JPEG, PNG, GIF, WebP)") from e
    if always_resize and max(img.size) <= max_side and part.media_type in SUPPORTED_IMAGE_TYPES and len(raw) <= max_bytes:
        return part.media_type, raw
    return "image/jpeg", _to_jpeg(img, max_side, max_bytes)


def pdf_to_images(part: FilePart, *, max_pages: int, max_side: int, max_bytes: int) -> list[bytes]:
    """Vykreslí stránky PDF do JPEG obrázků (pro modely, které PDF nečtou přímo)."""
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(str(part.path))
    except Exception as e:  # noqa: BLE001
        raise LLMError(f"PDF „{part.name}“ nelze otevřít") from e
    try:
        pages = []
        for i in range(min(len(pdf), max_pages)):
            page = pdf[i]
            w, h = page.get_size()
            scale = max_side / max(w, h)
            pages.append(_to_jpeg(page.render(scale=scale).to_pil(), max_side, max_bytes))
        return pages
    finally:
        pdf.close()
