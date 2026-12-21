#!/usr/bin/env python3
"""Keyword ideas with a rough popularity and difficulty signal, for each app in APPS (English storefronts).

For each seed word it asks the App Store search box for autocomplete suggestions (a phrase that is
suggested is a phrase people type; a lower position means more popular), then looks at the top 10
apps for each suggestion: the median number of ratings of the top 5 is the difficulty (more
ratings = harder to beat). Writes data/keyword-ideas.csv. Free, no account needed; estimates only.
"""
import csv, datetime, json, os, re, statistics, time, urllib.parse, urllib.request

APPS = {
    "transly": ["transcribe", "transcription", "speech to text", "voice to text", "dictation", "lecture",
                "meeting transcriber", "voice recorder", "live captions", "live subtitles", "translator",
                "offline translator", "camera translator", "audio to text", "video subtitles", "notes recorder"],
    "wealthboard": ["dividend", "dividend tracker", "dividend calendar", "portfolio tracker", "stock portfolio",
                    "investment tracker", "TFSA", "RRSP", "Canadian stocks", "net worth tracker", "passive income",
                    "stock tracker", "ETF tracker", "FIRE calculator", "watchlist", "capital gains"],
    "pocketplaybox": ["offline games", "no wifi games", "games without internet", "mini games", "puzzle games",
                      "brain games", "casual games", "relaxing games", "anti stress games", "word games",
                      "airplane games", "satisfying games", "tap games", "one tap games", "kids offline games"],
    "contributionroom": ["contribution room", "contribution limit", "TFSA", "RRSP", "FHSA", "RESP", "Roth IRA", "IRA",
                         "401k", "HSA", "retirement savings", "over contribution", "catch-up contribution",
                         "tax refund calculator", "CRA", "retirement calculator"],
}
STORES = {"US": 143441, "CA": 143455, "GB": 143444, "AU": 143460}


def get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception:
            time.sleep(2)
    return b""


def hints(term, store):
    url = "https://search.itunes.apple.com/WebObjects/MZSearchHints.woa/wa/hints?" + urllib.parse.urlencode(
        {"clientApplication": "Software", "term": term})
    raw = get(url, {"X-Apple-Store-Front": f"{store}-1,29", "User-Agent": "Mozilla/5.0"}).decode("utf8", "ignore")
    return re.findall(r"<key>term</key>\s*<string>([^<]+)</string>", raw)


def difficulty(term, country):
    url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
        {"term": term, "country": country, "entity": "software", "limit": 10})
    try:
        res = json.loads(get(url) or b"{}").get("results", [])
    except Exception:
        return None, 0
    counts = [a.get("userRatingCount", 0) for a in res[:5]]
    return (int(statistics.median(counts)) if counts else None), len(res)


def run(app, seeds):
    rows, seen = [], set()
    for country, store in STORES.items():
        for seed in seeds:
            for pos, term in enumerate(hints(seed, store)[:8], 1):
                key = (country, term.lower())
                if key in seen:
                    continue
                seen.add(key)
                diff, n = difficulty(term, country)
                rows.append([datetime.date.today().isoformat(), country, seed, term, pos, diff if diff is not None else "", n])
                time.sleep(0.4)
    rows.sort(key=lambda r: (r[1], r[4], r[5] if r[5] != "" else 10**9))
    with open(f"data/keyword-ideas-{app}.csv", "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["date", "country", "seed", "suggestion", "suggest_position", "difficulty_median_ratings_top5", "results"])
        w.writerows(rows)
    print(f"{app}: {len(rows)} suggestions written")


def main():
    only = os.environ.get("ONLY_APP", "all")
    for app, seeds in APPS.items():
        if only in ("all", "", app):
            run(app, seeds)


if __name__ == "__main__":
    main()
