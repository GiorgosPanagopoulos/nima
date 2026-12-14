const TZ = "Europe/Athens";

const dt = new Intl.DateTimeFormat("el-GR", {
  timeZone: TZ, day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false,
});
const tm = new Intl.DateTimeFormat("el-GR", { timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false });

// Backend stores naive UTC datetimes in some paths; treat missing offset as UTC.
const parse = (s: string) => new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : s + "Z");

export const fmtDateTime = (s: string) => dt.format(parse(s)).replace(",", "");
export const fmtTime = (s: string) => tm.format(parse(s));
export const hoursBetween = (a: string, b: string) => Math.round((parse(b).getTime() - parse(a).getTime()) / 36e5);
export const latest = (xs: string[]) => xs.reduce((m, x) => (parse(x) > parse(m) ? x : m));

export const hostOf = (url: string) => {
  try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return url; }
};
