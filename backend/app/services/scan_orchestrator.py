import time
from fastapi import BackgroundTasks
from app.core.redis_client import (
    get_cached_scan,
    get_handle_reputation,
    invalidate_dashboard_cache,
    make_input_hash,
    set_cached_scan,
)
from app.repositories.scam_repo import fetch_all_reported_entities, insert_scan_log
from app.services.ml_classifier import MLScamClassifier
from app.services.rule_engine import evaluate_rules
from app.services.verdict_formatter import format_verdict


def _persist_scan_async(
    user_id: str | None,
    input_type: str,
    input_hash: str,
    risk_score: int,
    rule_score: int,
    ml_score: int,
    scam_type: str,
    red_flags: list[dict],
    latency_ms: int,
) -> None:
    insert_scan_log(
        user_id=user_id,
        input_type=input_type,
        input_hash=input_hash,
        risk_score=risk_score,
        rule_score=rule_score,
        ml_score=ml_score,
        scam_type=scam_type,
        red_flags=red_flags,
        latency_ms=latency_ms,
        gemini_used=False,
    )
    invalidate_dashboard_cache()


class ScanOrchestrator:
    def __init__(self, ml_classifier: MLScamClassifier):
        self.ml = ml_classifier
        # In-memory hot map of community-reported scam handles (warmed at startup)
        self.known_handles: dict[str, dict] = fetch_all_reported_entities()

    def register_reported_handle(self, entity_value: str, scam_type: str, report_count: int) -> None:
        self.known_handles[entity_value.strip().lower()] = {
            "report_count": report_count,
            "scam_type": scam_type,
        }

    def run_fast_scan(
        self,
        input_type: str,
        text: str = "",
        upi_id: str = "",
        payee_name: str = "",
        amount: float | None = None,
        note: str = "",
        qr_payload: dict | None = None,
        user_id: str | None = None,
        use_cache: bool = True,
        background_tasks: BackgroundTasks | None = None,
    ) -> dict:
        t0 = time.perf_counter()

        cache_seed = f"{text}|{upi_id}|{payee_name}|{amount}|{note}|{qr_payload.get('raw_data', '') if qr_payload else ''}"
        input_hash = make_input_hash(input_type, cache_seed)

        # 1. Check Redis cache first
        if use_cache:
            cached = get_cached_scan(input_hash)
            if cached:
                cached["cached"] = True
                cached["latency_ms"] = max(1, int((time.perf_counter() - t0) * 1000))
                return cached

        # 2. Deterministic Rules + Local ML Classifier (~5-15ms)
        rule_res = evaluate_rules(
            text=text,
            upi_id=upi_id,
            payee_name=payee_name,
            amount=amount,
            note=note,
            qr_payload=qr_payload,
        )

        ml_text = " ".join(filter(None, [text, note, payee_name, upi_id])).strip()
        ml_res = self.ml.predict(ml_text)

        red_flags = list(rule_res["red_flags"])
        extracted_upis = list(rule_res["extracted_upi_ids"])

        # 3. Instant Community Reputation Check (in-memory RAM + Redis, zero Postgres wait)
        community_boost = 0
        community_scam_type = None
        candidates = list(dict.fromkeys([u for u in [upi_id.lower()] + extracted_upis if u]))

        for handle in candidates:
            rep = self.known_handles.get(handle) or get_handle_reputation(handle)
            if rep and rep["report_count"] > 0:
                count = rep["report_count"]
                boost = min(45, 25 + count * 5)
                community_boost = max(community_boost, boost)
                community_scam_type = rep["scam_type"]
                red_flags.insert(
                    0,
                    {
                        "code": "COMMUNITY_REPORTED_HANDLE",
                        "severity": "high",
                        "points": boost,
                        "detail": f"Community Alert: '{handle}' has already been reported {count} time(s) for '{rep['scam_type'].replace('_', ' ')}'.",
                    },
                )
                break

        # 4. Score Fusion
        rule_s = rule_res["rule_score"]
        ml_s = ml_res["ml_score"]

        if rule_s >= 65:
            base_score = max(rule_s, int(0.7 * rule_s + 0.3 * ml_s))
        else:
            base_score = int(round(0.6 * rule_s + 0.4 * ml_s))

        final_score = min(100, max(0, base_score + community_boost))
        scam_type = (
            rule_res["rule_scam_type"]
            or community_scam_type
            or ml_res["predicted_scam_type"]
            or "safe"
        )

        verdict = format_verdict(final_score, scam_type)
        latency_ms = max(1, int((time.perf_counter() - t0) * 1000))

        # 5. Persist scan audit log in background so HTTP response stays <100ms
        if background_tasks is not None:
            background_tasks.add_task(
                _persist_scan_async,
                user_id,
                input_type,
                input_hash,
                final_score,
                rule_s,
                ml_s,
                verdict["scam_type"],
                red_flags,
                latency_ms,
            )

        result = {
            "scan_log_id": None,
            "input_type": input_type,
            "risk_score": final_score,
            "risk_level": verdict["risk_level"],
            "rule_score": rule_s,
            "ml_score": ml_s,
            "community_boost": community_boost,
            "scam_type": verdict["scam_type"],
            "scam_label": verdict["scam_label"],
            "en_explanation": verdict["en_explanation"],
            "hi_explanation": verdict["hi_explanation"],
            "en_action": verdict["en_action"],
            "hi_action": verdict["hi_action"],
            "red_flags": red_flags,
            "ml_triggers": ml_res["top_triggers"],
            "extracted_upi_ids": extracted_upis,
            "extracted_text": text,
            "qr_details": qr_payload,
            "cached": False,
            "latency_ms": latency_ms,
        }

        if use_cache:
            set_cached_scan(input_hash, result, ttl_seconds=3600)

        return result
