SCAM_TEMPLATES = {
    "refund_qr_trap": {
        "label": "Refund / Cashback QR Scam",
        "en_explanation": "This looks like a fake refund trap. Scanning a UPI QR code or entering your UPI PIN ALWAYS sends money OUT of your bank—it can never put money into your account.",
        "hi_explanation": "यह नकली रिफंड का जाल लगता है। UPI QR कोड स्कैन करने या PIN डालने से पैसा हमेशा आपके खाते से कटता है, कभी खाते में आता नहीं है।",
        "en_action": "Do not scan this QR code or enter your UPI PIN. Block the sender immediately.",
        "hi_action": "यह QR कोड स्कैन न करें और UPI PIN न डालें। भेजने वाले को तुरंत ब्लॉक करें।",
    },
    "fake_kyc": {
        "label": "Fake KYC / Disconnection Scam",
        "en_explanation": "Scammers send scary messages about electricity disconnection or bank KYC blocking to make you panic and click fake links or pay money.",
        "hi_explanation": "ठग बिजली कटने या बैंक KYC बंद होने का डर दिखाकर आपको घबराते हैं ताकि आप नकली लिंक खोलें या पैसे भेज दें।",
        "en_action": "Do not click any link or call the number in this message. Check only your official bank or electricity app.",
        "hi_action": "इस मैसेज के किसी लिंक पर क्लिक न करें और दिए नंबर पर कॉल न करें। केवल अपने असली बैंक या बिजली ऐप में जांचें।",
    },
    "collect_request_fraud": {
        "label": "Fake Collect Request Scam",
        "en_explanation": "This is a payment request disguised as a refund or KYC check. If you tap Pay and enter your PIN, money will be deducted from your account.",
        "hi_explanation": "यह रिफंड या KYC के नाम पर पैसे मांगने की नकली रिक्वेस्ट है। Pay दबाकर PIN डालते ही आपके खाते से पैसे कट जाएंगे।",
        "en_action": "Decline the payment request immediately. Never enter your UPI PIN to receive money.",
        "hi_action": "इस पेमेंट रिक्वेस्ट को तुरंत Decline (रद्द) करें। पैसे लेने के लिए कभी UPI PIN न डालें।",
    },
    "mistaken_transfer": {
        "label": "Mistaken Transfer Scam",
        "en_explanation": "Scammers send a fake SMS pretending they transferred money to you by mistake and beg you to return it urgently.",
        "hi_explanation": "ठग नकली SMS भेजकर कहते हैं कि गलती से आपके खाते में पैसे आ गए हैं और तुरंत वापस भेजने का दबाव डालते हैं।",
        "en_action": "Do not send any money back. First open your official bank app directly to verify if any real balance increased.",
        "hi_action": "कोई पैसा वापस न भेजें। पहले खुद अपना असली बैंक ऐप खोलकर बैलेंस चेक करें कि सच में पैसे आए हैं या नहीं।",
    },
    "lottery_cashback": {
        "label": "Fake Lottery / Cashback / Job Scam",
        "en_explanation": "Real prizes, refunds, and genuine jobs never ask you to pay a processing fee, tax, or deposit via UPI first.",
        "hi_explanation": "असली इनाम, कैशबैक या नौकरी के लिए कभी पहले UPI से फीस, टैक्स या डिपॉजिट नहीं मांगा जाता।",
        "en_action": "Do not pay any fee or share personal details. Ignore and delete this message.",
        "hi_action": "कोई भी फीस या पैसा न भेजें। इस मैसेज को अनदेखा करें और डिलीट कर दें।",
    },
    "generic_scam": {
        "label": "Suspicious UPI / Social Engineering Scam",
        "en_explanation": "Multiple warning signs of UPI fraud were detected in this message or payment request.",
        "hi_explanation": "इस मैसेज या पेमेंट रिक्वेस्ट में UPI धोखाधड़ी के कई खतरे के संकेत मिले हैं।",
        "en_action": "Stop and do not pay, scan, or share your UPI PIN or OTP. Verify through an official helpline.",
        "hi_action": "रुकें! कोई पैसा न भेजें, QR स्कैन न करें और PIN/OTP किसी को न बताएं।",
    },
    "caution": {
        "label": "Needs Caution (Unverified)",
        "en_explanation": "Some suspicious words or patterns were found, though it is not confirmed fraud. Double-check the sender before paying.",
        "hi_explanation": "इसमें कुछ संदिग्ध संकेत मिले हैं। पैसे भेजने से पहले भेजने वाले की पहचान पक्की कर लें।",
        "en_action": "Pause and verify the receiver's name on a separate phone call before approving any UPI payment.",
        "hi_action": "थोड़ा रुकें और किसी भी UPI पेमेंट से पहले सामने वाले को अलग से फोन करके नाम और नंबर पक्का कर लें।",
    },
    "safe": {
        "label": "Looks Safe",
        "en_explanation": "No known UPI scam patterns, fake handles, or refund-QR traps were found in this input.",
        "hi_explanation": "इसमें किसी जाने-पहचाने UPI स्कैम, नकली हैंडल या रिफंड-QR जाल का कोई संकेत नहीं मिला।",
        "en_action": "Looks normal—just remember to never share your OTP or enter your UPI PIN unless you are sending money.",
        "hi_action": "यह सामान्य लगता है—बस याद रखें कि OTP कभी किसी को न बताएं और UPI PIN केवल पैसे भेजते समय ही डालें।",
    },
}


def format_verdict(risk_score: int, scam_type: str) -> dict:
    if risk_score >= 70:
        risk_level = "HIGH_RISK"
        key = scam_type if scam_type in SCAM_TEMPLATES and scam_type != "safe" else "generic_scam"
    elif risk_score >= 35:
        risk_level = "CAUTION"
        key = scam_type if scam_type in SCAM_TEMPLATES and scam_type != "safe" else "caution"
    else:
        risk_level = "SAFE"
        key = "safe"

    tpl = SCAM_TEMPLATES[key]
    return {
        "risk_level": risk_level,
        "scam_type": key,
        "scam_label": tpl["label"],
        "en_explanation": tpl["en_explanation"],
        "hi_explanation": tpl["hi_explanation"],
        "en_action": tpl["en_action"],
        "hi_action": tpl["hi_action"],
    }
