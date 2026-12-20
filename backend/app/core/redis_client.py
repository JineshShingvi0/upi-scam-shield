import hashlib
import json
from datetime import datetime, timezone
import redis
from app.core.config import get_settings

_redis_client: redis.Redis | None = None


def init_redis() -> None:
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=1.0,
            socket_timeout=1.0,
        )


def get_redis() -> redis.Redis | None:
    if _redis_client is None:
        init_redis()
    return _redis_client


def close_redis() -> None:
    global _redis_client
    if _redis_client is not None:
        _redis_client.close()
        _redis_client = None


def make_input_hash(input_type: str, raw_key: str) -> str:
    payload = f"{input_type}:{raw_key.strip().lower()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def get_cached_scan(input_hash: str) -> dict | None:
    try:
        r = get_redis()
        cached = r.get(f"scan:cache:{input_hash}")
        return json.loads(cached) if cached else None
    except Exception:
        return None


def set_cached_scan(input_hash: str, data: dict, ttl_seconds: int = 3600) -> None:
    try:
        r = get_redis()
        r.set(f"scan:cache:{input_hash}", json.dumps(data), ex=ttl_seconds)
    except Exception:
        pass


def get_cached_dashboard_stats() -> dict | None:
    try:
        r = get_redis()
        cached = r.get("dashboard:stats:v1")
        return json.loads(cached) if cached else None
    except Exception:
        return None


def set_cached_dashboard_stats(data: dict, ttl_seconds: int = 15) -> None:
    try:
        r = get_redis()
        r.set("dashboard:stats:v1", json.dumps(data), ex=ttl_seconds)
    except Exception:
        pass


def invalidate_dashboard_cache() -> None:
    try:
        r = get_redis()
        r.delete("dashboard:stats:v1")
    except Exception:
        pass


def get_handle_reputation(entity_value: str) -> dict | None:
    try:
        r = get_redis()
        data = r.hgetall(f"scam:handle:{entity_value.strip().lower()}")
        if not data:
            return None
        return {
            "report_count": int(data.get("report_count", 0)),
            "scam_type": data.get("scam_type", "generic_scam"),
            "last_seen": data.get("last_seen", ""),
        }
    except Exception:
        return None


def record_community_report_in_redis(entity_value: str, entity_type: str, scam_type: str) -> None:
    try:
        r = get_redis()
        now_iso = datetime.now(timezone.utc).isoformat()
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        norm_val = entity_value.strip().lower()

        pipe = r.pipeline()
        key = f"scam:handle:{norm_val}"
        pipe.hincrby(key, "report_count", 1)
        pipe.hset(key, mapping={"scam_type": scam_type, "entity_type": entity_type, "last_seen": now_iso})

        stats_key = f"stats:scam_types:{today}"
        pipe.zincrby(stats_key, 1, scam_type)
        pipe.expire(stats_key, 86400 * 7)

        recent_item = json.dumps({
            "entity_value": norm_val,
            "entity_type": entity_type,
            "scam_type": scam_type,
            "reported_at": now_iso,
        })
        pipe.lpush("stats:recent_handles", recent_item)
        pipe.ltrim("stats:recent_handles", 0, 24)
        pipe.delete("dashboard:stats:v1")
        pipe.execute()
    except Exception:
        pass


def check_rate_limit(identifier: str, limit: int = 30, window_seconds: int = 60) -> bool:
    try:
        r = get_redis()
        key = f"ratelimit:{identifier}"
        current = r.incr(key)
        if current == 1:
            r.expire(key, window_seconds)
        return current <= limit
    except Exception:
        return True
