const { createServer } = require("node:http");
const { readFileSync } = require("node:fs");
const { randomBytes } = require("node:crypto");
const { createRequire } = require("node:module");
const { encode, decode } = require("next-auth/jwt");
const auth = createRequire(require.resolve("next-auth"));
const { Issuer, generators } = auth("openid-client");
const cookie = auth("cookie");
const { catalog, dashboard, visibleStatus } = require("./catalog.cjs");
const { compass } = require("./access.json");

const origin = "https://compass.stinkyboi.com";
const callback = "/api/auth/callback/homepage-oidc";
const issuer = "https://id.stinkyboi.com";
const name = "__Host-compass";
const secret = randomBytes(32);
const lifetime = 300;

async function session(res, token) {
  const value = token ? await encode({ token, secret, maxAge: lifetime }) : "";
  res.setHeader("Set-Cookie", cookie.serialize(name, value, {
    path: "/", httpOnly: true, secure: true, sameSite: "lax", maxAge: token ? lifetime : 0,
  }));
}

function redirect(res, location) {
  res.writeHead(303, { location }).end();
}

async function login(client, res) {
  const state = generators.state();
  const nonce = generators.nonce();
  const code_verifier = generators.codeVerifier();
  await session(res, { state, nonce, code_verifier });
  redirect(res, client.authorizationUrl({
    scope: "openid client_groups", state, nonce,
    code_challenge: generators.codeChallenge(code_verifier), code_challenge_method: "S256",
  }));
}

async function finish(client, res, url, flow) {
  if (!flow?.state || !flow.nonce || !flow.code_verifier) return res.writeHead(403).end();
  const { state, nonce, code_verifier } = flow;
  const tokens = await client.callback(origin + callback, client.callbackParams(url.href),
    { state, nonce, code_verifier, response_type: "code" });
  const groups = tokens.claims().client_groups;
  if (!Array.isArray(groups) || !groups.some(group => compass.includes(group))) {
    return res.writeHead(403).end();
  }
  await session(res, { groups });
  redirect(res, "/");
}

function backend(path) {
  return fetch("http://127.0.0.1:3001" + path, {
    redirect: "error", signal: AbortSignal.timeout(10000),
  });
}

// Concurrent status dots share discovery only while the request is in flight.
let discovery;
function discover() {
  discovery ??= backend("/api/services").then(response => {
    if (!response.ok) throw Error("Discovery unavailable");
    return response.json();
  }).finally(() => { discovery = undefined; });
  return discovery;
}

// Only forward known read-only endpoints, without browser headers, cookies or query parameters.
async function serve(res, path, groups) {
  const asset = /^\/(?:_next\/static\/|images\/|locales\/)[\w./-]+$/.test(path) ||
    /^\/(?:favicon-\d+x\d+\.png|homepage\.ico|apple-touch-icon\.png|safari-pinned-tab\.svg|site\.webmanifest)$/.test(path);
  const api = ["/api/auth/session", "/api/validate", "/api/services", "/api/bookmarks", "/api/widgets", "/api/hash", "/api/healthcheck",
    "/api/config/custom.css", "/api/config/custom.js"];
  if (!asset && path !== "/" && !api.includes(path)) {
    if (!/^\/api\/kubernetes\/status\/[a-z0-9-]+\/[a-z0-9.-]+$/.test(path) ||
        !visibleStatus(path, await discover(), groups)) return res.writeHead(404).end();
  }
  const upstream = await backend(path);
  if (!upstream.ok) return res.writeHead(upstream.status).end();
  res.setHeader("Content-Type", upstream.headers.get("content-type") || "application/octet-stream");
  if (path === "/") return res.end(dashboard(await upstream.text(), groups));
  if (path === "/api/services") return res.end(JSON.stringify(catalog(await upstream.json(), groups)));
  res.end(Buffer.from(await upstream.arrayBuffer()));
}

function gateway(client) {
  return createServer(async (req, res) => {
    res.setHeader("Cache-Control", "private, no-store");
    res.setHeader("Referrer-Policy", "no-referrer");
    try {
      if (req.method !== "GET" && req.method !== "HEAD") return res.writeHead(405).end();
      const url = new URL(req.url, origin);
      if (url.origin !== origin || req.headers.host !== "compass.stinkyboi.com") return res.writeHead(400).end();
      const path = url.pathname;
      if (path === "/api/healthcheck") return await serve(res, path);
      const token = cookie.parse(req.headers.cookie || "")[name];
      const current = token && await decode({ secret, token }).catch(() => null);
      if (path === callback) return await finish(client, res, url, current);
      if (path === "/logout") {
        await session(res, null);
        return res.end("Signed out of Compass");
      }
      if (!current?.groups) {
        if (path === "/") return await login(client, res);
        return res.writeHead(401).end();
      }
      await serve(res, path, current.groups);
    } catch (error) {
      console.error("Compass request failed", error.name);
      res.writeHead(502).end("Compass request failed. Return to the dashboard to retry.");
    }
  });
}

if (require.main === module) {
  Issuer.discover(issuer).then(provider => {
    if (provider.issuer !== issuer) throw Error("Unexpected Pocket ID issuer");
    const client = new provider.Client({
      client_id: "homelab-compass",
      client_secret: readFileSync("/run/identity/password", "utf8"),
      redirect_uris: [origin + callback], response_types: ["code"],
      id_token_signed_response_alg: "RS256",
    });
    gateway(client).listen(3000, "0.0.0.0");
  });
}
module.exports = { gateway };
