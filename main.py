import json
import os
import time
from datetime import date

import gspread
from dotenv import load_dotenv

from imap_reader import fetch_email_texts
from job_scorer import score_email

load_dotenv()

MIN_SCORE = 7
MIN_SALARY = 7000
EXCLUDE_WORDS = ["senior", "lead", "head of", "principal", "manager", "kierownik", "dyrektor", "starszy"]

def detect_source(url):
    for name in ["linkedin", "pracuj", "justjoin"]:
        if name in url.lower():
            return name
    return "other"

def is_suitable(v):
    title = str(v.get("title", "")).lower()
    too_senior = any(word in title for word in EXCLUDE_WORDS)
    location = str(v.get("location", "")).lower()
    in_warsaw = "warszaw" in location or "warsaw" in location
    b2b_only = v.get("b2b_only") is True
    salary = v.get("salary_min")
    low_salary = isinstance(salary, (int, float)) and salary < MIN_SALARY
    return in_warsaw and not b2b_only and not low_salary and not too_senior

def write_rows(ws, rows):
    for attempt in range(3):
        try:
            next_row = len(ws.get_all_values()) + 1
            ws.update(
                values=rows,
                range_name=f"A{next_row}",
                value_input_option="USER_ENTERED",
            )
            return True
        except Exception as e:
            print(f"Sheets write attempt {attempt + 1} failed: {type(e).__name__}")
            time.sleep(10)
    return False


def main():
    sa_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
    if sa_json:
        gc = gspread.service_account_from_dict(json.loads(sa_json))
    else:
        gc = gspread.service_account(filename="service_account.json")
    gc.set_timeout(60)
    ws = gc.open_by_key(os.getenv("SPREADSHEET_ID")).sheet1
    existing = {u.split("?")[0] for u in ws.col_values(8)[1:]}

    added = 0
    for text in fetch_email_texts(days=4):
        rows = []
        for v in score_email(text):
            url = v.get("url") or ""
            key = url.split("?")[0]
            try:
                score = float(v.get("score", 0))
            except (TypeError, ValueError):
                score = 0
            if score < MIN_SCORE or not url or key in existing or not is_suitable(v):
                continue
            existing.add(key)
            rows.append([
                str(date.today()), v.get("title", ""), v.get("company", ""),
                v.get("location", ""), score, v.get("fit", ""), v.get("reason", ""),
                url, detect_source(url), "Нова",
            ])
        if rows and write_rows(ws, rows):
            added += len(rows)
    print(f"Added {added} new vacancies")


if __name__ == "__main__":
    main()