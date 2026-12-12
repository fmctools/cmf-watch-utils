const aliases = new Map(Object.entries({
  googlemail:"gmail", googleaccount:"google", googleworkspace:"google",
  microsoftaccount:"microsoft", microsoft365:"microsoft", outlook:"microsoft", hotmail:"microsoft",
  live:"microsoft", office365:"microsoft", azure:"microsoft", microsoftonline:"microsoft",
  protonpass:"proton", protoncalendar:"proton", enteauth:"ente", appleid:"apple",
  appleaccount:"apple", icloud:"apple", githubenterprise:"github", cloudflarezerotrust:"cloudflare",
  npmjs:"npm", zendeskauth0:"auth0", twitter:"x", bsky:"bluesky", wordpresscom:"wordpress",
  hass:"homeassistant", anthropicconsole:"anthropic", openaichatgpt:"openai", chatgpt:"openai",
}));
const groups = new Map();
let cataloguePromise;
let brandIndex;

export function serviceKey(title) {
  return title.replace(/\s+\([^()\s@]+@[^()\s@]+\.[^()\s@]+\)$/u, "")
    .normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^a-z0-9]/gu, "");
}

export function brandCatalogue() {
  if (!cataloguePromise) cataloguePromise = fetch(new URL("./icons/index.json", import.meta.url))
    .then((response) => { if (!response.ok) throw Error("Icon catalogue unavailable."); return response.json(); })
    .catch((error) => { cataloguePromise = undefined; throw error; });
  return cataloguePromise;
}

export async function matchBrand(title) {
  const catalogue = await brandCatalogue();
  if (!brandIndex) brandIndex = new Map(catalogue.flatMap(({slug, title}) => [[serviceKey(slug),slug], [serviceKey(title),slug]]));
  const index = brandIndex;
  index.set("microsoft", "microsoft");
  const candidates = [title, title.split(/:\s/u)[0]];
  const domain = title.replace(/^https?:\/\//u, "").replace(/^www\./u, "").replace(/\/.*$/u, "");
  if (!/\s/u.test(domain) && domain.includes(".")) {
    candidates.push(domain.replace(/\.(?:co|com)\.[a-z]{2}$/u, ".tld").split(".").at(-2) || domain.split(".")[0]);
  }
  for (const candidate of candidates) {
    const key = serviceKey(candidate);
    const alias = aliases.get(key);
    if (alias && index.has(serviceKey(alias))) return index.get(serviceKey(alias));
    if (index.has(key)) return index.get(key);
  }
  return null;
}

export async function brandPath(slug) {
  if (!/^[a-z0-9-]+$/u.test(slug)) return null;
  const group = slug[0];
  if (!groups.has(group)) groups.set(group, fetch(new URL(`./icons/${group}.json`, import.meta.url))
    .then((response) => { if (!response.ok) throw Error("Icon unavailable."); return response.json(); })
    .catch((error) => { groups.delete(group); throw error; }));
  const paths = await groups.get(group);
  return Object.hasOwn(paths, slug) ? paths[slug] : null;
}
