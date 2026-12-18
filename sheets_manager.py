import os
import json
import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://googleapis.com",
    "https://googleapis.com"
]

def get_sheet_client():
    creds_json = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    creds_dict = json.loads(creds_json)
    creds = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
    return gspread.authorize(creds)

SHEET_NAME = os.environ.get("GOOGLE_SHEET_NAME", "Facebook_Competition")

def get_today_questions(today_str):
    client = get_sheet_client()
    sheet = client.open(SHEET_NAME).worksheet("Questions")
    records = sheet.get_all_records()
    today_qs = []
    for idx, row in enumerate(records, start=2):
        if str(row["Date"]).strip() == today_str and not str(row["Post_ID"]).strip():
            today_qs.append({"row": idx, "question": row["Question"], "answer": row["Answer"]})
    return sheet, today_qs[:3]

def get_active_posts():
    client = get_sheet_client()
    sheet = client.open(SHEET_NAME).worksheet("Questions")
    records = sheet.get_all_records()
    active = {}
    for row in records:
        post_id = str(row["Post_ID"]).strip()
        if post_id:
            active[post_id] = str(row["Answer"]).strip()
    return active

def has_user_answered(post_id, user_id):
    client = get_sheet_client()
    log_sheet = client.open(SHEET_NAME).worksheet("Answered_Log")
    records = log_sheet.get_all_records()
    for row in records:
        if str(row["Post_ID"]) == str(post_id) and str(row["User_ID"]) == str(user_id):
            return True
    return False

def record_correct_answer(post_id, user_id, user_name):
    client = get_sheet_client()
    wb = client.open(SHEET_NAME)
    
    log_sheet = wb.worksheet("Answered_Log")
    log_sheet.append_row([str(post_id), str(user_id)])
    
    lb_sheet = wb.worksheet("Leaderboard")
    records = lb_sheet.get_all_records()
    for idx, row in enumerate(records, start=2):
        if str(row["User_ID"]) == str(user_id):
            new_points = int(row["Points"]) + 1
            lb_sheet.update_cell(idx, 3, new_points)
            return new_points
            
    lb_sheet.append_row([str(user_id), user_name, 1])
    return 1

def get_top_leaders(limit=5):
    client = get_sheet_client()
    lb_sheet = client.open(SHEET_NAME).worksheet("Leaderboard")
    records = lb_sheet.get_all_records()
    sorted_leaders = sorted(records, key=lambda x: int(x["Points"]), reverse=True)
    return sorted_leaders[:limit]
