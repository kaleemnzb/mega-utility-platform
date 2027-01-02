// Local-only query helpers. Native scripts are preserved (NFC, not accent stripping).
export const normalize = value => String(value || "").normalize("NFC").toLocaleLowerCase().trim().replace(/\s+/g, " ");
const aliases = new Map(Object.entries({
  aadikaal: "आदिकाल", adikal: "आदिकाल", "adi kaal": "आदिकाल", adikaal: "आदिकाल",
  bhaktikaal: "भक्तिकाल", bhaktikal: "भक्तिकाल", "bhakti kaal": "भक्तिकाल",
  ritikaal: "रीतिकाल", reetikal: "रीतिकाल", "riti kaal": "रीतिकाल",
  "hindi sahitya": "Hindi Sahitya", "hindi literature": "Hindi Sahitya",
  "deputy education officer": "DyEO", "deputy educational officer": "DyEO",
  "telangana studies": "Telangana History Geography",
  "combine pdf": "PDF Merger", "join pdf": "PDF Merger",
  "split pdf": "PDF Splitter", "passport photos": "Passport Photo",
  "qr maker": "QR Code Generator", "loan emi": "EMI Calculator",
  "purna sankhyalu": "పూర్ణ సంఖ్యలు", "purna sankhyalu telugu": "పూర్ణ సంఖ్యలు"
}));
export function aliasFor(query) {
  return aliases.get(normalize(query)) || "";
}
function tokens(value) {
  return normalize(value).match(/[\p{L}\p{M}\p{N}]+/gu) || [];
}
// Bounded, conservative spelling hints on Latin words; no invented
// translations or blanket fuzzy merging of distinct academic concepts.
function distance(a, b) {
  if (Math.abs(a.length - b.length) > 2) return 3;
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i]);
  for (let j = 0; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
    d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + Number(a[i - 1] !== b[j - 1]));
    if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
      d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
    }
  }
  return d[a.length][b.length];
}
export function suggestions(query, titles, limit = 6) {
  const q = normalize(query);
  if (q.length < 2) return [];
  const words = tokens(q), expanded = normalize(aliasFor(q) || q);
  if (!words.length) return [];
  const scored = [];
  for (const t of titles) {
    const title = normalize(t.title), all = normalize([t.title, t.programme, t.subject].join(" "));
    const w = tokens(all);
    let score = title === q ? 0 : title.startsWith(q) ? 1 : title.includes(q) ? 2
      : title.includes(expanded) ? 3 : words.every(x => w.some(y => y.startsWith(x))) ? 4 : 99;
    if (score === 99 && words.length <= 4 && words.every(x => /^[a-z0-9]+$/.test(x))) {
      let errors = 0, valid = true;
      for (const x of words) {
        if (w.some(y => y.startsWith(x))) continue;
        const best = Math.min(3, ...w.filter(y => /^[a-z]+$/.test(y) && x.length >= 4)
          .map(y => distance(x, y)));
        if (best > (x.length >= 7 ? 2 : 1)) { valid = false; break; }
        errors += best;
      }
      if (valid && errors <= 2) score = 5 + errors;
    }
    if (score < 99) scored.push({ t, score });
  }
  return scored.sort((a, b) => a.score - b.score || a.t.title.length - b.t.title.length)
    .slice(0, limit).map(x => x.t);
}
export function safeUrl(value, allowed, origin) {
  if (typeof value !== "string" || !value.startsWith("/") || value.startsWith("//")) return null;
  try {
    const u = new URL(value, origin);
    if (u.origin !== origin || u.search || !allowed.has(u.pathname)) return null;
    return u.pathname + u.hash;
  } catch { return null; }
}
