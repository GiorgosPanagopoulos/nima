// README screenshots from sample data: dev server + mocked API + cached Commons photos.
// Usage: npm run screenshots
import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { createServer } from "vite";
import { cachePath } from "./cache.mjs";
import * as mock from "./mock.mjs";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright"); // npm i -D playwright, if not installed globally
const root = fileURLToPath(new URL("../..", import.meta.url));
const OUT = fileURLToPath(new URL("../../../docs/screenshots/", import.meta.url));

function api(path, method) {
  const p = path.replace(/^\/api\/v1/, "").split("?")[0];
  if (p === "/config") return mock.config;
  if (p === "/auth/me") return mock.me;
  if (p === "/topics") return mock.topics;
  if (p === "/sources") return mock.sources;
  if (p === "/preferences") return mock.preferences;
  if (p === "/follows") return mock.follows;
  if (p === "/briefings") return mock.briefings;
  if (p.startsWith("/briefings/")) return mock.briefing;
  if (p === "/push/key") return { public_key: "" };
  throw new Error(`no mock for ${method} ${p}`);
}

const server = await createServer({ root, logLevel: "error", server: { port: 5199, strictPort: true } });
await server.listen();
const BASE = "http://localhost:5199";
const browser = await chromium.launch();

async function shoot(name, { path, theme = "dark", mobile = false, scrollTo, offset = 0 }) {
  const ctx = await browser.newContext({
    viewport: mobile ? { width: 390, height: 844 } : { width: 1440, height: 900 },
    deviceScaleFactor: mobile ? 2 : 1,
    isMobile: mobile,
    hasTouch: mobile,
    reducedMotion: "reduce",
    serviceWorkers: "block",
    locale: "el-GR",
    timezoneId: "Europe/Athens",
  });
  await ctx.addInitScript((t) => {
    localStorage.setItem("nima.theme", t);
    localStorage.setItem("nima.welcomed", "1");
  }, theme);
  await ctx.route("**/*", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    if (url.origin === BASE && url.pathname.startsWith("/api/")) {
      return route.fulfill({ json: api(url.pathname + url.search, req.method()) });
    }
    if (url.origin === BASE) return route.fallback();
    if (url.hostname === "upload.wikimedia.org") {
      const f = cachePath(url.origin + url.pathname);
      if (existsSync(f)) return route.fulfill({ body: readFileSync(f), contentType: "image/jpeg" });
    }
    return route.abort(); // nothing else leaves the machine
  });

  const page = await ctx.newPage();
  page.on("pageerror", (e) => console.error(name, e.message));
  await page.goto(BASE + path, { waitUntil: "networkidle" });
  if (scrollTo) {
    await page.evaluate(([id, dy]) => {
      document.getElementById(id)?.scrollIntoView({ block: "start" });
      window.scrollBy(0, dy);
    }, [scrollTo, offset]);
  }
  await page.waitForLoadState("networkidle");
  await page.waitForFunction(() =>
    [...document.images].filter((i) => { const r = i.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight; }).every((i) => i.complete),
  );
  await page.waitForTimeout(300);

  // Every visible story image must be a real photo, not the placeholder or a broken image
  const check = await page.evaluate(() => {
    const visible = (el) => { const r = el.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight && r.width > 0; };
    const imgs = [...document.querySelectorAll("main img")].filter(visible);
    return {
      photos: imgs.filter((i) => i.naturalWidth > 0).length,
      broken: imgs.filter((i) => i.naturalWidth === 0).map((i) => i.src),
      placeholders: [...document.querySelectorAll("main [aria-hidden].bg-gradient-to-br")].filter(visible).length,
    };
  });
  console.log(`${name}: ${check.photos} photos, ${check.placeholders} placeholders, ${check.broken.length} broken`);
  if (check.broken.length) console.log("  broken:", check.broken);

  await page.screenshot({ path: OUT + name });
  await ctx.close();
}

const B = `/briefings/${mock.briefing.id}`;
try {
  await shoot("home.png", { path: "/briefings" });
  await shoot("light-home.png", { path: "/briefings", theme: "light" });
  await shoot("mobile-home.png", { path: "/briefings", mobile: true });
  await shoot("briefing.png", { path: B });
  await shoot("event.png", { path: B, scrollTo: "sec-greek-turkish", offset: -24 });
  await shoot("mosaic.png", { path: B, scrollTo: "sec-general", offset: -24 });
  await shoot("topics.png", { path: "/settings/topics" });
  await shoot("following.png", { path: "/following" });
  await shoot("account.png", { path: "/settings/account" });
  await shoot("notifications.png", { path: "/settings/notifications" });
  await shoot("light.png", { path: B, theme: "light" });
  await shoot("light-event.png", { path: B, theme: "light", scrollTo: "sec-greek-turkish", offset: -24 });
  await shoot("mobile-briefing.png", { path: B, mobile: true });
  await shoot("mobile-event.png", { path: B, mobile: true, scrollTo: "ev-1-0", offset: -72 });
  await shoot("mobile-following.png", { path: "/following", mobile: true });
  await shoot("mobile-light.png", { path: B, mobile: true, theme: "light", scrollTo: "sec-general", offset: -72 });
} finally {
  await browser.close();
  await server.close();
}
