from urllib.parse import parse_qs, urlparse
import cv2
import numpy as np
from pyzbar.pyzbar import decode as pyzbar_decode

_ocr_engine = None


def _get_ocr():
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr_engine = RapidOCR()
    return _ocr_engine


def parse_upi_uri(raw_data: str) -> dict:
    """Parse a raw QR payload string and detect whether it is a UPI debit URI."""
    raw = (raw_data or "").strip()
    parsed = urlparse(raw)
    is_upi_pay = parsed.scheme.lower() == "upi" and parsed.netloc.lower() == "pay"
    params = parse_qs(parsed.query)

    def first(key: str) -> str:
        vals = params.get(key)
        return vals[0].strip() if vals else ""

    return {
        "raw_data": raw,
        "is_upi_pay": is_upi_pay,
        "direction": "DEBIT (Sends money OUT of your account)" if is_upi_pay else "NON_UPI_QR",
        "pa": first("pa"),      # Payee UPI ID
        "pn": first("pn"),      # Payee Name
        "am": first("am"),      # Pre-filled Amount
        "tn": first("tn"),      # Transaction Note
        "mc": first("mc"),      # Merchant Code
    }


def decode_qr_bytes(image_bytes: bytes) -> dict:
    """Decode a QR code from raw image bytes using pyzbar + OpenCV fallback."""
    arr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return {"found": False, "error": "Could not read image file."}

    # 1. Primary decoder: pyzbar
    decoded = pyzbar_decode(img)
    if decoded:
        raw_text = decoded[0].data.decode("utf-8", errors="ignore")
        info = parse_upi_uri(raw_text)
        info["found"] = True
        return info

    # 2. Fallback decoder: OpenCV QRCodeDetector (helps on slightly rotated/low-contrast QRs)
    detector = cv2.QRCodeDetector()
    data, _, _ = detector.detectAndDecode(img)
    if data:
        info = parse_upi_uri(data)
        info["found"] = True
        return info

    return {"found": False, "error": "No readable QR code found in this image."}


def extract_text_from_screenshot(image_bytes: bytes) -> str:
    """Fast local OCR on payment/SMS screenshots via RapidOCR."""
    arr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return ""

    ocr = _get_ocr()
    result, _ = ocr(img)
    if not result:
        return ""

    lines = [item[1].strip() for item in result if len(item) >= 2 and item[1].strip()]
    return " ".join(lines)
