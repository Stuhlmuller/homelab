const assert = require("node:assert/strict");
const test = require("node:test");
const { catalog, dashboard, visibleStatus } = require("./catalog.cjs");

const apps = ["gym", "map", "home", "radarr", "seerr", "grafana", "unknown", "seerr.stinkyboi.com.other"];
const services = apps.map(app => ({ app, namespace: "test", href: `https://${app}.stinkyboi.com` }));
const sections = [{ name: "Apps", services, groups: [] }];
const user = "homelab-users";
const media = "media-admins";

for (const [roles, expected] of [
  [[user], ["gym", "map", "home", "seerr"]],
  [[media], ["radarr", "seerr"]],
  [[media, user], ["gym", "map", "home", "radarr", "seerr"]],
  [["infrastructure-admins"], apps],
  [["unknown"], []],
  [[], []],
]) {
  test(`visible cards, initial HTML and status for ${roles.join("+") || "no role"}`, () => {
    const visible = catalog(sections, roles);
    assert.deepEqual(visible.flatMap(group => group.services.map(card => card.app)), expected);
    const state = { props: { pageProps: { fallback: { "/api/services": sections } } } };
    const html = dashboard(`<script id="__NEXT_DATA__" type="application/json">${JSON.stringify(state)}</script></body></html>`, roles);
    for (const { href, app } of services) {
      assert.equal(html.includes(JSON.stringify(href)), expected.includes(app));
      assert.equal(visibleStatus(`/api/kubernetes/status/test/${app}`, sections, roles), expected.includes(app));
    }
  });
}

test("nested groups do not leak hidden cards or empty sections", () => {
  const nested = [{ name: "Outer", services: [], groups: sections }];
  assert.deepEqual(catalog(nested, [user])[0].groups, catalog(sections, [user]));
  assert.deepEqual(catalog(nested, []), []);
  assert.throws(() => dashboard("<html>unrecognized</html>", [user]));
});
