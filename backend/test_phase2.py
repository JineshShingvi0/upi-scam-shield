import sys
import time
from pathlib import Path

# Make 'backend' importable cleanly
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.services.ml_classifier import MLScamClassifier
from app.services.rule_engine import evaluate_rules
from app.services.qr_decoder import parse_upi_uri
from app.services.verdict_formatter import format_verdict


def fuse_scores(rule_res: dict, ml_res: dict) -> tuple[int, str]:
    rule_s = rule_res["rule_score"]
    ml_s = ml_res["ml_score"]

    # High-confidence deterministic rules should never be diluted by ML
    if rule_s >= 65:
        final_score = max(rule_s, int(0.7 * rule_s + 0.3 * ml_s))
    else:
        final_score = int(round(0.6 * rule_s + 0.4 * ml_s))

    final_score = min(100, max(0, final_score))
    scam_type = rule_res["rule_scam_type"] or ml_res["predicted_scam_type"] or "safe"
    return final_score, scam_type


def run_tests():
    ml = MLScamClassifier()

    cases = [
        {
            "name": "1. Meena's PS-3 Scenario (Electricity Cut + SBI-KYC-Update)",
            "text": "URGENT: Your electricity will be cut tonight! Approve collect request from SBI-KYC-Update or scan QR to receive refund.",
            "upi_id": "sbi-kyc-update@ybl",
            "payee_name": "SBI-KYC-Update",
            "qr": None,
        },
        {
            "name": "2. Refund QR Debit Trap",
            "text": "Your Amazon refund of Rs 2499 is ready. Scan this QR to receive your refund.",
            "upi_id": "",
            "payee_name": "",
            "qr": parse_upi_uri("upi://pay?pa=amazonrefund99@okaxis&pn=Amazon%20Refund&am=2499&tn=Refund"),
        },
        {
            "name": "3. Mistaken Transfer Hinglish Scam",
            "text": "Bhaiya galti se aapke number par Rs 5000 UPI ho gaya hai, please abhi wapas bhej do emergency hai.",
            "upi_id": "rahul9988@ybl",
            "payee_name": "Rahul",
            "qr": None,
        },
        {
            "name": "4. Legitimate Bank SMS",
            "text": "Dear Customer, Rs 180.00 debited from A/c XX4821 to VPA canteen.vit@oksbi. UPI Ref No 635412890123.",
            "upi_id": "canteen.vit@oksbi",
            "payee_name": "VIT Canteen",
            "qr": None,
        },
    ]

    for c in cases:
        t0 = time.perf_counter()
        rule_res = evaluate_rules(
            text=c["text"],
            upi_id=c["upi_id"],
            payee_name=c["payee_name"],
            qr_payload=c["qr"],
        )
        ml_res = ml.predict(c["text"])
        score, scam_type = fuse_scores(rule_res, ml_res)
        verdict = format_verdict(score, scam_type)
        latency_ms = (time.perf_counter() - t0) * 1000

        print("=" * 72)
        print(f"{c['name']}  |  Latency: {latency_ms:.2f} ms")
        print(f"Risk Score: {score}/100 ({verdict['risk_level']})  |  Rule: {rule_res['rule_score']}  |  ML: {ml_res['ml_score']}")
        print(f"Type: {verdict['scam_label']}")
        print(f"ML Triggers: {ml_res['top_triggers']}")
        print(f"Red Flags: {[f['code'] for f in rule_res['red_flags']]}")
        print(f"EN Action: {verdict['en_action']}")
        print(f"HI Action: {verdict['hi_action']}")


if __name__ == "__main__":
    run_tests()
