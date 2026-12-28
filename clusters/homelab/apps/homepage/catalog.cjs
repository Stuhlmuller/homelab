const access = require("./access.json");

// Only exact service origins can opt into a non-admin dashboard.
const origins = new Map();
const hosts = { "home-assistant": "home", opengym: "gym", dawarich: "map", "adguard-admin": "adguard" };
for (const [app, groups] of Object.entries(access)) {
  origins.set(`https://${hosts[app] ?? app}.stinkyboi.com`, groups);
}

function catalog(sections, groups) {
  const admin = groups.includes("infrastructure-admins");
  return sections.map(({ name, services, groups: children }) => ({
    name,
    groups: catalog(children, groups),
    services: services.filter(({ href }) => {
      if (admin) return true;
      if (!URL.canParse(href)) return false;
      const url = new URL(href);
      return url.protocol === "https:" && !url.username && !url.password &&
        origins.get(url.origin)?.some(group => groups.includes(group));
    }),
  })).filter(section => section.services.length || section.groups.length);
}

function hasCard(sections, match) {
  return sections.some(({ services, groups }) => services.some(match) || hasCard(groups, match));
}

function visibleStatus(path, sections, groups) {
  return hasCard(catalog(sections, groups), ({ namespace, app }) =>
    namespace && app && path === `/api/kubernetes/status/${namespace}/${app}`);
}

// Homepage embeds the initial catalog before the browser fetches /api/services.
function dashboard(html, groups) {
  const marker = '<script id="__NEXT_DATA__" type="application/json">';
  const [shell, data] = html.split(marker);
  if (!data?.endsWith("</script></body></html>")) throw Error("Unexpected Homepage shell");
  const state = JSON.parse(data.split("</script>")[0]);
  const fallback = state.props.pageProps.fallback;
  const services = fallback["/api/services"];
  if (hasCard(services, card => card.href && shell.includes(card.href))) {
    throw Error("Unexpected server-rendered links");
  }
  fallback["/api/services"] = catalog(services, groups);
  return shell + marker + JSON.stringify(state).replaceAll("<", "\\u003c") + "</script></body></html>";
}

module.exports = { catalog, dashboard, visibleStatus };
