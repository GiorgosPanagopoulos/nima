import { createHash } from "node:crypto";

export const CACHE = new URL(".cache/", import.meta.url);
export const cachePath = (url) => new URL(createHash("sha1").update(url).digest("hex").slice(0, 16) + ".jpg", CACHE);
