// Find and cache freely licensed Wikimedia Commons photos for the sample data.
// Usage: node scripts/screenshots/fetch-photos.mjs            (download photos listed in photos.json)
//        node scripts/screenshots/fetch-photos.mjs search "q" | category "Name"  (list candidates)
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { CACHE, cachePath } from "./cache.mjs";

// Wikimedia's robot policy asks for a contact in the User-Agent.
const UA = "NimaReadmeScreenshots/1.0 (https://github.com/GiorgosPanagopoulos/nima)";
const here = (f) => new URL(f, import.meta.url);
const API = "https://commons.wikimedia.org/w/api.php";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function get(url) {
  for (let i = 0; i < 6; i++) {
    const res = await fetch(url, { headers: { "User-Agent": UA } });
    if (res.status !== 429) return res;
    await sleep(15000 * (i + 1));
  }
  throw new Error(`rate limited: ${url}`);
}

const strip = (html = "") => html.replace(/<[^>]*>/g, "").replace(/\s+/g, " ").trim();

async function info(titles) {
  const q = new URLSearchParams({ action: "query", format: "json", titles: titles.join("|"), prop: "imageinfo", iiprop: "url|extmetadata", iiurlwidth: "1280" });
  const d = await (await get(`${API}?${q}`)).json();
  return Object.values(d.query.pages).map((p) => {
    const ii = p.imageinfo[0], m = ii.extmetadata;
    return {
      title: p.title,
      // thumb.wikimedia.org and upload.wikimedia.org serve the same paths
      url: (ii.thumburl ?? ii.url).replace("https://thumb.wikimedia.org/", "https://upload.wikimedia.org/").split("?")[0],
      page: ii.descriptionurl,
      license: m.LicenseShortName?.value ?? "",
      artist: strip(m.Artist?.value) || "unknown",
    };
  });
}

if (process.argv[2] === "category") {
  const q = new URLSearchParams({ action: "query", format: "json", list: "categorymembers", cmtitle: `Category:${process.argv[3]}`, cmtype: "file", cmlimit: "12" });
  const d = await (await get(`${API}?${q}`)).json();
  for (const r of await info(d.query.categorymembers.map((s) => s.title))) console.log(`${r.license}\t${r.title}`);
} else if (process.argv[2] === "search") {
  const q = new URLSearchParams({ action: "query", format: "json", list: "search", srsearch: `${process.argv[3]} filetype:bitmap`, srnamespace: "6", srlimit: "10" });
  const d = await (await get(`${API}?${q}`)).json();
  if (!d.query) throw new Error(JSON.stringify(d.error ?? d));
  for (const r of await info(d.query.search.map((s) => s.title))) console.log(`${r.license}\t${r.title}`);
} else {
  const file = here("photos.json");
  const photos = JSON.parse(readFileSync(file, "utf8"));
  const meta = new Map((await info(photos.map((p) => p.title))).map((r) => [r.title, r]));
  mkdirSync(CACHE, { recursive: true });
  for (const p of photos) {
    const m = meta.get(p.title);
    if (!m) throw new Error(`not on Commons: ${p.title}`);
    Object.assign(p, m);
    writeFileSync(file, JSON.stringify(photos, null, 1) + "\n");
    const out = cachePath(p.url);
    if (existsSync(out)) continue;
    const res = await get(p.url);
    if (!res.ok) throw new Error(`${res.status} ${p.url}`);
    writeFileSync(out, Buffer.from(await res.arrayBuffer()));
    console.log("cached", p.key);
    await sleep(5000);
  }
}
