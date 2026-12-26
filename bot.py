import os
import re
import sys
import json
import time
import random
import subprocess
import requests
from curl_cffi import requests as cf_requests

# ==========================================
# 1. إعدادات الموقع (مطابقة للطلب الأول في المتصفح)
# ==========================================
CHECK_URL = "https://ieltsregistration.britishcouncil.org/modernisation/api/districts/exams/PF~IELTS/exam-dates?lang=en-GB"
BOOKING_LINK = "https://ieltsregistration.britishcouncil.org/"

PAYLOAD = {
    "daysToNearestCdExam": 0,
    "daysToNearestPbExam": 0,
    "ieltsModule": 1,
    "examFormat": 2,
    "districtIds": [3298],
}

# ==========================================
# 2. إعدادات تلغرام والملفات
# ==========================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
CHAT_ID = os.environ.get("CHAT_ID", "")
STATE_FILE = "last_open_dates.json"

HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Origin": "https://ieltsregistration.britishcouncil.org",
    "Referer": "https://ieltsregistration.britishcouncil.org/",
    "Accept-Language": "en-GB,en;q=0.9",
}

def play_mac_alarm():
    """تشغيل صوت تنبيه فوري على الماك."""
    if sys.platform == "darwin":
        for _ in range(3):
            subprocess.run(["afplay", "/System/Library/Sounds/Glass.aiff"], check=False)

def send_telegram(message):
    if not BOT_TOKEN or not CHAT_ID:
        raise ValueError("يرجى التأكد من إدخال BOT_TOKEN و CHAT_ID.")
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    resp = requests.post(url, json={"chat_id": CHAT_ID, "text": message}, timeout=15)
    resp.raise_for_status()

def load_last_open():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()

def save_last_open(open_set):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(list(open_set)), f, ensure_ascii=False, indent=2)

def extract_dates(raw_text):
    # يلتقط التاريخ بصيغة YYYY-MM-DD سواء ورد منفرداً أو متبوعاً بـ T00:00:00
    return sorted(set(re.findall(r"\b202[6-9]-\d{2}-\d{2}", raw_text)))

def check_once(debug=False):
    resp = cf_requests.post(
        CHECK_URL,
        headers=HEADERS,
        json=PAYLOAD,
        impersonate="chrome",
        timeout=20,
    )

    if resp.status_code != 200:
        print(f"[{time.strftime('%H:%M:%S')}] فشل الاتصال برمز: {resp.status_code}")
        resp.raise_for_status()

    raw_text = resp.text
    if debug:
        print("الرد الخام من الموقع:", raw_text[:500])

    current_open = set(extract_dates(raw_text))
    previous_open = load_last_open()
    newly_opened = sorted(current_open - previous_open)

    if current_open != previous_open:
        save_last_open(current_open)

    if newly_opened:
        msg = (
            "🚨🚨 موعد IELTS على الحاسوب مفتوح الآن في الجزائر!\n\n"
            + "\n".join(f"📅 {d}" for d in newly_opened[:15])
            + f"\n\n🔗 احجزي فوراً:\n{BOOKING_LINK}"
        )
        print(f"[{time.strftime('%H:%M:%S')}] 🚨 موعد جديد: {newly_opened}")
        play_mac_alarm()
        send_telegram(msg)
    else:
        print(f"[{time.strftime('%H:%M:%S')}] لا توجد مواعيد مفتوحة الآن.")

if __name__ == "__main__":
    if "--test" in sys.argv:
        play_mac_alarm()
        send_telegram("✅ تم تحديث البوت بالرابط والبيانات الصحيحة للجزائر!")
        print("تم الاختبار بنجاح.")
        sys.exit(0)

    if "--debug" in sys.argv:
        check_once(debug=True)
        sys.exit(0)

    if "--loop" in sys.argv:
        print("🚀 بدأ الفحص السريع (كل 18–25 ثانية)... للإيقاف اضغطي Ctrl + C")
        while True:
            try:
                check_once()
            except Exception as e:
                print(f"[{time.strftime('%H:%M:%S')}] خطأ مؤقت: {e}")
            time.sleep(random.randint(18, 25))
    else:
        check_once()
