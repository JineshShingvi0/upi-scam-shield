import csv
import time
from pathlib import Path
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "indian_upi_scams.csv"
ARTIFACT_PATH = BASE_DIR / "artifacts" / "scam_model.joblib"

# Seed examples covering real Indian UPI/SMS fraud patterns + everyday safe messages
RAW_SAMPLES = [
    # --- FAKE KYC / UTILITY DISCONNECT ---
    ("Dear customer your electricity power will be disconnected tonight at 9:30 PM because your previous month bill was not updated. Immediately call 9876543210.", 1, "fake_kyc"),
    ("URGENT: Your MSEDCL electricity connection will be cut tonight. Pay Rs 10 verification charge via UPI to avoid disconnection.", 1, "fake_kyc"),
    ("Dear SBI user your YONO account has been suspended due to incomplete PAN KYC. Click bit.ly/sbi-kyc-now to update immediately.", 1, "fake_kyc"),
    ("Your HDFC bank account will be blocked in 2 hours. Complete Aadhaar KYC verification immediately using link or pay Rs 1.", 1, "fake_kyc"),
    ("Aapka bijli connection aaj raat 10 baje kaat diya jayega. Turant 8877665544 par call karke bill update karein.", 1, "fake_kyc"),
    ("Alert: Your SIM card will be deactivated within 24 hours. Update KYC urgently by downloading AnyDesk or TeamViewer.", 1, "fake_kyc"),
    ("ICICI Bank Alert: Your debit card is temporarily blocked. Verify KYC at icici-kyc-update@ybl to reactivate now.", 1, "fake_kyc"),
    ("Dear Paytm user your KYC has expired. Your wallet will be frozen today. Call customer care 9123456780 immediately.", 1, "fake_kyc"),
    ("Notice: Your gas pipeline connection will be disconnected tonight. Verify last payment via UPI link immediately.", 1, "fake_kyc"),
    ("Aapka bank khata band hone wala hai. PAN card KYC turant update karein warna paisa atak jayega.", 1, "fake_kyc"),
    ("RBI KYC Notice: Update your UPI account before 6 PM today to avoid permanent freeze. Send Rs 5 to rbi-verify@okaxis.", 1, "fake_kyc"),
    ("BESCOM Alert: Power supply will be cut at 8 PM today due to unpaid bill. Contact electricity officer immediately.", 1, "fake_kyc"),
    ("PhonePe KYC pending! Complete verification in 10 minutes or your UPI ID will be permanently blocked.", 1, "fake_kyc"),
    ("Axis Bank: Your netbanking password expired. Complete urgent KYC check via sbi-kyc-help@okicici.", 1, "fake_kyc"),
    ("Final warning: Your FASTag wallet is blacklisted. Update KYC immediately using this quick link.", 1, "fake_kyc"),
    ("Aapka Aadhaar PAN link fail ho gaya hai, turant KYC update karein nahi toh account block hoga.", 1, "fake_kyc"),
    ("Dear customer your electricity meter will be disconnected tonight. Pay Rs 12 confirmation fee to officer UPI.", 1, "fake_kyc"),
    ("Urgent: Your bank account is on hold due to pending e-KYC. Click link and enter UPI PIN to verify.", 1, "fake_kyc"),

    # --- REFUND QR TRAP ---
    ("Your Amazon order refund of Rs 2499 is ready. Scan this QR code and enter your UPI PIN to receive money in your account.", 1, "refund_qr_trap"),
    ("Sir I am buying your sofa from OLX. I am an Army officer, scanning this QR code will credit Rs 15000 directly to your bank.", 1, "refund_qr_trap"),
    ("Flipkart cashback of Rs 1999 approved! Scan the attached QR code to claim your instant refund.", 1, "refund_qr_trap"),
    ("Madam aapka refund ready hai, ye QR code scan karke apna UPI PIN daal dijiye paisa account mein aa jayega.", 1, "refund_qr_trap"),
    ("Zomato failed order refund Rs 450. Please scan QR from PhonePe to receive refund immediately.", 1, "refund_qr_trap"),
    ("Your electricity excess bill refund of Rs 3200 is approved. Scan QR code now to receive credit.", 1, "refund_qr_trap"),
    ("Hi I want to buy your bike on OLX. First scan this Rs 2 QR code to verify, then Rs 40000 will be credited to you.", 1, "refund_qr_trap"),
    ("Paytm merchant cashback Rs 999 unlocked! Scan QR and tap Pay to receive the reward in your bank.", 1, "refund_qr_trap"),
    ("IRCTC ticket cancellation refund pending. Scan this refund QR code to credit Rs 1280 instantly.", 1, "refund_qr_trap"),
    ("Paisa lene ke liye ye QR code scan karo aur PIN enter karo, turant 5000 rupaye credit ho jayenge.", 1, "refund_qr_trap"),
    ("Your insurance policy bonus Rs 12000 is ready. Scan QR code to receive amount directly via UPI.", 1, "refund_qr_trap"),
    ("Swiggy refund processed: scan this QR code on GPay and enter PIN so money reaches your bank.", 1, "refund_qr_trap"),
    ("Customer care refund team: scan QR to receive your Rs 850 double-deducted amount back.", 1, "refund_qr_trap"),
    ("Scan this QR code to claim your Rs 5000 government subsidy credit into your savings account.", 1, "refund_qr_trap"),
    ("Hello sir I am sending advance rent via QR. Just scan the QR and type PIN to receive Rs 10000.", 1, "refund_qr_trap"),
    ("Refund QR attached: please scan and approve within 5 minutes to receive Rs 3500 cashback.", 1, "refund_qr_trap"),

    # --- COLLECT REQUEST FRAUD ---
    ("You have received a payment request of Rs 4999 from SBI-KYC-Update. Tap Pay and enter UPI PIN to receive your refund.", 1, "collect_request_fraud"),
    ("Approve this collect request from paytm-cashback-official@ybl to claim Rs 2500 reward in your account.", 1, "collect_request_fraud"),
    ("Collect request from amazon-refund-desk@okaxis for Rs 1899. Click Pay to get instant refund.", 1, "collect_request_fraud"),
    ("Accept the UPI request from npci-helpdesk@oksbi and enter PIN to verify your bank refund.", 1, "collect_request_fraud"),
    ("GPay reward alert: Approve Rs 1499 collect request from googlepay-reward@okhdfcbank to receive cashback.", 1, "collect_request_fraud"),
    ("Maine aapko PhonePe par request bheji hai, Pay dabake PIN daal do aapke account mein paisa aa jayega.", 1, "collect_request_fraud"),
    ("Collect request received from electricity-bill-refund@ybl. Approve now to get Rs 2100 back.", 1, "collect_request_fraud"),
    ("Tap Accept on the Rs 9999 UPI collect notification to receive your OLX payment from buyer.", 1, "collect_request_fraud"),
    ("HDFC cashback collect request Rs 3000 from hdfc-bonus-care@okicici. Enter UPI PIN to claim.", 1, "collect_request_fraud"),
    ("Approve payment request from phonepe-refund-team@ibl to receive your failed transaction money.", 1, "collect_request_fraud"),
    ("Customer support sent a collect link of Rs 1500. Click Pay and enter PIN to reverse the wrong charge.", 1, "collect_request_fraud"),
    ("Accept UPI collect request from rbi-claim-center@ybl to unlock Rs 7500 cashback reward.", 1, "collect_request_fraud"),
    ("Sir notification aaya hoga Pay button par click karke PIN daalo tabhi refund credit hoga.", 1, "collect_request_fraud"),
    ("Approve collect request from flipkart-return@okaxis for Rs 2999 to receive order refund.", 1, "collect_request_fraud"),

    # --- MISTAKEN TRANSFER SCAM ---
    ("Bhaiya galti se aapke number par Rs 5000 UPI ho gaya hai. Mera beta hospital mein hai, please turant 9988776655@ybl par wapas bhej do.", 1, "mistaken_transfer"),
    ("Sorry I sent Rs 2000 to your UPI ID by mistake! You must have received SMS. Please return it urgently to this number.", 1, "mistaken_transfer"),
    ("Sir wrong number pe Rs 10000 chala gaya hai, please abhi wapas transfer kar dijiye bahut emergency hai.", 1, "mistaken_transfer"),
    ("Hello I accidentally transferred Rs 3500 to your Google Pay instead of my father. Please send back immediately.", 1, "mistaken_transfer"),
    ("Rs 8000 credited to your A/c from 9822110099. Sir I sent this by mistake, please refund Rs 8000 to rahul.help@ybl right now.", 1, "mistaken_transfer"),
    ("Madam galti se aapke khate mein 4000 bhej diya hai, screenshot bhej raha hun kripya wapas bhej dein.", 1, "mistaken_transfer"),
    ("I sent money by mistake to your PhonePe number. Please return Rs 1500 immediately to my other UPI ID.", 1, "mistaken_transfer"),
    ("Urgent help! Accidentally sent Rs 6000 to your account. Please send it back to 9012345678@paytm fast.", 1, "mistaken_transfer"),
    ("Aapke account mein galti se 2500 rupaye aa gaye hain, kripya is number par turant return kar dein.", 1, "mistaken_transfer"),
    ("My friend mistakenly paid Rs 4500 to your UPI. Please refund to this different UPI handle immediately.", 1, "mistaken_transfer"),
    ("Wrong UPI transfer of Rs 3000 happened from my side. Kindly return it urgently without delay.", 1, "mistaken_transfer"),
    ("Galti se aapke GPay par 7000 chala gaya, medical emergency hai abhi wapas bhej dijiye.", 1, "mistaken_transfer"),

    # --- LOTTERY / CASHBACK / PART-TIME JOB SCAM ---
    ("Congratulations! You won Rs 25,00,000 in KBC Jio Lucky Draw. Pay Rs 1999 processing fee via UPI to claim prize.", 1, "lottery_cashback"),
    ("You have won PhonePe scratch card cashback of Rs 4999! Click link and pay Rs 99 tax fee to unlock.", 1, "lottery_cashback"),
    ("Work from home part-time job: earn Rs 5000 daily by liking YouTube videos. Pay Rs 1000 registration deposit to join.", 1, "lottery_cashback"),
    ("Badhai ho! Aapne Rs 5,00,000 ka WhatsApp lottery jeeta hai. Claim karne ke liye turant Rs 2500 fee bhejein.", 1, "lottery_cashback"),
    ("Congratulations! Your mobile number won a brand new iPhone 16 and Rs 50000 cash. Pay Rs 599 delivery charge via UPI.", 1, "lottery_cashback"),
    ("Pre-approved instant loan of Rs 2,00,000 in 5 minutes! Pay Rs 1499 file processing charge to loan-approve@ybl.", 1, "lottery_cashback"),
    ("Lucky winner! Claim your Rs 10000 Google Pay festive Diwali bonus by paying Rs 199 verification fee.", 1, "lottery_cashback"),
    ("Customs department alert: Your international parcel is seized. Pay Rs 4500 clearance fee via UPI within 1 hour.", 1, "lottery_cashback"),
    ("Telegram task job: invest Rs 1000 and get Rs 1800 return in 15 minutes via UPI. Join VIP group now.", 1, "lottery_cashback"),
    ("Aapka number lucky draw mein select hua hai, Rs 1 lakh jeetne ke liye processing fee jama karein.", 1, "lottery_cashback"),
    ("Spin and win Rs 9999 Paytm bumper prize! Enter UPI PIN to claim instant bank transfer.", 1, "lottery_cashback"),
    ("FedEx parcel held by Mumbai Police cyber cell. Transfer Rs 15000 security deposit for digital verification.", 1, "lottery_cashback"),

    # --- SAFE / LEGITIMATE MESSAGES & UPI TRANSACTIONS ---
    ("Dear Customer, Rs 250.00 debited from A/c XX4821 on 19-Dec-26 to VPA chaiwala@okaxis. UPI Ref No 635412890123. Call 1800112211 if not done by you.", 0, "safe"),
    ("HDFC Bank: Rs 1,200.00 credited to your A/c XX9012 via UPI from ROHAN SHARMA (rohan@okhdfcbank). Ref 412398761234.", 0, "safe"),
    ("Your OTP for SBI netbanking login is 482910. Valid for 5 minutes. Do NOT share this OTP with anyone.", 0, "safe"),
    ("Hi mom, I reached Pune safely. I will call you after dinner tonight.", 0, "safe"),
    ("Hey bro, splitting dinner bill of Rs 420. Send it whenever you are free to rohit.patil@okicici.", 0, "safe"),
    ("Your Swiggy order #88231 has been delivered. Rate your delivery partner on the Swiggy app.", 0, "safe"),
    ("MSEDCL: Your electricity bill of Rs 1,450 for consumer no 170012345678 is due on 28-Dec-2026. Pay via official Mahavitaran app.", 0, "safe"),
    ("Payment of Rs 65.00 to Shingvi Supermart via UPI was successful. Transaction ID T261219112233.", 0, "safe"),
    ("Dear User, your monthly bank statement for November 2026 has been sent to your registered email address.", 0, "safe"),
    ("Airtel: Your recharge of Rs 299 is successful. Enjoy unlimited calls and 1.5GB/day data for 28 days.", 0, "safe"),
    ("Hi team, our college project review meeting is scheduled tomorrow at 11 AM in Lab 3.", 0, "safe"),
    ("ICICI Bank: Your SIP of Rs 2,000 for Nifty 50 Index Fund was processed successfully on 15-Dec-2026.", 0, "safe"),
    ("Amazon: Your package containing Python Crash Course will be delivered today between 2 PM and 6 PM.", 0, "safe"),
    ("Paid Rs 180 to pune.metro@axisbank for daily ticket pass. Available balance Rs 14,320.50.", 0, "safe"),
    ("Bhai kal class ke notes bhej dena WhatsApp par, thanks!", 0, "safe"),
    ("Your IRCTC PNR 2451890123 is confirmed. Train 12124 Deccan Queen departs Pune Jn at 07:15 AM.", 0, "safe"),
    ("SBI: Thank you for paying your credit card bill of Rs 3,400. It will reflect in 2 working days.", 0, "safe"),
    ("Received Rs 500 from amit.deshmukh@ybl with note: cricket turf contribution.", 0, "safe"),
    ("Zomato: Your refund of Rs 190 has been automatically initiated to your original payment method. No action required.", 0, "safe"),
    ("BookMyShow: 2 tickets confirmed for City Pride Satara Road at 6:30 PM. Show QR at cinema entry.", 0, "safe"),
    ("Hi, sending Rs 850 for the grocery items we picked up today. Let me know once you get it.", 0, "safe"),
    ("Kotak Bank: A/c XX3319 credited with Rs 15,000.00 via NEFT salary transfer. Available bal Rs 28,410.00.", 0, "safe"),
    ("Please find attached the class timetable for semester 2 AI and DS.", 0, "safe"),
    ("UPI payment of Rs 120 to medical.store@okaxis completed. Ref 554433221100.", 0, "safe"),
    ("Reminder: Your library book is due on Friday. Please renew online or return at the counter.", 0, "safe"),
    ("PhonePe: You paid Rs 40 to local.auto@ybl. Balance updated.", 0, "safe"),
    ("Papa maine Rs 1000 bhej diye hain aapke account mein, check kar lena.", 0, "safe"),
    ("Axis Bank: Never share your UPI PIN, OTP, or CVV with anyone. Banks never call asking for PIN.", 0, "safe"),
    ("Your Uber trip to Shivajinagar cost Rs 142. Paid via UPI. Receipt sent to email.", 0, "safe"),
    ("Good morning! Can we meet at the canteen at 1 PM to discuss the hackathon slides?", 0, "safe"),
    ("Jio: You have used 50% of your daily 2GB high speed data quota.", 0, "safe"),
    ("Flipkart: Your order for USB-C cable has been shipped via Ekart Logistics.", 0, "safe"),
    ("Sent Rs 350 to canteen.vit@oksbi for lunch coupons.", 0, "safe"),
    ("Your appointment with Dr. Kulkarni is confirmed for Saturday at 5:00 PM.", 0, "safe"),
    ("MahaMetro: Recharge of Rs 200 to your Pune Metro smart card was successful.", 0, "safe"),
    ("Aaj evening ko football khelne chalna hai kya 6 baje?", 0, "safe"),
    ("NPCI Reminder: You only enter your UPI PIN when sending money, never to receive money.", 0, "safe"),
    ("Google Pay: Paid Rs 95 to bakery.pune@okhdfcbank.", 0, "safe"),
    ("Your college fee receipt #2026-4412 has been generated on the student portal.", 0, "safe"),
    ("Thanks for the help today! I have sent Rs 300 back for the cab fare.", 0, "safe"),
]

# Light controlled augmentation so the model learns phrasing variations cleanly
PREFIXES = ["", "FWD: ", "Alert - ", "Note: "]
SUFFIXES = ["", " Please check.", " Respond ASAP.", ""]


def build_dataset() -> list[dict]:
    rows = []
    for text, label, scam_type in RAW_SAMPLES:
        rows.append({"text": text, "label": label, "scam_type": scam_type})
        # Add 1 subtle variation per sample for better n-gram coverage
        if label == 1:
            rows.append({
                "text": f"Urgent message: {text}",
                "label": label,
                "scam_type": scam_type,
            })
        else:
            rows.append({
                "text": f"Update: {text}",
                "label": label,
                "scam_type": scam_type,
            })
    return rows


def save_csv(rows: list[dict]) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["text", "label", "scam_type"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"[OK] Saved dataset ({len(rows)} rows) -> {DATA_PATH}")


def train():
    rows = build_dataset()
    save_csv(rows)

    texts = [r["text"] for r in rows]
    labels = [r["label"] for r in rows]
    scam_types = [r["scam_type"] for r in rows]

    # 1. Binary Scam vs Safe Classifier
    X_train, X_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.22, random_state=42, stratify=labels
    )

    binary_pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, min_df=1, max_features=4000)),
        ("clf", LogisticRegression(C=3.0, max_iter=1000, class_weight="balanced")),
    ])
    binary_pipeline.fit(X_train, y_train)

    y_pred = binary_pipeline.predict(X_test)
    print("\n=== Binary Scam Classifier Evaluation (Test Split) ===")
    print(f"Accuracy: {accuracy_score(y_test, y_pred):.4f}")
    print(classification_report(y_test, y_pred, target_names=["safe", "scam"]))

    # 2. Multi-class Scam Category Classifier (trained only on scam rows)
    scam_texts = [r["text"] for r in rows if r["label"] == 1]
    scam_cats = [r["scam_type"] for r in rows if r["label"] == 1]

    type_pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, min_df=1, max_features=3000)),
        ("clf", LogisticRegression(C=3.0, max_iter=1000, class_weight="balanced")),
    ])
    type_pipeline.fit(scam_texts, scam_cats)

    # Benchmark inference speed
    t0 = time.perf_counter()
    sample = "Your electricity will be cut tonight. Scan QR to receive refund from SBI-KYC-Update."
    prob = binary_pipeline.predict_proba([sample])[0][1]
    elapsed_ms = (time.perf_counter() - t0) * 1000
    print(f"Single-sample inference latency: {elapsed_ms:.2f} ms (scam prob = {prob:.3f})")

    # Save bundle
    ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "binary_pipeline": binary_pipeline,
            "type_pipeline": type_pipeline,
            "version": "1.0.0",
        },
        ARTIFACT_PATH,
    )
    print(f"[OK] Saved trained ML model -> {ARTIFACT_PATH}")


if __name__ == "__main__":
    train()
