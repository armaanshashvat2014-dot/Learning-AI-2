const STOP = new Set(["what","why","how","does","do","is","are","the","a","an","of","to","in","on","for","with","me","my","you","can","could","would","please","explain","tell","about","make","makes","way","simple","anyone","understand"]);
const SYNONYMS = new Map([["go","orbit"],["goes","orbit"],["going","orbit"],["around","orbit"],["revolve","orbit"],["revolves","orbit"],["revolving","orbit"],["travel","orbit"],["travels","orbit"]]);

function normalizeQuestion(value) {
  return String(value || "").toLowerCase().normalize("NFKC")
    .replace(/[^\\p{L}\\p{N}]+/gu, " ").trim().replace(/\\s+/g, " ");
}
async function questionKey(question, grade) {
  const bytes = new TextEncoder().encode(normalizeQuestion(question));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  const hash = [...new Uint8Array(digest)].map(x => x.toString(16).padStart(2, "0")).join("");
  return `g${grade}:q:${hash}`;
}
function tokens(value) {
  return [...new Set(normalizeQuestion(value).split(" "))]
    .filter(w => w.length > 2 && !STOP.has(w))
    .map(w => SYNONYMS.get(w) || w);
}
function similarity(a, b) {
  const A = new Set(tokens(a)), B = new Set(tokens(b));
  if (!A.size || !B.size) return 0;
  const n = [...A].filter(x => B.has(x)).length;
  return Math.max(n / new Set([...A, ...B]).size, (n / Math.min(A.size, B.size)) * 0.88);
}
function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "access-control-allow-origin": "*",
      "access-control-allow-methods": "GET,POST,OPTIONS",
      "access-control-allow-headers": "content-type,authorization",
      "cache-control": "no-store"
    }
  });
}
function validGrade(value) {
  const grade = Number(value);
  return Number.isInteger(grade) && grade >= 1 && grade <= 12 ? grade : null;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") {
      return new Response(null, { headers: {
        "access-control-allow-origin": "*",
        "access-control-allow-methods": "GET,POST,OPTIONS",
        "access-control-allow-headers": "content-type,authorization"
      }});
    }

    if (url.pathname === "/" && request.method === "GET") {
      return json({ ok: true, service: "Learning AI shared answer memory", endpoints: ["/health", "/lookup", "/save"] });
    }
    if (url.pathname === "/health" && request.method === "GET") {
      return json({ ok: true, service: "Learning AI shared answer memory", storage: "Cloudflare KV" });
    }

    if (url.pathname === "/lookup" && request.method === "GET") {
      const question = (url.searchParams.get("question") || "").trim().slice(0, 500);
      const grade = validGrade(url.searchParams.get("grade"));
      if (question.length < 5 || !grade) return json({ error: "A question and valid grade are required." }, 400);

      // Exact normalized match first: repeated questions always get their saved answer,
      // even when the AI provider is unavailable.
      const exact = await env.ANSWER_CACHE.get(await questionKey(question, grade), "json");
      if (exact && typeof exact.answer === "string" && exact.answer.length >= 40) {
        return json({ match: true, answer: exact.answer, similarity: 1, exact: true });
      }

      // Keep the existing fuzzy index so close paraphrases can still reuse answers.
      const items = await env.ANSWER_CACHE.get(`g${grade}:index`, "json") || [];
      let best = null;
      for (const item of items) {
        if (!item || typeof item.question !== "string" || typeof item.answer !== "string") continue;
        const score = similarity(question, item.question);
        if (!best || score > best.similarity) best = { answer: item.answer, similarity: score };
      }
      if (best && best.similarity >= 0.78) return json({ match: true, ...best, exact: false });
      return json({ match: false, similarity: best ? best.similarity : 0 });
    }

    if (url.pathname === "/save" && request.method === "POST") {
      const supplied = (request.headers.get("authorization") || "").replace(/^Bearer\\s+/i, "");
      if (!env.CACHE_WRITE_TOKEN || supplied !== env.CACHE_WRITE_TOKEN) return json({ error: "Unauthorized" }, 401);

      let body;
      try { body = await request.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
      const question = String(body.question || "").trim().slice(0, 500);
      const answer = String(body.answer || "").trim();
      const grade = validGrade(body.grade);
      if (question.length < 8 || answer.length < 40 || answer.length > 12000 || !grade) {
        return json({ error: "Invalid question, answer, or grade." }, 400);
      }

      const record = { question, answer, grade, updated_at: new Date().toISOString() };
      const ttl = 31536000;
      await env.ANSWER_CACHE.put(await questionKey(question, grade), JSON.stringify(record), { expirationTtl: ttl });

      const indexKey = `g${grade}:index`;
      const items = await env.ANSWER_CACHE.get(indexKey, "json") || [];
      const existing = items.findIndex(item => similarity(question, item.question) >= 0.92);
      if (existing >= 0) items[existing] = record;
      else items.unshift(record);
      items.splice(250);
      await env.ANSWER_CACHE.put(indexKey, JSON.stringify(items), { expirationTtl: ttl });
      return json({ saved: true, exact: true, total: items.length });
    }

    return json({ error: "Not found" }, 404);
  }
};
