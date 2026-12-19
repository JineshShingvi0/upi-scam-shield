import re
from rapidfuzz import fuzz

UPI_ID_REGEX = re.compile(r"\b([a-zA-Z0-9.\-_]{2,256}@[a-zA-Z]{2,64})\b")
URL_REGEX = re.compile(r"(https?://\S+|bit\.ly/\S+|tinyurl\.com/\S+|\b\S+\.apk\b)", re.IGNORECASE)

# Brand / government names frequently spoofed in fake UPI handles or payee names
SPOOFED_BRANDS = [
    "sbi", "hdfc", "icici", "axis", "kotak", "pnb", "bob", "rbi", "npci",
    "paytm", "phonepe", "gpay", "googlepay", "amazon", "flipkart",
    "msedcl", "bescom", "electricity", "kyc", "refund", "cashback",
    "customercare", "helpdesk", "support", "verify", "reward", "lottery",
]

URGENCY_PATTERNS = [
    r"\btonight\b", r"\bimmediately\b", r"\burgent\b", r"\bwithin \d+ (min|mins|minutes|hour|hours|hr|hrs)\b",
    r"\blast warning\b", r"\bfinal warning\b", r"\bdisconnected\b", r"\bwill be cut\b",
    r"\baccount (will be )?blocked\b", r"\bsuspended\b", r"\bfrozen\b",
    r"\bturant\b", r"\babhi\b", r"\baaj raat\b", r"\bkaat diya\b", r"\bband ho\b",
]

RECEIVE_BY_SCAN_OR_PIN_PATTERNS = [
    r"(scan.{0,35}(qr|code).{0,45}(receive|credit|refund|cashback|get money|claim|paisa))",
    r"((receive|credit|refund|cashback|claim|paisa lene).{0,45}(scan|qr|upi pin|enter pin))",
    r"(enter.{0,20}(upi )?pin.{0,35}(receive|credit|refund|claim|cashback))",
    r"(qr.{0,25}scan.{0,25}(pin|credit|refund|aa jayega))",
]

COLLECT_REQUEST_PATTERNS = [
    r"collect request", r"payment request.{0,40}(refund|cashback|receive|claim|kyc)",
    r"(approve|accept|click pay|tap pay).{0,40}(receive|refund|cashback|credit|claim)",
    r"pay button.{0,25}(refund|credit|paisa)",
]

FAKE_KYC_PATTERNS = [
    r"(electricity|power|bijli|meter|gas).{0,35}(cut|disconnect|unpaid|kaat)",
    r"(kyc|pan|aadhaar|sim).{0,30}(expire|pending|block|suspend|update|verify|deactivat)",
    r"(anydesk|teamviewer|quicksupport|rustdesk)",
]

MISTAKEN_TRANSFER_PATTERNS = [
    r"(sent|transferred|paid).{0,30}(by mistake|mistakenly|accidentally|wrong number)",
    r"galti se.{0,35}(bhej|chala gaya|aa gaya|upi)",
    r"wrong number.{0,25}(paisa|money|return|wapas)",
    r"(please|kindly).{0,20}(return|send back|wapas bhej)",
]

LOTTERY_FEE_PATTERNS = [
    r"(won|winner|lucky draw|kbc|lottery|jeeta).{0,50}(rs|₹|lakh|crore|fee|charge|claim|prize)",
    r"(processing fee|registration deposit|clearance fee|delivery charge|tax fee).{0,30}(upi|pay|send|claim)",
    r"(like youtube|part[- ]?time job|telegram task).{0,40}(earn|deposit|invest)",
]

CREDIT_CLAIM_KEYWORDS = [
    "refund", "cashback", "receive", "credit", "prize", "lottery", "reward",
    "claim", "bonus", "subsidy", "wapas", "paisa lene", "aa jayega", "olx", "army",
]

SAFE_BANK_ALERT_PATTERNS = [
    r"upi ref no", r"available bal", r"do not share this otp", r"no action required",
    r"credited to your a/c", r"debited from a/c",
]


def extract_upi_ids(text: str) -> list[str]:
    if not text:
        return []
    return list(dict.fromkeys(m.lower() for m in UPI_ID_REGEX.findall(text)))


def _check_lookalike_handle(upi_id: str, payee_name: str = "") -> tuple[bool, str]:
    """Detect handles or merchant names pretending to be banks/official desks."""
    handle_prefix = upi_id.split("@")[0].lower() if "@" in upi_id else upi_id.lower()
    normalized_prefix = re.sub(r"[^a-z0-9]", "", handle_prefix)
    normalized_name = re.sub(r"[^a-z0-9]", "", (payee_name or "").lower())

    for brand in SPOOFED_BRANDS:
        # Direct substring match like 'sbikycupdate' or 'paytmrefund'
        if brand in normalized_prefix:
            # Avoid false positive if someone's normal handle simply uses @oksbi (we only check prefix)
            if any(k in normalized_prefix for k in ["kyc", "refund", "care", "help", "verify", "update", "reward", "bonus", "claim", "support", "cashback", "bill", "officer"]):
                return True, f"Look-alike official handle detected ('{upi_id}'). Real banks never use personal UPI handles for KYC or refunds."
            if fuzz.ratio(normalized_prefix, brand) >= 85:
                return True, f"Impersonation UPI handle detected ('{upi_id}') mimicking '{brand.upper()}'."

        # Check fuzzy spoofed spelling (e.g., 'sb1-kyc', 'hdfc-refnd')
        for token in re.split(r"[.\-_]+", handle_prefix):
            if len(token) >= 4 and fuzz.ratio(token, brand) >= 88 and token in {"refund", "cashback", "kyc", "helpdesk", "customercare", "verify"}:
                return True, f"Suspicious keyword '{token}' inside UPI ID ('{upi_id}')."

    # Mismatched merchant name check: Payee name claims bank/official refund while UPI handle is generic
    if normalized_name:
        if any(k in normalized_name for k in ["kyc", "refund", "customercare", "helpdesk", "sbi", "hdfc", "rbi", "npci", "cashback", "electricity"]):
            if not any(official in upi_id.lower() for official in ["@sbi", "@hdfcbank", "@icici"]) or any(
                susp in normalized_name for susp in ["kyc", "refund", "cashback", "prize", "helpdesk"]
            ):
                return True, f"Mismatched or spoofed merchant name ('{payee_name}') paired with UPI ID '{upi_id}'."

    return False, ""


def evaluate_rules(
    text: str = "",
    upi_id: str = "",
    payee_name: str = "",
    amount: float | None = None,
    note: str = "",
    qr_payload: dict | None = None,
) -> dict:
    """
    Runs fast deterministic fraud checks and returns:
      - rule_score (0-100)
      - scam_type (best rule-matched category or None)
      - red_flags (list of human-readable explanations)
      - extracted_upi_ids (list of UPI handles found)
    """
    combined = " ".join(filter(None, [text, note, payee_name, upi_id])).strip()
    lower_text = combined.lower()

    red_flags: list[dict] = []
    score = 0
    category_votes: dict[str, int] = {}

    def add_flag(code: str, severity: str, points: int, detail: str, category: str | None = None):
        nonlocal score
        score += points
        red_flags.append({
            "code": code,
            "severity": severity,
            "points": points,
            "detail": detail,
        })
        if category:
            category_votes[category] = category_votes.get(category, 0) + points

    # Collect all UPI IDs from input + QR
    found_upis = extract_upi_ids(combined)
    if qr_payload and qr_payload.get("pa"):
        qr_pa = qr_payload["pa"].lower()
        if qr_pa not in found_upis:
            found_upis.insert(0, qr_pa)
        if not upi_id:
            upi_id = qr_pa
        if not payee_name and qr_payload.get("pn"):
            payee_name = qr_payload["pn"]

    # 1. CRITICAL: QR Code Debit-vs-Credit Trap
    if qr_payload and qr_payload.get("is_upi_pay"):
        qr_context = " ".join(filter(None, [text, note, qr_payload.get("tn", ""), payee_name])).lower()
        claims_credit = any(kw in qr_context for kw in CREDIT_CLAIM_KEYWORDS)
        if claims_credit:
            add_flag(
                "DEBIT_QR_REFUND_TRAP",
                "high",
                70,
                "This QR code is a PAYMENT (debit) request that sends money OUT of your account, even though the message claims you will receive money or a refund.",
                "refund_qr_trap",
            )
        else:
            # Still inform clearly if QR has a pre-filled suspicious amount/note
            if qr_payload.get("am"):
                red_flags.append({
                    "code": "QR_DEBIT_INFO",
                    "severity": "info",
                    "points": 0,
                    "detail": f"Decoded UPI payment QR: sends Rs {qr_payload['am']} to '{qr_payload.get('pa', 'unknown')}'. Only proceed if you intend to PAY.",
                })

    # 2. Scan QR / Enter PIN to receive money
    if any(re.search(p, lower_text) for p in RECEIVE_BY_SCAN_OR_PIN_PATTERNS):
        add_flag(
            "RECEIVE_BY_SCAN_OR_PIN",
            "high",
            60,
            "Asks you to scan a QR code or enter your UPI PIN to receive money. You NEVER enter a PIN or scan a QR to receive funds.",
            "refund_qr_trap",
        )

    # 3. Collect Request Trap
    if any(re.search(p, lower_text) for p in COLLECT_REQUEST_PATTERNS):
        add_flag(
            "COLLECT_REQUEST_TRAP",
            "high",
            55,
            "Asks you to approve/pay a UPI collect request to receive money or a refund—approving it will deduct money from your bank.",
            "collect_request_fraud",
        )

    # 4. Fake KYC / Disconnection / Remote Access App
    if any(re.search(p, lower_text) for p in FAKE_KYC_PATTERNS):
        add_flag(
            "FAKE_KYC_OR_DISCONNECT",
            "high",
            50,
            "Uses fear of electricity disconnection, bank/KYC suspension, or remote-access apps (AnyDesk/TeamViewer) to rush you.",
            "fake_kyc",
        )

    # 5. Mistaken Transfer Scam
    if any(re.search(p, lower_text) for p in MISTAKEN_TRANSFER_PATTERNS):
        add_flag(
            "MISTAKEN_TRANSFER_TRAP",
            "high",
            48,
            "Claims money was sent to you by mistake and pressures an urgent refund—a classic fake-SMS transfer scam.",
            "mistaken_transfer",
        )

    # 6. Lottery / Cashback / Job Deposit Scam
    if any(re.search(p, lower_text) for p in LOTTERY_FEE_PATTERNS):
        add_flag(
            "LOTTERY_OR_FEE_TRAP",
            "high",
            50,
            "Promises a prize, cashback, or easy income while asking for an upfront fee or deposit via UPI.",
            "lottery_cashback",
        )

    # 7. Look-alike UPI Handle or Mismatched Merchant Name
    checked_handles = set()
    targets = found_upis if found_upis else ([upi_id] if upi_id else [])
    for handle in targets:
        if handle in checked_handles:
            continue
        checked_handles.add(handle)
        is_spoof, reason = _check_lookalike_handle(handle, payee_name)
        if is_spoof:
            add_flag("LOOKALIKE_HANDLE", "high", 45, reason, "collect_request_fraud")
            break
    else:
        # Also check payee_name alone (e.g., "SBI-KYC-Update" even without @handle)
        if payee_name or re.search(r"\b(sbi|hdfc|icici|paytm|phonepe|rbi|npci)[-_\s]*(kyc|refund|update|care|help)\b", lower_text):
            match = re.search(r"\b([a-z]+[-_\s]*(kyc|refund|update|cashback|care|help)[a-z\-_]*)\b", lower_text)
            if match:
                add_flag(
                    "SPOOFED_SENDER_NAME",
                    "high",
                    40,
                    f"Suspicious impersonation name detected ('{match.group(1)}'). Scammers mimic bank KYC/refund names.",
                    "fake_kyc",
                )

    # 8. Urgency Pressure
    urgency_hits = [p for p in URGENCY_PATTERNS if re.search(p, lower_text)]
    if urgency_hits:
        add_flag(
            "URGENCY_PRESSURE",
            "medium",
            22,
            "Uses high-pressure urgency language ('tonight', 'immediately', 'blocked', 'turant') to stop you from thinking.",
        )

    # 9. Suspicious Links or APK downloads
    url_match = URL_REGEX.search(combined)
    if url_match:
        url_str = url_match.group(0).lower()
        if any(bad in url_str for bad in ["bit.ly", "tinyurl", ".apk", "kyc", "refund", "reward", "claim"]):
            add_flag(
                "SUSPICIOUS_LINK",
                "high",
                35,
                f"Contains a shortened or suspicious link/APK ('{url_match.group(0)}'). Never install APKs or open bank links from SMS.",
                "fake_kyc",
            )

    # 10. Reduce false positives on standard informational bank SMS if zero high-severity triggers fired
    has_high_flag = any(f["severity"] == "high" for f in red_flags)
    if not has_high_flag and any(re.search(p, lower_text) for p in SAFE_BANK_ALERT_PATTERNS):
        score = max(0, score - 20)

    rule_score = min(100, max(0, score))
    top_category = max(category_votes, key=category_votes.get) if category_votes else None

    return {
        "rule_score": rule_score,
        "rule_scam_type": top_category,
        "red_flags": red_flags,
        "extracted_upi_ids": found_upis,
    }
