import io
from urllib.parse import parse_qs, urlparse
import numpy as np
from PIL import Image

try:
    from pyzbar.pyzbar import decode as pyzbar_decode
except Exception:
    pyzbar_decode = None

try:
    import cv2
except Exception:
    cv2 = None

_ocr_engine = None


def _get_ocr():
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr_engine = RapidOCR()
    return _ocr_engine


def _parse_upi_payload(raw_data: str) -> dict:
    raw = (raw_data or "").strip()
    lower = raw.lower()
    is_upi = lower.startswith("upi://pay")

    if not is_upi:
        return {
            "found": True,
            "raw_data": raw,
            "is_upi_pay": False,
            "direction": "NON-UPI QR (Link or text payload)",
            "pa": "",
            "pn": "",
            "am": "",
            "tn": "",
            "mc": "",
        }

    parsed = urlparse(raw)
    params = parse_qs(parsed.query)
    get_val = lambda key: (params.get(key, [""])[0] or "").strip()

    return {
        "found": True,
        "raw_data": raw,
        "is_upi_pay": True,
        "direction": "DEBIT — Scanning this sends money OUT of your account",
        "pa": get_val("pa"),
        "pn": get_val("pn"),
        "am": get_val("am"),
        "tn": get_val("tn"),
        "mc": get_val("mc"),
    }


def decode_qr_bytes(image_bytes: bytes) -> dict:
    try:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception:
        return {"found": False, "error": "Could not open image file."}

    # 1. Try pyzbar if libzbar0 is available on the host
    if pyzbar_decode is not None:
        try:
            decoded = pyzbar_decode(pil_img)
            if decoded:
                raw_text = decoded[0].data.decode("utf-8", errors="ignore").strip()
                if raw_text:
                    return _parse_upi_payload(raw_text)
        except Exception:
            pass

    # 2. Fallback to OpenCV QRCodeDetector (works on Render without libzbar0)
    if cv2 is not None:
        try:
            img_arr = np.array(pil_img)
            bgr = cv2.cvtColor(img_arr, cv2.COLOR_RGB2BGR)
            detector = cv2.QRCodeDetector()
            raw_text, _, _ = detector.detectAndDecode(bgr)
            if raw_text and raw_text.strip():
                return _parse_upi_payload(raw_text)
        except Exception:
            pass

    return {"found": False, "error": "No readable QR code found in this image."}


def extract_text_from_screenshot(image_bytes: bytes) -> str:
    try:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img_arr = np.array(pil_img)
        ocr = _get_ocr()
        result, _ = ocr(img_arr)
        if not result:
            return ""
        lines = [item[1].strip() for item in result if len(item) >= 2 and item[1]]
        return " ".join(lines).strip()
    except Exception:
        return ""
