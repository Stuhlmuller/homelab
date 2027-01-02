"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { validate, projection, reconcile, verify } = require("./reconcile");
const catalog = require("./monitors.json");

test("every enabled check is grouped, with AgentBox independently managed", () => {
    const covered = catalog.statusPages.flatMap(page => Object.values(page.groups).flat());
    const enabled = catalog.monitors.filter(m => m.enabled && !m.key.startsWith("agentbox-"));
    assert.deepEqual(covered.sort(), enabled.map(m => m.key).sort());
    const media = catalog.statusPages.find(page => page.slug === "media");
    for (const app of ["bazarr", "radarr", "deluge", "sonarr", "seerr"]) {
        assert.ok(Object.values(media.groups).flat().includes(app + "-workloads"));
    }
});

test("Standard OpenClaw and AgentBox checks remain enabled", () => {
    const active = new Map(catalog.apps.map(app => [app.id, app]).filter(([id]) =>
        ["openclaw", "agentbox-foundation"].includes(id)));
    const monitors = new Map(catalog.monitors.map(monitor => [monitor.key, monitor]));
    for (const [appId, monitorKey] of [
        ["openclaw", "openclaw-workloads"],
        ["agentbox-foundation", "agentbox-foundation-workloads"],
    ]) {
        assert.equal(active.get(appId).lifecycle, "active");
        assert.equal(monitors.get(monitorKey).enabled, true);
        assert.ok(active.get(appId).reason.includes("ready replicas"));
    }
    const automation = catalog.statusPages.find(page => page.slug === "automation");
    assert.ok(Object.values(automation.groups).flat().includes("openclaw-workloads"));
    assert.ok(!Object.values(automation.groups).flat().includes("kagent-workloads"));
    assert.equal(monitors.get("agentbox-foundation-workloads").enabled, true);
    assert.equal(monitors.has("kagent-workloads"), false);
    assert.ok(!catalog.apps.some(app => app.id === "kagent"));
});

test("Radarr probes and its Kuma monitor use the lightweight ping endpoint", () => {
    const radarr = catalog.monitors.find(monitor => monitor.key === "radarr-http");
    const values = fs.readFileSync(path.join(__dirname, "..", "radarr", "values.yaml"), "utf8");
    assert.equal(radarr.enabled, true);
    assert.equal(radarr.target.url, "http://radarr.media.svc:7878/ping");
    assert.equal((values.match(/curl -fsS -o \/dev\/null http:\/\/127\.0\.0\.1:7878\/ping/g) || []).length, 3);
    assert.doesNotMatch(values, /initialize\.json/);
});

test("Renovate stays monitored when its scheduled run is stale", () => {
    assert.equal(catalog.monitors.find(monitor => monitor.key === "renovate-workloads").enabled, true);
});

test("only current workload targets remain in the catalog", () => {
    const openclaw = catalog.monitors.find(m => m.key === "openclaw-workloads");
    assert.deepEqual(openclaw.workloads, [{ kind: "deployment", namespace: "ai", name: "openclaw" }]);
    assert.ok(!JSON.stringify(openclaw).includes("retirement-reader"));
    assert.ok(!catalog.monitors.some(m => /^(cleanuparr-|sure-|fleet-|multica-|media-backup-|descheduler-workloads$)/.test(m.key)));
    assert.ok(!catalog.apps.some(app => ["sure", "fleet", "multica", "media-backup"].includes(app.id)));
    const grouped = catalog.statusPages.flatMap(page => Object.values(page.groups).flat());
    assert.equal(grouped.some(key => /^(sure|fleet)-/.test(key)), false);
    for (const key of ["radarr-workloads", "openclaw-workloads", "agentbox-foundation-workloads", "renovate-workloads"]) {
        assert.ok(grouped.includes(key) || key.startsWith("agentbox-"));
    }
});

test("rejects invalid, duplicate and paused members before writing", () => {
    for (const key of ["missing", "seerr-workloads", "bazarr-workloads"]) {
        const copy = structuredClone(catalog);
        copy.statusPages[0].groups.Extra = [key];
        assert.throws(() => validate(copy), /invalid-page-monitor/);
    }
});

function fixture() {
    const monitors = catalog.monitors.map((m, i) => ({ ...projection(m), id: 200 - i }));
    const groups = new Map();
    const pages = new Map([["agentbox", { title: "AgentBox" }]]);
    return {
        pages, groups, observations: new Map(),
        list: async () => monitors,
        publicGroups: async slug => groups.get(slug),
        async request(event, slug, config, icon, list) {
            switch (event) {
                case "getMonitor": return { monitor: monitors.find(m => m.id === slug) };
                case "getSettings": return { data: { keepDataPeriodDays: 30 } };
                case "addStatusPage":
                    assert.ok(!pages.has(config));
                    pages.set(config, { slug: config, title: slug, icon: "/icon.svg" });
                    return;
                case "getStatusPage": return { config: pages.get(slug) };
                case "saveStatusPage":
                    assert.equal(icon, "/icon.svg");
                    groups.set(slug, structuredClone(list));
                    pages.set(slug, config);
                    return;
                default: assert.fail(event);
            }
        },
    };
}

test("creates pages by native ID, reconciles drift and preserves manual pages", async () => {
    const client = fixture();
    assert.equal((await reconcile(client, catalog)).pagesSaved, catalog.statusPages.length);
    assert.equal((await reconcile(client, catalog)).pagesSaved, 0);
    const first = client.groups.get("media")[0].monitorList[0];
    assert.deepEqual(first, { id: (await client.list()).find(m => m.name.startsWith("seerr ")).id, sendUrl: false });
    first.sendUrl = true;
    assert.equal((await verify(client, catalog)).pages.find(p => p.slug === "media").defined, false);
    assert.equal((await reconcile(client, catalog)).pagesSaved, 1);
    assert.ok((await verify(client, catalog)).pages.every(p => p.defined));
    assert.deepEqual(client.pages.get("agentbox"), { title: "AgentBox" });
});

test("a manual slug collision stops all writes", async () => {
    const client = fixture();
    client.pages.set("operations", { slug: "operations", title: "Operations" });
    client.request = () => assert.fail("unexpected request");
    await assert.rejects(reconcile(client, catalog), /status-page-conflict/);
});

test("retired Langfuse checks stay paused to retain monitor history", () => {
    const app = catalog.apps.find(app => app.id === "langfuse");
    assert.equal(app.lifecycle, "retired");
    assert.deepEqual(app.monitorIds, ["langfuse-workloads", "langfuse-http"]);
    for (const key of app.monitorIds) {
        assert.equal(catalog.monitors.find(m => m.key === key)?.enabled, false);
    }
});
