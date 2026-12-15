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
