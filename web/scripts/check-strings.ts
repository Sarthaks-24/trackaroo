// Fails when the English and Hindi tables differ, or when Hindi copy breaks the style rules.
import { en, hi } from "../src/lib/strings.ts";

const slots = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(",");
const problems: string[] = [];
const enKeys = Object.keys(en);
const hiKeys = Object.keys(hi);

for (const k of enKeys) if (!(k in hi)) problems.push(`missing in hi: ${k}`);
for (const k of hiKeys) if (!(k in en)) problems.push(`extra in hi: ${k}`);

for (const k of enKeys) {
  const e = (en as Record<string, string>)[k];
  const h = (hi as Record<string, string>)[k];
  if (h === undefined) continue;
  if (!e.trim() || !h.trim()) problems.push(`empty text: ${k}`);
  if (slots(e) !== slots(h)) problems.push(`slots differ: ${k} (en {${slots(e)}} hi {${slots(h)}})`);
  for (const [lang, text] of [["en", e], ["hi", h]]) {
    if (/[–—]/.test(text)) problems.push(`dash in ${lang}: ${k}`);
    if (/\p{Extended_Pictographic}/u.test(text)) problems.push(`emoji in ${lang}: ${k}`);
    if (/!/.test(text)) problems.push(`exclamation mark in ${lang}: ${k}`);
  }
  if (/[A-Za-z]{2,}/.test(h.replace(/\{\w+\}/g, ""))) problems.push(`Latin words in hi: ${k}`);
}

if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log(`strings ok: ${enKeys.length} keys in en and hi`);
