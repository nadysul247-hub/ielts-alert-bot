import os
import sys
import json
import time
import random
import requests
from curl_cffi import requests as cf_requests

# ==========================================
# 1. إعدادات الموقع
# ==========================================
CHECK_URL = "https://ieltsregistration.britishcouncil.org/modernisation/api/districts/flexible/exams/PF~IELTS/exam-dates?lang=en-GB"
REQUEST_METHOD = "POST"
PAYLOAD = {"daysToNearestCdExam": 0, "districtIds": [3298], "examModule": 1}

# ==========================================
# 2. إعدادات تلغرام
# ==========================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
CHAT_ID = os.environ.get("CHAT_ID", "")
SEEN_FILE = "seen_dates.json"

HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Origin": "https://ieltsregistration.britishcouncil.org",
    "Referer": "https://ieltsregistration.britishcouncil.org/",
    "Accept-Language": "en-GB,en;q=0.9",
}

def send_telegram(message):
    if not BOT_TOKEN or not CHAT_ID:
        raise ValueError("يرجى التأكد من إدخال BOT_TOKEN و CHAT_ID.")
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    resp = requests.post(url, json={"chat_id": CHAT_ID, "text": message}, timeout=15)
    resp.raise_for_status()

def load_seen():
    if os.path.exists(SEEN_FILE):
        try:
            with open(SEEN_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()

def save_seen(seen_set):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(list(seen_set)), f, ensure_ascii=False, indent=2)

def extract_dates(data):
    items = []
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        for key in ("examDates", "dates", "sessions", "results", "data", "items"):
            if isinstance(data.get(key), list):
                items = data[key]
                break
        if not items:
            for val in data.values():
                if isinstance(val, list) and len(val) > 0:
                    items = val
                    break

    results = []
    for item in items:
        if isinstance(item, dict):
            date_val = item.get("date") or item.get("examDate") or item.get("startDate") or item.get("sessionDate")
            loc_val = item.get("location") or item.get("city") or item.get("venue") or ""
            if date_val:
                results.append(f"{date_val} {loc_val}".strip())
            else:
                results.append(json.dumps(item, ensure_ascii=False)[:150])
        else:
            results.append(str(item))
    return results

def check_once():
    if REQUEST_METHOD.upper() == "POST":
        resp = cf_requests.post(
            CHECK_URL,
            headers=HEADERS,
            json=PAYLOAD,
            impersonate="chrome",
            timeout=25,
        )
    else:
        resp = cf_requests.get(
            CHECK_URL,
            headers=HEADERS,
            impersonate="chrome",
            timeout=25,
        )

    if resp.status_code != 200:
        print(f"فشل الاتصال برمز: {resp.status_code}")
        print("تفاصيل الرد:", resp.text[:300])
        resp.raise_for_status()

    data = resp.json()
    current_dates = extract_dates(data)
    seen_dates = load_seen()
    new_dates = [d for d in current_dates if d not in seen_dates]

    if new_dates:
        seen_dates.update(new_dates)
        save_seen(seen_dates)
        text = "🚨 تنبيه! ظهرت مواعيد IELTS جديدة الآن:\n\n" + "\n".join(f"• {d}" for d in new_dates[:15])
        send_telegram(text)
        print(f"[تم الإرسال] تم رصد {len(new_dates)} موعد جديد.")
    else:
        print("تم فحص الموقع بنجاح: لا توجد مواعيد جديدة حالياً.")

if __name__ == "__main__":
    if "--test" in sys.argv:
        send_telegram("✅ تم ربط البوت بنجاح! ستصلكِ التنبيهات هنا فور ظهور المواعيد.")
        print("تم إرسال رسالة الاختبار إلى تلغرام.")
        sys.exit(0)

    if "--loop" in sys.argv:
        print("بدأ الفحص المستمر على الحاسوب... (لإيقافه اضغطي Ctrl + C)")
        while True:
            try:
                check_once()
            except Exception as e:
                print(f"حدث خطأ أثناء الفحص: {e}")
            time.sleep(random.randint(45, 75))
    else:
        check_once()