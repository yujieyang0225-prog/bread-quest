"""Render the dashboard with made-up data (fictional companies and people) for the README screenshots.

    python3 docs/demo/make_demo.py [--lang en|zh] [--out docs/demo/dashboard-demo.html]
"""
import argparse
import datetime as dt
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from breadquest import dashboard, outcomes  # noqa: E402

COMPANIES = ["Acme Robotics", "Northwind Sensors", "Globex Mobility", "Initech AI", "Umbrella Medtech", "Stark Drives",
             "Wayne Photonics", "Hooli Cloud", "Soylent Energy", "Vandelay Systems", "Tyrell Vision", "Cyberdyne Labs",
             "Aperture Devices", "Oscorp Chips", "Massive Dynamic", "Wonka Automation", "Gringotts Data", "Monarch Aero"]
ROLES = ["Working Student Embedded Software", "Internship Robotics Perception", "Working Student Data Engineering",
         "Internship Firmware Test", "Working Student ML Tooling", "Internship Control Systems",
         "Working Student Test Automation", "Internship Computer Vision"]
SOURCES = ["employer feed"] * 5 + ["web-search sweep"] * 2 + ["job platform scan"] * 2 + ["Bundesagentur feed"]


def rows(rng, today):
    out = []
    for i in range(42):
        sent = today - dt.timedelta(days=rng.randint(1, 60))
        age = rng.choice([0, 1, 2, 3, 5, 6, 9, 12, 20, 35])
        r = rng.random()
        if i < 4:
            status, outcome = rng.choice(["drafted", "ready"]), ""
        elif r < 0.08:
            status, outcome = "offer", "interview"
        elif r < 0.25:
            status, outcome = "interview", "interview"
        elif r < 0.55:
            status, outcome = "rejected", "rejected"
        elif r < 0.6:
            status, outcome = "withdrawn", "withdrawn"
        else:
            status, outcome = "applied", "waiting"
        if outcome == "rejected" and rng.random() < 0.3:     # rejected after an interview
            outcome = "interview"
        company, role = COMPANIES[i % len(COMPANIES)], rng.choice(ROLES)
        sent_s = sent.isoformat() if status not in ("drafted", "ready") else ""
        out.append({"company": company, "position": role, "status": status, "score": str(rng.randint(48, 92)),
                    "submitted": sent_s, "created": (sent - dt.timedelta(days=1)).isoformat(),
                    "interview_at": (today + dt.timedelta(days=rng.randint(1, 9))).isoformat() + " 10:00"
                    if status == "interview" else "", "link": "https://example.com/job",
                    "folder": f"applications/{company.replace(' ', '_')}/{role.replace(' ', '_')}/",
                    "source": rng.choice(SOURCES), "posted": (sent - dt.timedelta(days=age)).isoformat() if sent_s else "",
                    "age": age if sent_s else None, "age_bucket": outcomes.age_bucket(age if sent_s else None),
                    "outcome": outcome if sent_s else "", "confirmed": outcome != "waiting" or rng.random() < 0.5,
                    "history": [{"date": sent_s or today.isoformat(), "status": status, "note": "demo"}], "mails": [],
                    "files": [], "jd": "Demo posting text.", "referred": rng.random() < 0.18})
    return out


def contacts(rng):
    names = ["Sam Rivera", "Kim Novak", "Lee Park", "Ana Costa", "Max Weber", "Ola Nord", "Ravi Shah", "Mia Lund",
             "Tom Berg", "Eva Roth", "Ian Cole", "Zoe Hart", "Noah Kent", "Lia Moro"]
    order = ["request", "connected", "coffee_chat", "referral", "interview"]
    out = []
    for n in names:
        reach = rng.choices(range(len(order)), weights=[3, 4, 3, 2, 1])[0]
        stage = order[reach] if rng.random() < 0.6 else rng.choice(["ignored", "closed"])
        out.append({"name": n, "company": rng.choice(COMPANIES), "channel": rng.choice(["linkedin", "event", "alumni"]),
                    "stage": stage, "furthest": order[reach], "application": ""})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="en")
    ap.add_argument("--out", type=Path, default=Path(__file__).with_name("dashboard-demo.html"))
    a = ap.parse_args()
    rng, today = random.Random(7), dt.date(2026, 12, 10)
    data = {"generated": "demo data · fictional companies", "rows": rows(rng, today), "contacts": contacts(rng)}
    html = dashboard.localize(dashboard.TEMPLATE.read_text(encoding="utf-8"), a.lang)
    a.out.write_text(html.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False), 1), encoding="utf-8")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
