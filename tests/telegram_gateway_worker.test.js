import test from "node:test";
import assert from "node:assert/strict";

import worker from "../cloudflare/fxmusic-telegram-gateway.js";

async function callGetFile(env) {
  const originalFetch = globalThis.fetch;
  let upstreamUrl = null;
  let upstreamCalls = 0;

  globalThis.fetch = async (input) => {
    upstreamCalls += 1;
    upstreamUrl = String(input);
    return new Response(JSON.stringify({
      ok: false,
      error_code: 400,
      description: "Bad Request: file_id is required",
    }), {
      status: 400,
      headers: { "Content-Type": "application/json" },
    });
  };

  try {
    const request = new Request("https://gateway.example/api/getFile", {
      method: "GET",
      headers: { Authorization: "Bearer test-gateway-secret" },
    });
    const response = await worker.fetch(request, env);
    return { response, upstreamUrl, upstreamCalls };
  } finally {
    globalThis.fetch = originalFetch;
  }
}

test("Worker accepts the existing BOT_TOKEN setting name", async () => {
  const { response, upstreamUrl, upstreamCalls } = await callGetFile({
    BOT_TOKEN: "test-bot-token",
    TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
  });

  assert.equal(response.status, 400);
  assert.equal(upstreamCalls, 1);
  assert.equal(upstreamUrl, "https://api.telegram.org/bottest-bot-token/getFile");
  const payload = await response.json();
  assert.equal(payload.description, "Bad Request: file_id is required");
});

test("Worker continues to accept TELEGRAM_BOT_TOKEN as a compatibility alias", async () => {
  const { response, upstreamUrl, upstreamCalls } = await callGetFile({
    TELEGRAM_BOT_TOKEN: "test-telegram-bot-token",
    TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
  });

  assert.equal(response.status, 400);
  assert.equal(upstreamCalls, 1);
  assert.equal(upstreamUrl, "https://api.telegram.org/bottest-telegram-bot-token/getFile");
});

test("Worker prefers BOT_TOKEN when both names are present", async () => {
  const { response, upstreamUrl } = await callGetFile({
    BOT_TOKEN: "preferred-bot-token",
    TELEGRAM_BOT_TOKEN: "legacy-alias-token",
    TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
  });

  assert.equal(response.status, 400);
  assert.equal(upstreamUrl, "https://api.telegram.org/botpreferred-bot-token/getFile");
});

test("Worker reports missing bot token without making an upstream request", async () => {
  const originalFetch = globalThis.fetch;
  let upstreamCalls = 0;
  globalThis.fetch = async () => {
    upstreamCalls += 1;
    throw new Error("Unexpected upstream request");
  };

  try {
    const request = new Request("https://gateway.example/api/getFile", {
      headers: { Authorization: "Bearer test-gateway-secret" },
    });
    const response = await worker.fetch(request, {
      TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
    });
    assert.equal(response.status, 503);
    assert.deepEqual(await response.json(), { error: "Gateway is not configured" });
    assert.equal(upstreamCalls, 0);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Worker proxies authenticated read-only getWebhookInfo diagnostics", async () => {
  const originalFetch = globalThis.fetch;
  let upstreamUrl = null;
  let upstreamCalls = 0;
  globalThis.fetch = async (input) => {
    upstreamCalls += 1;
    upstreamUrl = String(input);
    return new Response(JSON.stringify({
      ok: true,
      result: {
        url: "https://example.test/tg_webhook",
        pending_update_count: 2,
      },
    }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };

  try {
    const request = new Request("https://gateway.example/api/getWebhookInfo", {
      headers: { Authorization: "Bearer test-gateway-secret" },
    });
    const response = await worker.fetch(request, {
      BOT_TOKEN: "test-bot-token",
      TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
    });
    assert.equal(response.status, 200);
    assert.equal(upstreamCalls, 1);
    assert.equal(upstreamUrl, "https://api.telegram.org/bottest-bot-token/getWebhookInfo");
    const payload = await response.json();
    assert.equal(payload.ok, true);
    assert.equal(payload.result.pending_update_count, 2);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Worker rejects getWebhookInfo without the gateway authorization", async () => {
  const originalFetch = globalThis.fetch;
  let upstreamCalls = 0;
  globalThis.fetch = async () => {
    upstreamCalls += 1;
    return new Response("{}", { status: 200 });
  };

  try {
    const request = new Request("https://gateway.example/api/getWebhookInfo");
    const response = await worker.fetch(request, {
      BOT_TOKEN: "test-bot-token",
      TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
    });
    assert.equal(response.status, 401);
    assert.equal(upstreamCalls, 0);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Wrangler enables fetch_redirect_error for the configured compatibility date", async () => {
  const { readFileSync } = await import("node:fs");
  const config = readFileSync(new URL("../wrangler.toml", import.meta.url), "utf8");
  assert.match(config, /^compatibility_date\s*=\s*"2026-12-14"$/m);
  assert.match(config, /^compatibility_flags\s*=\s*\["fetch_redirect_error"\]$/m);
});


test("Worker proxies authenticated POST setWebhook configuration", async () => {
  const originalFetch = globalThis.fetch;
  let upstreamUrl = null;
  let upstreamMethod = null;
  let upstreamPayload = null;
  let upstreamCalls = 0;
  globalThis.fetch = async (input, init = {}) => {
    upstreamCalls += 1;
    upstreamUrl = String(input);
    upstreamMethod = init.method;
    upstreamPayload = JSON.parse(init.body);
    return new Response(JSON.stringify({
      ok: true,
      result: true,
      description: "Webhook was set",
    }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };

  const payload = {
    url: "https://example.test/tg_webhook",
    secret_token: "test-webhook-secret",
    allowed_updates: ["message", "callback_query"],
  };

  try {
    const request = new Request("https://gateway.example/api/setWebhook", {
      method: "POST",
      headers: {
        Authorization: "Bearer test-gateway-secret",
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });
    const response = await worker.fetch(request, {
      BOT_TOKEN: "test-bot-token",
      TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
    });
    assert.equal(response.status, 200);
    assert.equal(upstreamCalls, 1);
    assert.equal(upstreamUrl, "https://api.telegram.org/bottest-bot-token/setWebhook");
    assert.equal(upstreamMethod, "POST");
    assert.deepEqual(upstreamPayload, payload);
    assert.equal((await response.json()).ok, true);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Worker requires POST for setWebhook", async () => {
  const originalFetch = globalThis.fetch;
  let upstreamCalls = 0;
  globalThis.fetch = async () => {
    upstreamCalls += 1;
    return new Response("{}", { status: 200 });
  };

  try {
    const request = new Request("https://gateway.example/api/setWebhook", {
      method: "GET",
      headers: { Authorization: "Bearer test-gateway-secret" },
    });
    const response = await worker.fetch(request, {
      BOT_TOKEN: "test-bot-token",
      TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
    });
    assert.equal(response.status, 405);
    assert.deepEqual(await response.json(), {
      ok: false,
      error: "setWebhook requires POST",
    });
    assert.equal(upstreamCalls, 0);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Worker protects setWebhook with gateway authorization", async () => {
  const originalFetch = globalThis.fetch;
  let upstreamCalls = 0;
  globalThis.fetch = async () => {
    upstreamCalls += 1;
    return new Response("{}", { status: 200 });
  };

  try {
    const request = new Request("https://gateway.example/api/setWebhook", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: "https://example.test/tg_webhook" }),
    });
    const response = await worker.fetch(request, {
      BOT_TOKEN: "test-bot-token",
      TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
    });
    assert.equal(response.status, 401);
    assert.deepEqual(await response.json(), { error: "Unauthorized" });
    assert.equal(upstreamCalls, 0);
  } finally {
    globalThis.fetch = originalFetch;
  }
});


function hexFromBytes(bytes) {
  return Array.from(bytes, (value) => value.toString(16).padStart(2, "0")).join("");
}

async function signedStreamUrl(payload, secret = "test-gateway-secret") {
  const payloadPart = Buffer.from(JSON.stringify(payload), "utf8").toString("base64url");
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const signature = hexFromBytes(new Uint8Array(await crypto.subtle.sign(
    "HMAC", key, new TextEncoder().encode(payloadPart),
  )));
  return `https://gateway.example/stream/${payload.mid}?p=${payloadPart}&s=${signature}`;
}

function validStreamClaims(overrides = {}) {
  return {
    v: 1,
    mid: 1475,
    uid: "123456789",
    fid: "telegram-file-id",
    fp: "music/file.mp3",
    typ: "tg_audio",
    exp: Math.floor(Date.now() / 1000) + 3600,
    ...overrides,
  };
}

test("Worker streams signed media directly and preserves byte ranges", async () => {
  const originalFetch = globalThis.fetch;
  let upstreamUrl = "";
  let upstreamRange = "";
  globalThis.fetch = async (input, init = {}) => {
    upstreamUrl = String(input);
    upstreamRange = new Headers(init.headers).get("Range") || "";
    return new Response(new Uint8Array([1, 2, 3, 4]), {
      status: 206,
      headers: {
        "Content-Type": "audio/mpeg",
        "Content-Length": "4",
        "Content-Range": "bytes 0-3/100",
        "Accept-Ranges": "bytes",
      },
    });
  };

  try {
    const url = await signedStreamUrl(validStreamClaims());
    const request = new Request(url, { headers: { Range: "bytes=0-3" } });
    const response = await worker.fetch(request, {
      BOT_TOKEN: "test-bot-token",
      TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
    });
    assert.equal(response.status, 206);
    assert.equal(response.headers.get("Content-Type"), "audio/mpeg");
    assert.equal(response.headers.get("Content-Range"), "bytes 0-3/100");
    assert.equal(response.headers.get("Accept-Ranges"), "bytes");
    assert.equal(response.headers.get("Cache-Control"), "private, no-store");
    assert.equal(response.headers.get("Timing-Allow-Origin"), "*");
    assert.equal(response.headers.get("Access-Control-Allow-Origin"), "*");
    assert.match(response.headers.get("Access-Control-Expose-Headers") || "", /Server-Timing/i);
    assert.match(response.headers.get("Server-Timing") || "", /^telegram;dur=\d+(?:\.\d+)?$/);
    assert.equal(upstreamUrl, "https://api.telegram.org/file/bottest-bot-token/music/file.mp3");
    assert.equal(upstreamRange, "bytes=0-3");
    assert.deepEqual(Array.from(new Uint8Array(await response.arrayBuffer())), [1, 2, 3, 4]);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Worker allows CORS preflight for signed stream range probes", async () => {
  const url = await signedStreamUrl(validStreamClaims());
  const response = await worker.fetch(new Request(url, {
    method: "OPTIONS",
    headers: {
      "Origin": "https://player.example",
      "Access-Control-Request-Method": "GET",
      "Access-Control-Request-Headers": "range",
    },
  }), {
    BOT_TOKEN: "test-bot-token",
    TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
  });

  assert.equal(response.status, 204);
  assert.equal(response.headers.get("Access-Control-Allow-Origin"), "*");
  assert.match(response.headers.get("Access-Control-Allow-Methods") || "", /GET/);
  assert.match(response.headers.get("Access-Control-Allow-Headers") || "", /Range/i);
  assert.match(response.headers.get("Access-Control-Allow-Headers") || "", /If-Range/i);
});

test("Worker rejects an invalid signed media URL without contacting Telegram", async () => {
  const originalFetch = globalThis.fetch;
  let upstreamCalls = 0;
  globalThis.fetch = async () => {
    upstreamCalls += 1;
    return new Response("unexpected", { status: 200 });
  };

  try {
    const url = await signedStreamUrl(validStreamClaims());
    const tampered = url.replace(/s=[^&]+$/, "s=" + "0".repeat(64));
    const response = await worker.fetch(new Request(tampered), {
      BOT_TOKEN: "test-bot-token",
      TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
    });
    assert.equal(response.status, 403);
    assert.equal(upstreamCalls, 0);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Worker refreshes a stale Telegram file path and retries the byte-range request", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    const target = String(input);
    calls.push({ target, method: init.method, range: new Headers(init.headers).get("Range") });
    if (target.endsWith("/old/file.mp3")) {
      return new Response("not found", { status: 404 });
    }
    if (target === "https://api.telegram.org/bottest-bot-token/getFile?file_id=telegram-file-id") {
      return new Response(JSON.stringify({
        ok: true, result: { file_path: "new/file.mp3" },
      }), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    if (target.endsWith("/new/file.mp3")) {
      return new Response(new Uint8Array([7, 8]), {
        status: 206,
        headers: {
          "Content-Type": "audio/mpeg",
          "Content-Length": "2",
          "Content-Range": "bytes 0-1/20",
          "Accept-Ranges": "bytes",
        },
      });
    }
    throw new Error("Unexpected upstream URL");
  };

  try {
    const url = await signedStreamUrl(validStreamClaims({ fp: "old/file.mp3" }));
    const response = await worker.fetch(new Request(url, {
      headers: { Range: "bytes=0-1" },
    }), {
      BOT_TOKEN: "test-bot-token",
      TELEGRAM_GATEWAY_SECRET: "test-gateway-secret",
    });
    assert.equal(response.status, 206);
    assert.deepEqual(calls.map((item) => item.target), [
      "https://api.telegram.org/file/bottest-bot-token/old/file.mp3",
      "https://api.telegram.org/bottest-bot-token/getFile?file_id=telegram-file-id",
      "https://api.telegram.org/file/bottest-bot-token/new/file.mp3",
    ]);
    assert.ok(calls.every((item) => item.range === "bytes=0-1" || item.range === null));
  } finally {
    globalThis.fetch = originalFetch;
  }
});
