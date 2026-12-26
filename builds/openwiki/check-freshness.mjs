// OpenWiki 0.7 exposes its read-only preflight as modules, not a CLI command.
// Keep the imports aligned with package-lock.json and durable-coverage.patch.
import { OpenWikiIgnore } from "openwiki/dist/agent/openwiki-ignore.js";
import { runClaimsPreflight } from "openwiki/dist/claims/brains/code/preflight.js";
import { ClaimsStore } from "openwiki/dist/claims/brains/code/store.js";
import { RepositoryEvidenceResolver } from "openwiki/dist/claims/evidence/repository/resolver.js";
import { readRepositoryPageManifest } from "openwiki/dist/generation/page-manifest.js";

const root = process.cwd();
const store = new ClaimsStore(root);
const resolver = new RepositoryEvidenceResolver({
  rootDir: root,
  openWikiIgnore: await OpenWikiIgnore.load(root),
});
const { issues, persisted, orphanPages } = await runClaimsPreflight(store, resolver);
const { pages } = await readRepositoryPageManifest(root);

// Only pages with a Claims baseline are tracked. Preserve unverified legacy pages.
const tracked = new Set([...Object.keys(pages), ...persisted.keys(), ...orphanPages]);
if (!tracked.size) throw new Error("No OpenWiki baseline found. Run from the repository root.");
for (const { page, kind, resources } of issues) {
  console.error(page, kind, resources.join(", "));
}
let failures = issues.length;
for (const page of tracked) {
  const claims = persisted.get(page);
  if (!claims?.verification || !pages[page]) {
    console.error(page, "missing page, verification or manifest entry");
  } else {
    const hash = await store.hashPage(page);
    if (claims.pageVersion === hash && pages[page].pageVersion === hash) continue;
    console.error(page, "Markdown differs from verified OpenWiki metadata");
  }
  failures++;
}
console.log(`OpenWiki: ${tracked.size} tracked pages, ${failures} issues.`);
if (failures) {
  console.error("Run the OpenWiki update skill for these pages and commit the results in this PR.");
  process.exitCode = 1;
}
