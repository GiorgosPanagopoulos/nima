// Debug mode shows technical details (pipeline stages, raw errors). Turn on with ?debug=1, off with ?debug=0.
const KEY = "nima.debug";

export function isDebug(): boolean {
  try {
    const q = new URLSearchParams(window.location.search).get("debug");
    if (q === "1") localStorage.setItem(KEY, "1");
    if (q === "0") localStorage.removeItem(KEY);
    return localStorage.getItem(KEY) === "1";
  } catch {
    return false;
  }
}
