import os
import re
import requests
from datetime import datetime
import pytz
from flask import Flask, request
from apscheduler.schedulers.background import BackgroundScheduler
import sheets_manager as db

app = Flask(__name__)

PAGE_ACCESS_TOKEN = os.environ.get("PAGE_ACCESS_TOKEN")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "my_secret_verify_token")
PAGE_ID = os.environ.get("PAGE_ID")
CAIRO_TZ = pytz.timezone("Africa/Cairo")

def normalize_arabic(text):
    text = str(text).strip().lower()
    text = re.sub("[إأآا]", "ا", text)
    text = re.sub("ى", "ي", text)
    text = re.sub("ؤ", "ء", text)
    text = re.sub("ئ", "ء", text)
    text = re.sub("ة", "ه", text)
    text = re.sub(r'[^\w\s]', '', text) 
    return " ".join(text.split())

def post_to_facebook(message):
    url = f"https://facebook.com{PAGE_ID}/feed"
    payload = {"message": message, "access_token": PAGE_ACCESS_TOKEN}
    res = requests.post(url, data=payload).json()
    return res.get("id")

def publish_daily_questions():
    today_str = datetime.now(CAIRO_TZ).strftime("%Y-%m-%d")
    sheet, questions = db.get_today_questions(today_str)
    for i, q in enumerate(questions, start=1):
        msg = f"📌 سؤال اليوم ({i}/3):\n\n{q['question']}\n\n✍️ اكتب إجابتك في التعليقات!"
        post_id = post_to_facebook(msg)
        if post_id:
            sheet.update_cell(q["row"], 4, post_id)

def announce_leaderboard():
    leaders = db.get_top_leaders(limit=5)
    if not leaders:
        return
    msg = "🏆 قائمة المتصدرين في المسابقة حتى الآن:\n\n"
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
    for idx, user in enumerate(leaders):
        medal = medals[idx] if idx < len(medals) else "⭐"
        msg += f"{medal} {user['Name']} — {user['Points']} نقطة\n"
    msg += "\n⏳ استعدوا لأسئلة اليوم بعد قليل!"
    post_to_facebook(msg)

scheduler = BackgroundScheduler(timezone=CAIRO_TZ)
scheduler.add_job(announce_leaderboard, 'cron', hour=20, minute=55)   # 8:55 مساءً
scheduler.add_job(publish_daily_questions, 'cron', hour=21, minute=0) # 9:00 مساءً
scheduler.start()

@app.route("/webhook", methods=["GET"])
def verify_webhook():
    if request.args.get("hub.verify_token") == VERIFY_TOKEN:
        return request.args.get("hub.challenge")
    return "Invalid verify token", 403

@app.route("/webhook", methods=["POST"])
def handle_webhook():
    data = request.json
    if data.get("object") == "page":
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                val = change.get("value", {})
                if change.get("field") == "feed" and val.get("item") == "comment" and val.get("verb") == "add":
                    post_id = val.get("post_id")
                    comment_text = val.get("message", "")
                    user_info = val.get("from", {})
                    user_id = user_info.get("id")
                    user_name = user_info.get("name", "متسابق")

                    if user_id == PAGE_ID:
                        continue

                    active_posts = db.get_active_posts()
                    if post_id in active_posts:
                        correct_ans = normalize_arabic(active_posts[post_id])
                        user_ans = normalize_arabic(comment_text)

                        if user_ans == correct_ans and not db.has_user_answered(post_id, user_id):
                            db.record_correct_answer(post_id, user_id, user_name)

    return "OK", 200

@app.route("/")
def home():
    return "Facebook Competition Bot is Running!"

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
