/**
 * FX Music Player — private Telegram gateway for the PythonAnywhere backend.
 * Production build source: main (entry-point update after branch alignment, 2026-12-15).
 * Deploy as a NEW Cloudflare Worker. Do not replace fxmusicstreamtest.
 *
 * Worker secrets:
 *   BOT_TOKEN                 Telegram bot token (matches Python private_config.py)
 *   TELEGRAM_BOT_TOKEN        Accepted as a backward-compatible alias
 *   TELEGRAM_GATEWAY_SECRET   long random shared secret used by PythonAnywhere
 */

const API_METHODS = new Set([
  "getFile",
  "getWebhookInfo",
  "setWebhook",
  "sendMessage",
  "answerCallbackQuery",
]);
const API_HTTP_METHODS = new Set(["GET", "POST"]);
const FILE_METHODS = new Set(["GET", "HEAD"]);
const MAX_FILE_PATH_LENGTH = 1024;

// Keep the long-standing Python setting name as the canonical Cloudflare name.
// Accept TELEGRAM_BOT_TOKEN too, so older Worker deployments remain compatible.
function getBotToken(env) {
  const botToken = typeof env.BOT_TOKEN === "string" ? env.BOT_TOKEN.trim() : "";
  const telegramBotToken = typeof env.TELEGRAM_BOT_TOKEN === "string"
    ? env.TELEGRAM_BOT_TOKEN.trim()
    : "";
  return botToken || telegramBotToken;
}

function json(data, status = 200, extra = {}) {
  const headers = new Headers({
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    ...extra,
  });
  return new Response(JSON.stringify(data), { status, headers });
}

function equalSecret(a, b) {
  if (typeof a !== "string" || typeof b !== "string" || !a || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function authorized(request, env) {
  const expected = env.TELEGRAM_GATEWAY_SECRET;
  const supplied = request.headers.get("Authorization") || "";
  return Boolean(expected && equalSecret(supplied, `Bearer ${expected}`));
}

function validFilePath(path) {
  if (typeof path !== "string" || !path || path.length > MAX_FILE_PATH_LENGTH) return false;
  if (path.startsWith("/") || path.includes("\\") || path.includes("\0")) return false;
  return path.split("/").every((part) => part && part !== "." && part !== "..");
}

function copyFileHeaders(upstream) {
  const headers = new Headers();
  for (const name of [
    "Accept-Ranges", "Content-Length", "Content-Range", "Content-Type",
    "Content-Encoding", "ETag", "Last-Modified", "Retry-After",
  ]) {
    const value = upstream.headers.get(name);
    if (value) headers.set(name, value);
  }
  headers.set("Accept-Ranges", headers.get("Accept-Ranges") || "bytes");
  headers.set("Cache-Control", "private, no-store");
  headers.set("X-Content-Type-Options", "nosniff");
  return headers;
}

async function proxyBotApi(request, env, method) {
  if (!API_METHODS.has(method)) return json({ ok: false, error: "Method not allowed" }, 404);
  if (!API_HTTP_METHODS.has(request.method)) return json({ ok: false, error: "HTTP method not allowed" }, 405);
  if (method === "setWebhook" && request.method !== "POST") {
    return json({ ok: false, error: "setWebhook requires POST" }, 405);
  }

  const incoming = new URL(request.url);
  const target = new URL(`https://api.telegram.org/bot${getBotToken(env)}/${method}`);
  if (request.method === "GET") target.search = incoming.search;

  const headers = new Headers({ Accept: "application/json" });
  let body;
  if (request.method === "POST") {
    const contentType = request.headers.get("Content-Type") || "application/json";
    if (!contentType.toLowerCase().includes("application/json")) {
      return json({ ok: false, error: "Only JSON POST bodies are accepted" }, 415);
    }
    body = await request.text();
    if (body.length > 256 * 1024) return json({ ok: false, error: "Request body too large" }, 413);
    headers.set("Content-Type", "application/json");
  }

  try {
    const upstream = await fetch(target.toString(), {
      method: request.method,
      headers,
      body,
      redirect: "error",
    });
    const responseHeaders = new Headers({
      "Content-Type": upstream.headers.get("Content-Type") || "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
    });
    const retryAfter = upstream.headers.get("Retry-After");
    if (retryAfter) responseHeaders.set("Retry-After", retryAfter);
    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: responseHeaders,
    });
  } catch (_error) {
    return json({ ok: false, error: "Telegram API connection failed" }, 502);
  }
}

async function proxyFile(request, env, encodedPath) {
  if (!FILE_METHODS.has(request.method)) return json({ error: "HTTP method not allowed" }, 405);
  let filePath;
  try {
    filePath = encodedPath.split("/").map((part) => decodeURIComponent(part)).join("/");
  } catch (_error) {
    return json({ error: "Invalid file path" }, 400);
  }
  if (!validFilePath(filePath)) return json({ error: "Invalid file path" }, 400);

  const safePath = filePath.split("/").map(encodeURIComponent).join("/");
  const target = `https://api.telegram.org/file/bot${getBotToken(env)}/${safePath}`;
  const headers = new Headers({ Accept: "*/*" });
  for (const name of ["Range", "If-Range"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  try {
    const upstream = await fetch(target, {
      method: request.method,
      headers,
      redirect: "follow",
    });
    if (![200, 206, 416].includes(upstream.status)) {
      const retryAfter = upstream.headers.get("Retry-After");
      const extra = retryAfter ? { "Retry-After": retryAfter } : {};
      if (upstream.body) await upstream.body.cancel();
      return json({ error: "Telegram file is temporarily unavailable", telegram_status: upstream.status },
        upstream.status === 429 || upstream.status >= 500 ? 503 : 502, extra);
    }
    return new Response(request.method === "HEAD" ? null : upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: copyFileHeaders(upstream),
    });
  } catch (_error) {
    return json({ error: "Telegram file connection failed" }, 502);
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/health" && request.method === "GET") {
      return json({ status: "ok", service: "fxmusic-telegram-gateway" });
    }
    if (!getBotToken(env) || !env.TELEGRAM_GATEWAY_SECRET) {
      return json({ error: "Gateway is not configured" }, 503);
    }
    if (!authorized(request, env)) return json({ error: "Unauthorized" }, 401);

    const apiMatch = url.pathname.match(/^\/api\/([A-Za-z][A-Za-z0-9_]*)$/);
    if (apiMatch) return proxyBotApi(request, env, apiMatch[1]);

    const fileMatch = url.pathname.match(/^\/file\/(.+)$/);
    if (fileMatch) return proxyFile(request, env, fileMatch[1]);

    return json({ error: "Not found" }, 404);
  },
};
