from fastapi import APIRouter, Depends, HTTPException, Request
from app.core.auth import get_current_user, get_optional_user
from app.core.config import get_settings
from app.core.redis_client import check_rate_limit, record_community_report_in_redis
from app.repositories.scam_repo import (
    ensure_profile,
    get_dashboard_stats_from_db,
    insert_false_positive_review,
    upsert_community_report,
)
from app.schemas.scan_schemas import CommunityReportRequest, FalsePositiveRequest

router = APIRouter(prefix="/api", tags=["Community & Dashboard"])


@router.get("/config/public")
def public_frontend_config():
    """Safely exposes public Supabase & Google Sign-In settings for the browser client."""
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

    # Immediately reflect in Redis hot cache & live dashboard ticker
    record_community_report_in_redis(
        entity_value=payload.entity_value,
        entity_type=payload.entity_type,
        scam_type=payload.scam_type,
    )

    return {"status": "reported", "data": saved}


@router.get("/dashboard/stats")
def live_dashboard_stats():
    return get_dashboard_stats_from_db()


@router.post("/review/false-positive")
def submit_false_positive(
    payload: FalsePositiveRequest,
    user: dict | None = Depends(get_optional_user),
):
    if user:
        ensure_profile(user)
    review_id = insert_false_positive_review(
        scan_log_id=payload.scan_log_id,
        user_id=user["id"] if user else None,
        user_note=payload.user_note,
    )
    return {"status": "queued_for_review", "review_id": review_id}
