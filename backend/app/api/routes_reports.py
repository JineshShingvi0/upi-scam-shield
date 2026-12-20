from fastapi import APIRouter, Depends, HTTPException, Request
from app.core.auth import get_current_user
from app.core.config import get_settings
from app.core.redis_client import (
    check_rate_limit,
    get_cached_dashboard_stats,
    record_community_report_in_redis,
    set_cached_dashboard_stats,
)
from app.repositories.scam_repo import (
    can_user_flag_scan,
    ensure_profile,
    get_dashboard_stats_from_db,
    insert_false_positive_review,
    upsert_community_report,
)
from app.schemas.scan_schemas import CommunityReportRequest, FalsePositiveRequest

router = APIRouter(prefix="/api", tags=["Community & Dashboard"])


@router.get("/config/public")
def public_frontend_config():
    """Exposes only public browser-safe auth identifiers."""
    settings = get_settings()
    return {
        "supabase_url": settings.SUPABASE_URL,
        "supabase_publishable_key": settings.SUPABASE_PUBLISHABLE_KEY,
        "google_client_id": settings.GOOGLE_CLIENT_ID,
    }


@router.post("/reports")
def submit_community_report(
    payload: CommunityReportRequest,
    request: Request,
    user: dict = Depends(get_current_user),
):
    if not check_rate_limit(f"report:{user['id']}", limit=15, window_seconds=60):
        raise HTTPException(status_code=429, detail="Too many reports submitted. Try again in a minute.")

    ensure_profile(user)
    saved = upsert_community_report(
        reporter_id=user["id"],
        entity_type=payload.entity_type,
        entity_value=payload.entity_value,
        scam_type=payload.scam_type,
        sample_text=payload.sample_text,
        amount=payload.amount,
    )

    record_community_report_in_redis(
        entity_value=payload.entity_value,
        entity_type=payload.entity_type,
        scam_type=payload.scam_type,
    )

    request.app.state.orchestrator.register_reported_handle(
        entity_value=saved["entity_value"],
        scam_type=saved["scam_type"],
        report_count=saved["report_count"],
    )

    return {"status": "reported", "data": saved}


@router.get("/dashboard/stats")
def live_dashboard_stats(request: Request):
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (
        request.client.host if request.client else "unknown"
    )
    if not check_rate_limit(f"dash:{ip}", limit=60, window_seconds=60):
        raise HTTPException(status_code=429, detail="Dashboard refresh rate exceeded.")

    cached = get_cached_dashboard_stats()
    if cached is not None:
        return cached

    stats = get_dashboard_stats_from_db()
    set_cached_dashboard_stats(stats, ttl_seconds=15)
    return stats


@router.post("/review/false-positive")
def submit_false_positive(
    payload: FalsePositiveRequest,
    user: dict = Depends(get_current_user),
):
    if not check_rate_limit(f"fp:{user['id']}", limit=10, window_seconds=60):
        raise HTTPException(status_code=429, detail="Too many review submissions. Try again later.")

    if payload.scan_log_id is not None and not can_user_flag_scan(payload.scan_log_id, user["id"]):
        raise HTTPException(status_code=403, detail="You can only flag your own scan records.")

    ensure_profile(user)
    review_id = insert_false_positive_review(
        scan_log_id=payload.scan_log_id,
        user_id=user["id"],
        user_note=payload.user_note,
    )
    return {"status": "queued_for_review", "review_id": review_id}
