import { mkdir, writeFile } from "node:fs/promises";
import * as icons from "simple-icons";

// Keep the browser payload bounded. Match additional issuer aliases in app.js.
const supported = `
  google gmail youtube youtubemusic github gitlab bitbucket docker cloudflare
  cloudflareworkers discord ente proton protonmail protondrive protonvpn apple
  reddit telegram whatsapp spotify facebook instagram threads bluesky mastodon
  x twitch tiktok snapchat patreon steam epicgames playstation netflix plex
  jellyfin synology qnap nextcloud homeassistant bitwarden 1password lastpass
  dashlane auth0 okta keycloak yubico dropbox notion obsidian figma atlassian jira
  confluence trello linear asana clickup todoist miro zoom digitalocean hetzner
  ovh hostinger namecheap godaddy vercel netlify render railway supabase
  firebase mongodb postgresql grafana elastic kubernetes git npm pypi rust
  hackerone huggingface anthropic claude perplexity deepseek roblox modrinth
  curseforge paypal stripe wise revolut coinbase binance etsy shopify ebay
  aliexpress uber lyft duolingo coursera udemy wikipedia wordpress tuta zoho mailchimp
`.trim().split(/\s+/u);

const paths = Object.fromEntries(supported.map((name) => {
  const icon = icons[`si${name[0].toUpperCase()}${name.slice(1)}`];
  if (!icon) throw new Error(`Missing Simple Icons export for ${name}`);
  return [name, icon.path];
}));
const out = new URL("./brand-icons.js", import.meta.url);
await writeFile(out, `// Generated from Simple Icons by build-brand-icons.mjs.\nexport default ${JSON.stringify(paths)};\n`);


const all = Object.values(icons).filter((icon) => icon && typeof icon === "object" &&
  typeof icon.slug === "string" && /^[a-z0-9-]+$/u.test(icon.slug) && typeof icon.path === "string");
const catalogue = [...new Map(all.map((icon) => [icon.slug, icon])).values()]
  .sort((a, b) => a.title.localeCompare(b.title, "en"));
await mkdir(new URL("./icons/", import.meta.url), {recursive:true});
const groups = new Map();
for (const icon of catalogue) {
  const group = icon.slug[0];
  if (!groups.has(group)) groups.set(group, {});
  groups.get(group)[icon.slug] = icon.path;
}
await Promise.all([...groups].map(([group, paths]) =>
  writeFile(new URL(`./icons/${group}.json`, import.meta.url), JSON.stringify(paths))));
await writeFile(new URL("./icons/index.json", import.meta.url),
  JSON.stringify(catalogue.map(({slug, title}) => ({slug, title}))));
console.log(`Generated local catalogue of ${catalogue.length} brand icons in ${groups.size} shards.`);
