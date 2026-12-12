import {test} from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {brandCatalogue, matchBrand, brandPath, serviceKey} from "../brand-catalogue.js";

const requests = [];
globalThis.fetch = async (url) => {
  assert.equal(url.protocol, "file:");
  assert.ok(url.pathname.includes("/icons/"));
  requests.push(url.href);
  return {ok:true, json:async () => JSON.parse(await readFile(url, "utf8"))};
};

test("local catalogue resolves exact services and aliases without guessing arbitrary labels", async () => {
  assert.ok((await brandCatalogue()).length > 3000);
  for (const [label, slug] of [["GitHub", "github"], ["Google (demo@example.com)", "google"],
    ["Google Mail", "gmail"], ["Outlook", "microsoft"], ["https://www.cloudflare.com/login", "cloudflare"],
    ["github.com", "github"], ["Figma: Demo", "figma"]]) assert.equal(await matchBrand(label), slug, label);
  assert.equal(await matchBrand("Private Example Service"), null);
  assert.equal(serviceKey("Google (demo@example.com)"), "google");
  const start = requests.length;
  assert.ok((await brandPath("figma")).length > 10);
  assert.ok(await brandPath("firefox"));
  assert.equal(requests.length, start + 1, "one shard reused for both icons");
  assert.equal(await brandPath("../secret"), null);
});
