from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TextScanRequest(StrictRequestModel):
    text: str = Field(..., min_length=2, max_length=4000)


class UpiScanRequest(StrictRequestModel):
    upi_id: str = Field(..., min_length=3, max_length=120)
    payee_name: str = Field(default="", max_length=120)
    amount: float | None = Field(default=None, ge=0, le=10000000)
    note: str = Field(default="", max_length=500)


class RedFlagItem(BaseModel):
    code: str
    severity: Literal["high", "medium", "info"]
    points: int
    detail: str


class ScanResponse(BaseModel):
    scan_log_id: int | None = None
    input_type: Literal["text", "qr", "upi", "screenshot"]
    risk_score: int = Field(..., ge=0, le=100)
    risk_level: Literal["SAFE", "CAUTION", "HIGH_RISK"]
    rule_score: int
    ml_score: int
    community_boost: int = 0
    scam_type: str
    scam_label: str
    en_explanation: str
    hi_explanation: str
    en_action: str
    hi_action: str
    red_flags: list[RedFlagItem] = []
    ml_triggers: list[str] = []
    extracted_upi_ids: list[str] = []
    extracted_text: str = ""
    qr_details: dict | None = None
    cached: bool = False
    latency_ms: int


class DeepAIResult(BaseModel):
    ai_risk_assessment: Literal["SAFE", "CAUTION", "HIGH_RISK"]
    tactics_detected: list[str]
    en_simple_summary: str
    hi_simple_summary: str
    one_clear_action_en: str
    one_clear_action_hi: str
    confidence_note: str


class DeepAITextRequest(StrictRequestModel):
    text: str = Field(..., min_length=2, max_length=4000)
    upi_id: str = Field(default="", max_length=120)
    rule_score: int = Field(default=0, ge=0, le=100)
    ml_score: int = Field(default=0, ge=0, le=100)


class CommunityReportRequest(StrictRequestModel):
    entity_type: Literal["upi_id", "phone", "url"] = "upi_id"
    entity_value: str = Field(..., min_length=3, max_length=200)
    scam_type: Literal[
        "fake_kyc",
        "refund_qr_trap",
        "collect_request_fraud",
        "mistaken_transfer",
        "lottery_cashback",
        "generic_scam",
    ]
    sample_text: str = Field(default="", max_length=1500)
    amount: float | None = Field(default=None, ge=0, le=10000000)


class FalsePositiveRequest(StrictRequestModel):
    scan_log_id: int | None = Field(default=None, ge=1)
    user_note: str = Field(..., min_length=5, max_length=1000)
