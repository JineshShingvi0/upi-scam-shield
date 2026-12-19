from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from app.core.auth import get_optional_user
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


def _enforce_rate_limit(request: Request, user: dict | None, bucket: str, limit: int):
    ident = f"{bucket}:{user['id'] if user else request.client.host}"
    if not check_rate_limit(ident, limit=limit, window_seconds=60):
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a minute and try again.")


@router.post("/text", response_model=ScanResponse)
def scan_text(
    payload: TextScanRequest,
    request: Request,
    user: dict | None = Depends(get_optional_user),
):
    _enforce_rate_limit(request, user, "scan", limit=60)
    orchestrator = request.app.state.orchestrator
    return orchestrator.run_fast_scan(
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
    orchestrator = request.app.state.orchestrator
    return orchestrator.run_fast_scan(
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
    context_text: str = Form(default=""),
    user: dict | None = Depends(get_optional_user),
):
    _enforce_rate_limit(request, user, "scan", limit=40)
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image uploaded.")

    qr_info = decode_qr_bytes(image_bytes)
    if not qr_info.get("found"):
        raise HTTPException(status_code=422, detail=qr_info.get("error", "No QR code found in image."))

    orchestrator = request.app.state.orchestrator
    return orchestrator.run_fast_scan(
        input_type="qr",
        text=context_text,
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
    context_text: str = Form(default=""),
    user: dict | None = Depends(get_optional_user),
):
    _enforce_rate_limit(request, user, "scan", limit=30)
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty screenshot uploaded.")

    # Check if screenshot also contains a QR code!
    qr_info = decode_qr_bytes(image_bytes)
    qr_payload = qr_info if qr_info.get("found") else None

    # Extract text via local RapidOCR
    ocr_text = extract_text_from_screenshot(image_bytes)
    combined_text = " ".join(filter(None, [context_text, ocr_text])).strip()

    if not combined_text and not qr_payload:
        raise HTTPException(
            status_code=422,
            detail="Could not read any text or QR code from this screenshot. Try a clearer image or use Deep AI Check.",
        )

    orchestrator = request.app.state.orchestrator
    return orchestrator.run_fast_scan(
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
    gemini = request.app.state.gemini
    return gemini.analyze(
        text=payload.text,
        upi_id=payload.upi_id,
        rule_score=payload.rule_score,
        ml_score=payload.ml_score,
    )


@router.post("/deep-ai/image", response_model=DeepAIResult)
async def deep_ai_image(
    request: Request,
    file: UploadFile = File(...),
    context_text: str = Form(default=""),
    rule_score: int = Form(default=0),
    ml_score: int = Form(default=0),
    user: dict | None = Depends(get_optional_user),
):
    _enforce_rate_limit(request, user, "gemini", limit=10)
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image uploaded.")

    mime_type = file.content_type or "image/jpeg"
    gemini = request.app.state.gemini
    return gemini.analyze(
        text=context_text,
        rule_score=rule_score,
        ml_score=ml_score,
        image_bytes=image_bytes,
        mime_type=mime_type,
    )
