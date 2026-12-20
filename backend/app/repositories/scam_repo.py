import json
from app.core.database import get_db_conn


def ensure_profile(user: dict) -> None:
    """Guarantees a profile row exists before linking a report or scan."""
    with get_db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.profiles (id, email, full_name, avatar_url)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING;
                """,
                (user["id"], user.get("email", ""), user.get("full_name", ""), user.get("avatar_url", "")),
            )
        conn.commit()


def insert_scan_log(
    user_id: str | None,
    input_type: str,
    input_hash: str,
    risk_score: int,
    rule_score: int,
    ml_score: int,
    scam_type: str,
    red_flags: list[dict],
    latency_ms: int,
    gemini_used: bool = False,
) -> int | None:
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.scan_logs
                      (user_id, input_type, input_hash, risk_score, rule_score, ml_score,
                       scam_type, red_flags, latency_ms, gemini_used)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                    RETURNING id;
                    """,
                    (
                        user_id,
                        input_type,
                        input_hash,
                        risk_score,
                        rule_score,
                        ml_score,
                        scam_type,
                        json.dumps(red_flags),
                        latency_ms,
                        gemini_used,
                    ),
                )
                row = cur.fetchone()
            conn.commit()
            return row["id"] if row else None
    except Exception:
        return None


def upsert_community_report(
    reporter_id: str,
    entity_type: str,
    entity_value: str,
    scam_type: str,
    sample_text: str,
    amount: float | None,
) -> dict:
    norm_val = entity_value.strip().lower()
    with get_db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.reported_entities (entity_type, entity_value, top_scam_type, report_count)
                VALUES (%s, %s, %s, 1)
                ON CONFLICT (entity_type, entity_value)
                DO UPDATE SET
                  report_count = public.reported_entities.report_count + 1,
                  top_scam_type = EXCLUDED.top_scam_type,
                  last_seen_at = now()
                RETURNING id, entity_type, entity_value, top_scam_type, report_count, status, last_seen_at;
                """,
                (entity_type, norm_val, scam_type),
            )
            entity = cur.fetchone()

            cur.execute(
                """
                INSERT INTO public.community_reports (reporter_id, entity_id, scam_type, sample_text, amount)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, created_at;
                """,
                (reporter_id, entity["id"], scam_type, sample_text, amount),
            )
            report_row = cur.fetchone()
        conn.commit()

    return {
        "report_id": report_row["id"],
        "entity_value": entity["entity_value"],
        "entity_type": entity["entity_type"],
        "report_count": entity["report_count"],
        "scam_type": scam_type,
        "created_at": report_row["created_at"].isoformat(),
    }


def lookup_entity_in_db(entity_value: str) -> dict | None:
    """Fallback lookup if Redis doesn't have the handle cached yet."""
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT report_count, top_scam_type, last_seen_at
                    FROM public.reported_entities
                    WHERE entity_value = %s AND status != 'false_positive'
                    LIMIT 1;
                    """,
                    (entity_value.strip().lower(),),
                )
                row = cur.fetchone()
                if not row:
                    return None
                return {
                    "report_count": row["report_count"],
                    "scam_type": row["top_scam_type"],
                    "last_seen": row["last_seen_at"].isoformat(),
                }
    except Exception:
        return None


def get_dashboard_stats_from_db() -> dict:
    with get_db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) AS total_scans FROM public.scan_logs;")
            total_scans = cur.fetchone()["total_scans"]

            cur.execute("SELECT count(*) AS high_risk_scans FROM public.scan_logs WHERE risk_score >= 70;")
            high_risk_scans = cur.fetchone()["high_risk_scans"]

            cur.execute("SELECT count(*) AS total_reports FROM public.community_reports;")
            total_reports = cur.fetchone()["total_reports"]

            cur.execute("SELECT count(*) AS unique_handles FROM public.reported_entities;")
            unique_handles = cur.fetchone()["unique_handles"]

            cur.execute(
                """
                SELECT scam_type, count(*) AS count
                FROM public.community_reports
                GROUP BY scam_type
                ORDER BY count DESC
                LIMIT 6;
                """
            )
            top_scam_types = cur.fetchall()

            cur.execute(
                """
                SELECT entity_value, entity_type, top_scam_type AS scam_type, report_count, last_seen_at
                FROM public.reported_entities
                WHERE status != 'false_positive'
                ORDER BY last_seen_at DESC
                LIMIT 15;
                """
            )
            recent_handles = [
                {
                    "entity_value": r["entity_value"],
                    "entity_type": r["entity_type"],
                    "scam_type": r["scam_type"],
                    "report_count": r["report_count"],
                    "last_seen": r["last_seen_at"].isoformat(),
                }
                for r in cur.fetchall()
            ]

    return {
        "total_scans": total_scans,
        "high_risk_scans": high_risk_scans,
        "total_reports": total_reports,
        "unique_handles": unique_handles,
        "top_scam_types": top_scam_types,
        "recent_handles": recent_handles,
    }


def insert_false_positive_review(scan_log_id: int | None, user_id: str | None, user_note: str) -> int:
    with get_db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.false_positive_reviews (scan_log_id, submitted_by, user_note)
                VALUES (%s, %s, %s)
                RETURNING id;
                """,
                (scan_log_id, user_id, user_note),
            )
            row = cur.fetchone()
        conn.commit()
        return row["id"]

def can_user_flag_scan(scan_log_id: int, user_id: str) -> bool:
    """Prevents IDOR / ID-swap: allows flagging only your own scans or anonymous scans."""
    with get_db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT user_id FROM public.scan_logs WHERE id = %s LIMIT 1;",
                (scan_log_id,),
            )
            row = cur.fetchone()
            if not row:
                return False
            owner = row["user_id"]
            return owner is None or str(owner) == str(user_id)

def fetch_all_reported_entities() -> dict[str, dict]:
    """Warm-loads known scam handles into memory once at server boot."""
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT entity_value, report_count, top_scam_type, last_seen_at
                    FROM public.reported_entities
                    WHERE status != 'false_positive';
                    """
                )
                return {
                    row["entity_value"].lower(): {
                        "report_count": row["report_count"],
                        "scam_type": row["top_scam_type"],
                        "last_seen": row["last_seen_at"].isoformat(),
                    }
                    for row in cur.fetchall()
                }
    except Exception:
        return {}


def get_dashboard_stats_from_db() -> dict:
    with get_db_conn() as conn:
        with conn.cursor() as cur:
            # Combined single query for all 4 KPI totals (saves 3 network round-trips)
            cur.execute(
                """
                SELECT
                  (SELECT count(*) FROM public.scan_logs) AS total_scans,
                  (SELECT count(*) FROM public.scan_logs WHERE risk_score >= 70) AS high_risk_scans,
                  (SELECT count(*) FROM public.community_reports) AS total_reports,
                  (SELECT count(*) FROM public.reported_entities) AS unique_handles;
                """
            )
            counts = cur.fetchone()

            cur.execute(
                """
                SELECT scam_type, count(*) AS count
                FROM public.community_reports
                GROUP BY scam_type
                ORDER BY count DESC
                LIMIT 6;
                """
            )
            top_scam_types = cur.fetchall()

            cur.execute(
                """
                SELECT entity_value, entity_type, top_scam_type AS scam_type, report_count, last_seen_at
                FROM public.reported_entities
                WHERE status != 'false_positive'
                ORDER BY last_seen_at DESC
                LIMIT 15;
                """
            )
            recent_handles = [
                {
                    "entity_value": r["entity_value"],
                    "entity_type": r["entity_type"],
                    "scam_type": r["scam_type"],
                    "report_count": r["report_count"],
                    "last_seen": r["last_seen_at"].isoformat(),
                }
                for r in cur.fetchall()
            ]

    return {
        "total_scans": counts["total_scans"],
        "high_risk_scans": counts["high_risk_scans"],
        "total_reports": counts["total_reports"],
        "unique_handles": counts["unique_handles"],
        "top_scam_types": top_scam_types,
        "recent_handles": recent_handles,
    }
