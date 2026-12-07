#!/usr/bin/env python3
"""Weekly keyword rank check for WealthBoard in the US, Canada and the EU storefronts.

Each country is searched with the English terms plus the terms in its local language(s)
(keywords.json). The Canada-only terms (TFSA, RRSP, Canadian stocks) are searched only
in Canada. Results are appended to data/ranks.csv: one row per country, language and term.
Rank is the 1-based position in the first 200 (iOS) / 250 (Android) results; empty = not found.

iOS: Apple's public iTunes Search API.  Android: google-play-scraper via check_play.mjs.
"""
import csv, datetime, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

# country -> languages searched there (English is added for every country).
COUNTRY_LANGS = {
    "us": [], "ca": ["fr-ca"],
    "at": ["de"], "be": ["nl", "fr"], "bg": ["bg"], "hr": ["hr"], "cy": ["el"], "cz": ["cs"],
    "dk": ["da"], "ee": ["et"], "fi": ["fi"], "fr": ["fr"], "de": ["de"], "gr": ["el"],
    "hu": ["hu"], "ie": [], "it": ["it"], "lv": ["lv"], "lt": ["lt"], "lu": ["fr", "de"],
    "mt": [], "nl": ["nl"], "pl": ["pl"], "pt": ["pt"], "ro": ["ro"], "sk": ["sk"],
    "si": ["sl"], "es": ["es"], "se": ["sv"],
}
CANADA_ONLY = {"TFSA tracker", "RRSP tracker", "Canadian dividend stocks"}
IOS_NAME = "wealthboard"          # matched against the app name, lowercase
PLAY_ID = "ca.tristan.portfolio"  # Google Play package name
IOS_DELAY = 3.5                   # seconds between iTunes calls (Apple allows roughly 20 a minute)
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "ranks.csv")


def load_terms():
    with open(os.path.join(HERE, "keywords.json"), encoding="utf-8") as f:
        return json.load(f)


def jobs_for(country, terms):
    """[(lang, [terms])] for one country."""
    jobs = []
    english = terms["en"] if country == "ca" else [t for t in terms["en"] if t not in CANADA_ONLY]
    jobs.append(("en", english))
    for lang in COUNTRY_LANGS[country]:
        jobs.append((lang, terms[lang]))
    return jobs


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


def play_ranks(country, lang, terms):
    script = os.path.join(HERE, "check_play.mjs")
    out = subprocess.run(
        ["node", script, country, lang.split("-")[0], PLAY_ID] + terms,
        capture_output=True, text=True, timeout=1500, check=True,
    ).stdout
    return json.loads(out)


def main():
    terms = load_terms()
    today = datetime.date.today().isoformat()
    new_file = not os.path.exists(OUT)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["date", "country", "language", "keyword", "ios_rank", "android_rank"])
        for country in COUNTRY_LANGS:
            for lang, batch in jobs_for(country, terms):
                try:
                    play = play_ranks(country, lang, batch)
                except Exception as e:  # keep the iOS results even if Play fails
                    print("Play check failed for", country, lang, e, file=sys.stderr)
                    play = {}
                for t in batch:
                    try:
                        ios = ios_rank(t, country)
                    except Exception as e:
                        print("iOS check failed for", country, t, e, file=sys.stderr)
                        ios = ""
                    time.sleep(IOS_DELAY)
                    w.writerow([today, country.upper(), lang, t, ios, play.get(t, "")])
                f.flush()


if __name__ == "__main__":
    main()
