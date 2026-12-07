#!/usr/bin/env python3
"""Weekly keyword rank check for WealthBoard in the US, Canada and the EU App Store / Google Play storefronts.

iOS: Apple's public iTunes Search API (results come back in ranked order).
Android: the google-play-scraper npm package, called through check_play.mjs.
Appends one row per keyword per country to data/ranks.csv.
Rank is the 1-based position in the first 200 (iOS) / 250 (Android) results; empty means not found.
The keywords are searched in English in every country.
"""
import csv, datetime, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

# US, Canada, then the 27 EU member states (ISO country codes).
COUNTRIES = [
    "us", "ca",
    "at", "be", "bg", "hr", "cy", "cz", "dk", "ee", "fi", "fr", "de", "gr", "hu",
    "ie", "it", "lv", "lt", "lu", "mt", "nl", "pl", "pt", "ro", "sk", "si", "es", "se",
]
IOS_NAME = "wealthboard"          # matched against the app name, lowercase
PLAY_ID = "ca.tristan.portfolio"  # Google Play package name
IOS_DELAY = 3.5                   # seconds between iTunes calls (Apple allows roughly 20 a minute)
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "ranks.csv")


def keywords():
    return [k.strip() for k in open(os.path.join(HERE, "keywords.txt"), encoding="utf-8") if k.strip()]


def ios_rank(term, country):
    url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
        {"term": term, "country": country, "entity": "software", "limit": 200}
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                results = json.load(r).get("results", [])
            for i, app in enumerate(results, 1):
                if IOS_NAME in app.get("trackName", "").lower():
                    return i
            return ""
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and attempt < 2:
                time.sleep(60)  # rate limited: wait a minute and try again
                continue
            raise
    return ""


def play_ranks(country, terms):
    script = os.path.join(HERE, "check_play.mjs")
    out = subprocess.run(
        ["node", script, country, PLAY_ID] + terms,
        capture_output=True, text=True, timeout=1200, check=True,
    ).stdout
    return json.loads(out)


def main():
    terms = keywords()
    today = datetime.date.today().isoformat()
    new_file = not os.path.exists(OUT)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["date", "country", "keyword", "ios_rank", "android_rank"])
        for country in COUNTRIES:
            try:
                play = play_ranks(country, terms)
            except Exception as e:  # keep the iOS results even if Play fails
                print("Play check failed for", country, e, file=sys.stderr)
                play = {}
            for t in terms:
                try:
                    ios = ios_rank(t, country)
                except Exception as e:
                    print("iOS check failed for", country, t, e, file=sys.stderr)
                    ios = ""
                time.sleep(IOS_DELAY)
                w.writerow([today, country.upper(), t, ios, play.get(t, "")])
            f.flush()


if __name__ == "__main__":
    main()
