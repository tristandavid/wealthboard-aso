// usage: node check_play.mjs <country> <lang> <appId> <term> [<term> ...]
// Prints {"term": rank or ""} as JSON. Rank is 1-based within the first 250 results.
import gplay from "google-play-scraper";

const [country, lang, appId, ...terms] = process.argv.slice(2);
const out = {};
for (const term of terms) {
  try {
    const res = await gplay.search({ term, country, lang, num: 250 });
    const i = res.findIndex((a) => a.appId === appId);
    out[term] = i >= 0 ? i + 1 : "";
  } catch (e) {
    console.error("Play search failed for", term, e.message);
    out[term] = "";
  }
  await new Promise((r) => setTimeout(r, 2000)); // be polite
}
console.log(JSON.stringify(out));
