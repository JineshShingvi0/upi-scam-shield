from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile
from app.core.auth import get_optional_user
from app.core.config import get_settings
from app.core.redis_client import check_rate_limit
from app.schemas.scan_schemas import (
    DeepAIResult,
    DeepAITextRequest,
    ScanResponse,
    TextScanRequest,
    UpiScanRequest,
)
from app.services.qr_decoder import decode_qr_bytes, extract_text_from_screenshot

router = APIRouter(prefix="/api/scan", tags=["Scanner"])

ALLOWED_IMAGE_MIME = {"image/png", "image/jpeg", "image/jpg", "image/webp"}


def _enforce_rate_limit(request: Request, user: dict | None, bucket: str, limit: int):
    client_ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (
        request.client.host if request.client else "unknown"
    )
    ident = f"{bucket}:{user['id'] if user else client_ip}"
    if not check_rate_limit(ident, limit=limit, window_seconds=60):
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a minute and try again.")


def _is_valid_image_magic(data: bytes) -> bool:
    return (
        data.startswith(b"\x89PNG\r\n\x1a\n")
        or data.startswith(b"\xff\xd8\xff")
        or (len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP")
    )


async def _read_validated_image(file: UploadFile) -> tuple[bytes, str]:
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED_IMAGE_MIME:
        raise HTTPException(status_code=415, detail="Only PNG, JPEG, and WebP images are allowed.")

    # Read 1 byte over limit to detect oversized files without exhausting RAM
    image_bytes = await file.read(max_bytes + 1)
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image uploaded.")
    if len(image_bytes) > max_bytes:
        raise HTTPException(status_code=413, detail=f"Image exceeds {settings.MAX_UPLOAD_MB} MB size limit.")
    if not _is_valid_image_magic(image_bytes):
        raise HTTPException(status_code=400, detail="File signature does not match a valid PNG, JPEG, or WebP image.")

    return image_bytes, ("image/jpeg" if mime == "image/jpg" else mime)


@router.post("/text", response_model=ScanResponse)
def scan_text(
    payload: TextScanRequest,
    request: Request,
    user: dict | None = Depends(get_optional_user),
):
    _enforce_rate_limit(request, user, "scan", limit=60)
    return request.app.state.orchestrator.run_fast_scan(
        input_type="text",
        text=payload.text,
        user_id=user["id"] if user else None,
    )


@router.post("/upi", response_model=ScanResponse)
def scan_upi(
    payload: UpiScanRequest,
    request: Request,
    user: dict | None = Depends(get_optional_user),
):
    _enforce_rate_limit(request, user, "scan", limit=60)
    return request.app.state.orchestrator.run_fast_scan(
        input_type="upi",
        upi_id=payload.upi_id,
        payee_name=payload.payee_name,
        amount=payload.amount,
        note=payload.note,
        user_id=user["id"] if user else None,
    )


@router.post("/qr", response_model=ScanResponse)
async def scan_qr(
    request: Request,
    file: UploadFile = File(...),
    context_text: str = Form(default="", max_length=1000),
    user: dict | None = Depends(get_optional_user),
):
    _enforce_rate_limit(request, user, "scan", limit=40)
    image_bytes, _ = await _read_validated_image(file)

    qr_info = decode_qr_bytes(image_bytes)
    if not qr_info.get("found"):
        raise HTTPException(status_code=422, detail=qr_info.get("error", "No QR code found in image."))

    return request.app.state.orchestrator.run_fast_scan(
        input_type="qr",
        text=context_text.strip(),
        upi_id=qr_info.get("pa", ""),
        payee_name=qr_info.get("pn", ""),
        note=qr_info.get("tn", ""),
        qr_payload=qr_info,
        user_id=user["id"] if user else None,
    )


@router.post("/screenshot", response_model=ScanResponse)
async def scan_screenshot(
    request: Request,
    file: UploadFile = File(...),
    context_text: str = Form(default="", max_length=1000),
    user: dict | None = Depends(get_optional_user),
):
    _enforce_rate_limit(request, user, "scan", limit=30)
    image_bytes, _ = await _read_validated_image(file)

    qr_info = decode_qr_bytes(image_bytes)
    qr_payload = qr_info if qr_info.get("found") else None

    ocr_text = extract_text_from_screenshot(image_bytes)
    combined_text = " ".join(filter(None, [context_text.strip(), ocr_text])).strip()

    if not combined_text and not qr_payload:
        raise HTTPException(
            status_code=422,
            detail="Could not read text or a QR code from this screenshot. Try a clearer image or Deep AI Check.",
        )

    return request.app.state.orchestrator.run_fast_scan(
        input_type="screenshot",
        text=combined_text,
        upi_id=qr_payload.get("pa", "") if qr_payload else "",
        payee_name=qr_payload.get("pn", "") if qr_payload else "",
        note=qr_payload.get("tn", "") if qr_payload else "",
        qr_payload=qr_payload,
        user_id=user["id"] if user else None,
    )


@router.post("/deep-ai/text", response_model=DeepAIResult)
def deep_ai_text(
    payload: DeepAITextRequest,
    request: Request,
    user: dict | None = Depends(get_optional_user),
):
    _enforce_rate_limit(request, user, "gemini", limit=15)
    return request.app.state.gemini.analyze(
        text=payload.text,
        upi_id=payload.upi_id,
        rule_score=payload.rule_score,
        ml_score=payload.ml_score,
    )


@router.post("/deep-ai/image", response_model=DeepAIResult)
async def deep_ai_image(
    request: Request,
    file: UploadFile = File(...),
    context_text: str = Form(default="", max_length=1000),
    rule_score: int = Form(default=0, ge=0, le=100),
    ml_score: int = Form(default=0, ge=0, le=100),
    user: dict | None = Depends(get_optional_user),
):
    _enforce_rate_limit(request, user, "gemini", limit=10)
    image_bytes, mime_type = await _read_validated_image(file)

    return request.app.state.gemini.analyze(
        text=context_text.strip(),
        rule_score=rule_score,
        ml_score=ml_score,
        image_bytes=image_bytes,
        mime_type=mime_type,
    )
