import json
from google import genai
from google.genai import types
from app.core.config import get_settings
from app.schemas.scan_schemas import DeepAIResult

SYSTEM_INSTRUCTION = """You are UPI Scam Shield AI, a cybersecurity assistant protecting everyday Indian smartphone users from UPI fraud.
Analyze the user's message, payment details, or payment screenshot carefully.
Rules:
1. Remember: in India's UPI system, scanning a QR code, approving a collect request, or entering a UPI PIN ALWAYS debits (sends) money—never credits it.
2. Flag fake bank logos, look-alike handles (e.g. SBI-KYC-Update), urgency threats (electricity cut tonight, KYC blocked), and fake refund traps.
3. Explain in warm, ultra-simple English and simple everyday Hindi that a first-time smartphone user can understand in 5 seconds.
4. If the input is ambiguous or unclear, say so honestly in confidence_note instead of guessing.
"""


class GeminiDeepAnalyzer:
    def __init__(self):
        settings = get_settings()
        self.model = settings.GEMINI_MODEL
        self.client = genai.Client(api_key=settings.GEMINI_API_KEY) if settings.GEMINI_API_KEY else None

    def analyze(
        self,
        text: str = "",
        upi_id: str = "",
        rule_score: int = 0,
        ml_score: int = 0,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
    ) -> DeepAIResult:
        if not self.client:
            return DeepAIResult(
                ai_risk_assessment="CAUTION",
                tactics_detected=["Gemini API key not configured"],
                en_simple_summary="Fast local scan is active, but Gemini deep analysis is disabled.",
                hi_simple_summary="लोकल स्कैन चालू है, लेकिन Gemini डीप एनालिसिस अभी बंद है।",
                one_clear_action_en="Rely on the fast risk score above and never share your UPI PIN.",
                one_clear_action_hi="ऊपर दिए रिस्क स्कोर को देखें और कभी अपना UPI PIN न डालें।",
                confidence_note="Gemini client unavailable.",
            )

        prompt = (
            f"Analyze this UPI/SMS input for fraud.\n"
            f"Text/OCR extracted: {text or '(none)'}\n"
            f"UPI ID if present: {upi_id or '(none)'}\n"
            f"Fast Engine Scores -> Rule Score: {rule_score}/100, ML Score: {ml_score}/100.\n"
            f"Return structured JSON with clear Hindi and English explanations and one unmistakable action."
        )

        contents = [prompt]
        if image_bytes:
            contents.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type))

        response = self.client.models.generate_content(
            model=self.model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                response_schema=DeepAIResult,
            ),
        )

        if getattr(response, "parsed", None):
            return response.parsed

        return DeepAIResult.model_validate(json.loads(response.text))
