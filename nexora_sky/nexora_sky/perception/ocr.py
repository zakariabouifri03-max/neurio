"""Local OCR. Uses pytesseract (tesseract binary) or easyocr when available.

Both engines are optional; if neither is installed the functions degrade to
returning empty text rather than raising - the verifier treats missing OCR
honestly (it does not claim text was read).
"""
from __future__ import annotations


def ocr_available() -> bool:
    try:
        import pytesseract  # noqa: F401
        return True
    except Exception:
        pass
    try:
        import easyocr  # noqa: F401
        return True
    except Exception:
        pass
    return False


def ocr_image(path: str) -> str:
    if not path or not __import__("os").path.isfile(path):
        return ""
    try:
        import pytesseract
        from PIL import Image
        return pytesseract.image_to_string(Image.open(path)).strip()
    except Exception:
        pass
    try:
        import easyocr
        reader = easyocr.Reader(["en"], gpu=False)
        out = reader.readtext(path, detail=0)
        return " ".join(out).strip()
    except Exception:
        return ""
