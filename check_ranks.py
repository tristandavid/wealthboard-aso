#!/usr/bin/env python3
"""Weekly keyword rank check for WealthBoard, Transly Pocket, Pocket Playbox and Contribution Room in the US, Canada and the
EU storefronts. An app can list its own "countries" (country -> extra languages) to check fewer storefronts.

Each country is searched with the English terms plus the terms in its local language(s)
(keywords-<app>.json). The Canada-only terms (TFSA, RRSP, Canadian stocks) are searched only
in Canada. Results are appended to one CSV per app: one row per country, language and term.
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
# The apps to check. "ios" matches the result by App Store id (exact) or by name (lowercase,
# contained in the app name).
APPS = [
    {"name": "wealthboard", "keywords": "keywords-wealthboard.json", "out": "data/ranks.csv",
     "ios": {"name": "wealthboard"}, "play": "ca.tristan.portfolio",
     "canada_only": {"TFSA tracker", "RRSP tracker", "Canadian dividend stocks"}},
    {"name": "transly", "keywords": "keywords-transly.json", "out": "data/ranks-transly.csv",
     "ios": {"id": 6816796550}, "play": "com.translypocket.app",
     "canada_only": set()},
    {"name": "pocketplaybox", "keywords": "keywords-pocketplaybox.json", "out": "data/ranks-pocketplaybox.csv",
     "ios": {"id": 6836146177}, "play": "com.wealthboardapps.pocketplaybox",
     "canada_only": set()},
    # Canadian and US accounts only, so just the two stores that matter: French in Canada, Spanish in the US.
    {"name": "contributionroom", "keywords": "keywords-contributionroom.json", "out": "data/ranks-contributionroom.csv",
     "ios": {"id": 6819131319}, "play": "com.contributionroom.app",
     "countries": {"us": ["es"], "ca": ["fr-ca"]},
     "canada_only": {"TFSA", "TFSA tracker", "TFSA calculator", "RRSP", "RRSP tracker", "FHSA", "RESP", "CRA"}},
]
IOS_DELAY = 3.5                   # seconds between iTunes calls (Apple allows roughly 20 a minute)
HERE = os.path.dirname(os.path.abspath(__file__))


def load_terms(app):
    with open(os.path.join(HERE, app["keywords"]), encoding="utf-8") as f:
        return json.load(f)


def jobs_for(country, terms, canada_only=frozenset(), langs=None):
    """[(lang, [terms])] for one country. `langs` overrides COUNTRY_LANGS[country]."""
    jobs = []
    english = terms["en"] if country == "ca" else [t for t in terms["en"] if t not in canada_only]
    jobs.append(("en", english))
    for lang in (COUNTRY_LANGS[country] if langs is None else langs):
        jobs.append((lang, terms[lang]))
    # "local" = terms searched only in one country (stock indexes, local market names).
    # The "eu" entry applies to every country except the US and Canada.
    local = dict(terms.get("local", {}).get(country, {}))
    if country not in ("us", "ca"):
        for lang, extra in terms.get("local", {}).get("eu", {}).items():
            local[lang] = local.get(lang, []) + extra
    for lang, extra in local.items():
        for i, (l, batch) in enumerate(jobs):
            if l == lang:
                jobs[i] = (l, batch + [t for t in extra if t not in batch])
                break
        else:
            jobs.append((lang, list(extra)))
    return jobs


def ios_rank(term, country, match):
    url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
        {"term": term, "country": country, "entity": "software", "limit": 200}
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                results = json.load(r).get("results", [])
            for i, app in enumerate(results, 1):
                if "id" in match:
                    if app.get("trackId") == match["id"]:
                        return i
                elif match["name"] in app.get("trackName", "").lower():
                    return i
            return ""
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and attempt < 2:
                time.sleep(60)  # rate limited: wait a minute and try again
                continue
            raise
    return ""


def play_ranks(country, lang, play_id, terms):
    script = os.path.join(HERE, "check_play.mjs")
    out = subprocess.run(
        ["node", script, country, lang.split("-")[0], play_id] + terms,
        capture_output=True, text=True, timeout=1500, check=True,
    ).stdout
    return json.loads(out)


def run_app(app):
    terms = load_terms(app)
    today = datetime.date.today().isoformat()
    out = os.path.join(HERE, app["out"])
    new_file = not os.path.exists(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["date", "country", "language", "keyword", "ios_rank", "android_rank"])
        countries = app.get("countries", COUNTRY_LANGS)
        for country in countries:
            for lang, batch in jobs_for(country, terms, app["canada_only"], countries[country]):
                try:
                    play = play_ranks(country, lang, app["play"], batch)
                except Exception as e:  # keep the iOS results even if Play fails
                    print(app["name"], "Play check failed for", country, lang, e, file=sys.stderr)
                    play = {}
                for t in batch:
                    try:
                        ios = ios_rank(t, country, app["ios"])
                    except Exception as e:
                        print(app["name"], "iOS check failed for", country, t, e, file=sys.stderr)
                        ios = ""
                    time.sleep(IOS_DELAY)
                    w.writerow([today, country.upper(), lang, t, ios, play.get(t, "")])
                f.flush()


def main():
    # Optional: ONLY_APP=pocketplaybox (or wealthboard / transly / contributionroom) checks just that app.
    only = os.environ.get("ONLY_APP", "").strip().lower()
    for app in APPS:
        if only and only != "all" and app["name"] != only:
            continue
        run_app(app)


if __name__ == "__main__":
    main()
