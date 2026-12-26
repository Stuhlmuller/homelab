"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { validate, projection, reconcile, verify } = require("./reconcile");
const catalog = require("./monitors.json");

test("every enabled check is grouped, with AgentBox independently managed", () => {
    const covered = catalog.statusPages.flatMap(page => Object.values(page.groups).flat());
    const enabled = catalog.monitors.filter(m => m.enabled && !m.key.startsWith("agentbox-"));
    assert.deepEqual(covered.sort(), enabled.map(m => m.key).sort());
    const media = catalog.statusPages.find(page => page.slug === "media");
    for (const app of ["radarr", "deluge", "sonarr", "seerr"]) {
        assert.ok(Object.values(media.groups).flat().includes(app + "-workloads"));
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
