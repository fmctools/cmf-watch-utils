import { parseExport } from "./formats.js";
import { WatchAccounts, WatchError } from "./watch-accounts.bundle.js";
import brandIcons from "./brand-icons.js";
import {brandPath, matchBrand, serviceKey} from "./brand-catalogue.js";

const get = (id) => document.getElementById(id);
const sizeLimit = 2 * 1024 * 1024;
const legacyLimit = 6;
let limit = legacyLimit;
let accounts = [];
const selected = new Set();
const previousImportMarks = new WeakMap();
let revision = 0;

function report(message) {
  get("import-message").textContent = message;
}

function updateCount() {
  const remaining = limit - installed.length;
  get("send").disabled = !watchReady() || !selected.size || selected.size > remaining || busy();
  get("capacity").textContent = !watchReady()
    ? "Connect and unlock your watch to send accounts."
    : selected.size > remaining ? `There is room for ${remaining} more ${remaining === 1 ? "account" : "accounts"}.` : "";
  get("count").textContent = `${selected.size} / ${limit} selected`;
}

const issuerIcons = new Map([
  ["googlemail","gmail"], ["googleaccount","google"], ["googleworkspace","google"],
  ["microsoftaccount","microsoft"], ["microsoft365","microsoft"], ["outlook","microsoft"],
  ["hotmail","microsoft"], ["live","microsoft"], ["office365","microsoft"], ["azure","microsoft"], ["microsoftonline","microsoft"],
  ["protonpass","proton"], ["protoncalendar","proton"], ["enteauth","ente"],
  ["appleid","apple"], ["appleaccount","apple"], ["icloud","apple"],
  ["githubenterprise","github"], ["cloudflarezerotrust","cloudflare"],
  ["npmjs","npm"], ["zendeskauth0","auth0"], ["twitter","x"], ["bsky","bluesky"],
  ["wordpresscom","wordpress"], ["hass","homeassistant"], ["anthropicconsole","anthropic"],
]);

const avatarVersions = new WeakMap();
function setAvatar(badge, title) {
  const version = Symbol();
  avatarVersions.set(badge, version);
  delete badge.dataset.brand;
  const service = splitAccountLabel({issuer:"", name:title})?.issuer || title;
  badge.textContent = (service.match(/[\p{L}\p{N}]+/gu) || [service]).slice(0, 2)
    .map((word) => [...word][0]).join("").toLocaleUpperCase();
  badge.dataset.tone = String([...title].reduce((sum, ch) => sum + ch.codePointAt(0), 0) % 4);
  const paint = (slug, path) => {
    if (avatarVersions.get(badge) !== version) return;
    const fallback = slug === "microsoft" ? document.getElementById("service-microsoft") : null;
    if (!path && !fallback) return;
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    const shape = document.createElementNS(svg.namespaceURI, path ? "path" : "use");
    shape.setAttribute(path ? "d" : "href", path || `#${fallback.id}`);
    svg.append(shape);
    badge.dataset.brand = slug;
    badge.replaceChildren(svg);
  };
  const direct = issuerIcons.get(serviceKey(service)) || serviceKey(service);
  if (Object.hasOwn(brandIcons, direct) || direct === "microsoft") paint(direct, brandIcons[direct]);
  const resolved = matchBrand(service);
  resolved.then(async (slug) => {
    if (slug) paint(slug, Object.hasOwn(brandIcons, slug) ? brandIcons[slug] : await brandPath(slug));
  }).catch(() => {});
}

function splitAccountLabel({issuer, name}) {
  if (issuer && name && issuer !== name && !name.startsWith(`${issuer} (`)) return null;
  const match = /^(.+?)\s+\(([^()\s@]+@[^()\s@]+\.[^()\s@]+)\)$/u.exec(name || issuer);
  return match ? {issuer: match[1], name: match[2]} : null;
}

function accountLabel(account) {
  const {issuer, name} = splitAccountLabel(account) || account;
  const names = issuer ? [issuer, name] : [name, ""];
  return JSON.stringify(names.map((part) => part.trim().normalize("NFC").toLowerCase()));
}

function importMarks() {
  const saved = new Set(installed.map(accountLabel));
  const pending = new Map();
  return accounts.map((account, index) => {
    const label = accountLabel(account);
    const sameLabel = pending.get(label) || [];
    const repeated = sameLabel.some((other) => other.digits === account.digits
      && other.period === account.period && other.key.length === account.key.length
      && other.key.every((byte, i) => byte === account.key[i]));
    sameLabel.push(account);
    pending.set(label, sameLabel);
    const mark = repeated ? "Duplicate in import" : saved.has(label) ? "Same name on watch" : "";
    if (mark && (repeated || previousImportMarks.get(account) !== mark)) selected.delete(index);
    previousImportMarks.set(account, mark);
    return {mark, repeated};
  });
}

function render() {
  const marks = importMarks();
  const suggestions = accounts.filter(splitAccountLabel).length;
  get("split-labels").hidden = !suggestions;
  const filter = get("filter").value.trim().toLocaleLowerCase();
  const rows = document.createDocumentFragment();
  for (const [index, item] of accounts.entries()) {
    if (!`${item.issuer} ${item.name}`.toLocaleLowerCase().includes(filter)) continue;
    const row = get("row").content.cloneNode(true);
    const title = item.issuer || item.name;
    const badge = row.querySelector(".avatar");
    setAvatar(badge, title);
    row.querySelector("strong").textContent = title;
    const subtitle = row.querySelector("small");
    subtitle.textContent = item.issuer && item.name !== title ? item.name : "";
    subtitle.hidden = !subtitle.textContent;
    const box = row.querySelector("input");
    box.value = String(index);
    box.checked = selected.has(index);
    box.disabled = marks[index].repeated;
    const mark = row.querySelector(".account-mark");
    mark.textContent = marks[index].mark;
    mark.hidden = !marks[index].mark;
    const edit = row.querySelector("button");
    edit.setAttribute("aria-label", `Edit ${title} before sending`);
    edit.addEventListener("click", () => editAccount(index, true));
    rows.append(row);
  }
  get("entries").replaceChildren(rows);
  if (!get("entries").childElementCount) get("selection-message").textContent = "No matching accounts.";
  else get("selection-message").textContent = "";
  updateCount();
}

get("apply-split-labels").addEventListener("click", () => {
  accounts = accounts.map((account) => {
    const split = splitAccountLabel(account);
    return split ? {...account, ...split} : account;
  });
  render();
  get("review-title").focus();
  get("selection-message").textContent = "Names and email addresses separated.";
});

function accept({entries, skipped}) {
  try {
    if (!entries.length) throw new Error("No compatible TOTP accounts found.");
    const start = accounts.length;
    accounts.push(...entries);
    const eligible = importMarks().flatMap(({mark}, index) => index >= start && !mark ? [index] : []);
    if (selected.size + eligible.length <= limit) {
      eligible.forEach((index) => selected.add(index));
    }
    get("filter").value = "";
    get("review").hidden = false;
    render();
    get("review-title").focus();
    report(`${entries.length} account${entries.length === 1 ? "" : "s"} added to this tab.${skipped ? ` ${skipped} unsupported or invalid entries skipped.` : ""}`);
  } catch (error) {
    report(error.message);
  }
}

let installed = [];
let lastRenderedInstalled = installed;
let phase = "idle";
let watchModel = null;
let vault = null;
const busy = () => phase === "checking" || phase === "saving";
const watchReady = () => phase === "ready";
let setupAccounts;
let pendingBackup;
let editing = -1;
let editStaged = false;

function requestImport(worker, data, transfers = [], signal) {
  return new Promise((resolve, reject) => {
    const cancel = () => resolve(null);
    signal?.addEventListener("abort", cancel, {once:true});
    worker.onmessage = ({data:reply}) => {
      signal?.removeEventListener("abort", cancel);
      if (reply.error) reject(new Error(reply.error));
      else resolve(reply.result);
    };
    worker.onerror = () => {
      signal?.removeEventListener("abort", cancel);
      reject(new Error("Couldn’t read the import. Try again."));
    };
    worker.postMessage(data, transfers);
  });
}

async function runImport(data, transfers = []) {
  const worker = new Worker("import-worker.bundle.js", {type:"module"});
  try {
    return await requestImport(worker, data, transfers);
  } finally {
    worker.terminate();
  }
}

function importText(text) {
  if (text.length > sizeLimit) throw new Error("Choose an export under 2 MB.");
  accept(parseExport(text));
}

function qrFrame(source, width, height, inputLimit, canvas = document.createElement("canvas")) {
  const scale = Math.min(1, inputLimit / Math.max(width, height));
  const w = Math.max(1, Math.round(width * scale));
  const h = Math.max(1, Math.round(height * scale));
  if (canvas.width !== w) canvas.width = w;
  if (canvas.height !== h) canvas.height = h;
  const context = canvas.getContext("2d", {willReadFrequently:true});
  context.drawImage(source, 0, 0, canvas.width, canvas.height);
  const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
  return {kind:"qr", pixels, width:canvas.width, height:canvas.height};
}

async function imageQr(file) {
  const image = await createImageBitmap(file);
  try {
    const frame = qrFrame(image, image.width, image.height, 1800);
    const part = await runImport(frame, [frame.pixels.buffer]);
    if (!part) throw new Error("No QR code found. Choose a sharp image of the full code.");
    return part;
  } finally { image.close(); }
}

function combineBatch(parts) {
  const entries = [];
  let skipped = 0;
  const batches = new Map();
  for (const part of parts) {
    if (part.link) {
      const result = parseExport(part.link);
      entries.push(...result.entries);
      skipped += result.skipped;
    } else {
      if (!batches.has(part.id)) batches.set(part.id, new Map());
      batches.get(part.id).set(part.index, part);
    }
  }
  for (const batch of batches.values()) {
    const sorted = [...batch.values()].sort((a,b) => a.index-b.index);
    if (sorted.some((part) => part.total !== sorted.length)) {
      throw new Error("Choose all QR images from one Google export together.");
    }
    for (const part of sorted) {
      entries.push(...part.entries);
      skipped += part.skipped;
    }
  }
  return {entries, skipped};
}

const camera = get("camera");
const video = get("qr-video");
let scan;

function stopScan() {
  scan?.stop();
  scan = undefined;
  video.srcObject?.getTracks().forEach((track) => track.stop());
  video.srcObject = null;
  video.hidden = true;
}

camera.addEventListener("close", stopScan);
window.addEventListener("pagehide", stopScan);

get("camera-file").addEventListener("click", () => {
  camera.close();
  get("qr-files").click();
});

get("scan").addEventListener("click", async () => {
  get("qr-dialog").close();
  const status = get("camera-status");
  get("camera-file").hidden = true;
  status.textContent = "Allow camera access to scan a code.";
  camera.showModal();
  const controller = new AbortController();
  scan = {stop: () => controller.abort()};
  const signal = controller.signal;
  const parts = new Map();
  let worker;
  const reportError = (message) => { status.textContent = message; };
  try {
    const stream = await navigator.mediaDevices?.getUserMedia({
      video:{facingMode:{ideal:"environment"}}, audio:false,
    });
    if (signal.aborted || !camera.open) {
      stream?.getTracks().forEach((track) => track.stop());
      return;
    }
    if (!stream) throw new Error("Camera unavailable");
    video.srcObject = stream;
    video.hidden = false;
    status.textContent = "Point your camera at a setup QR code.";
    stream.getVideoTracks()[0].addEventListener("ended", () => {
      stopScan();
      reportError("Camera disconnected.");
      get("camera-file").hidden = false;
    }, {once:true});
    worker = new Worker("import-worker.bundle.js", {type:"module"});
    signal.addEventListener("abort", () => worker.terminate(), {once:true});
    const canvas = document.createElement("canvas");
    for (;;) {
      await new Promise((resolve) => setTimeout(resolve, 400));
      if (signal.aborted || !camera.open) return;
      if (!video.videoWidth) continue;
      const frame = qrFrame(video, video.videoWidth, video.videoHeight, 960, canvas);
      let part;
      try {
        part = await requestImport(worker, frame, [frame.pixels.buffer], signal);
      } catch {
        reportError("Use an authenticator setup QR code, or choose a QR image.");
        continue;
      }
      if (signal.aborted || !camera.open) return;
      if (!part) continue;
      if (!part.link && part.total > 1) {
        if (parts.size && parts.values().next().value.id !== part.id) parts.clear();
        parts.set(part.index, part);
        if (parts.size < part.total) {
          reportError(`Scanned ${parts.size} of ${part.total}. Show the next QR code.`);
          continue;
        }
      } else {
        parts.clear();
        parts.set(0, part);
      }
      const result = combineBatch([...parts.values()]);
      if (!result.entries.length) {
        reportError("No supported accounts in this QR code.");
        parts.clear();
        continue;
      }
      ++revision;
      camera.close();
      stopScan();
      accept(result);
      return;
    }
  } catch {
    if (!signal.aborted) {
      stopScan();
      reportError("Camera unavailable.");
      get("camera-file").hidden = false;
    }
  } finally {
    worker?.terminate();
  }
});

const backupDialog = get("backup-dialog");
const qrDialog = get("qr-dialog");
const backupSource = get("backup-source");
get("backup-import").addEventListener("click", () => backupDialog.showModal());
get("qr-import").addEventListener("click", () => qrDialog.showModal());
get("backup-use-qr").addEventListener("click", () => {
  backupDialog.close();
  qrDialog.showModal();
});
backupSource.addEventListener("change", () => {
  get("backup-ente").hidden = backupSource.value !== "ente";
  get("backup-other").hidden = backupSource.value !== "other";
  get("choose-backup").hidden = !backupSource.value;
});
get("choose-backup").addEventListener("click", () => get("backup").click());
get("choose-qr").addEventListener("click", () => get("qr-files").click());

get("qr-files").addEventListener("change", async ({currentTarget:input}) => {
  const files = [...input.files];
  input.value = "";
  if (!files.length) return;
  qrDialog.close();
  const request = ++revision;
  try {
    const parts = [];
    for (const file of files) {
      if (file.size > 10 * 1024 * 1024) throw new Error("Choose QR images under 10 MB each.");
      parts.push(await imageQr(file));
    }
    if (request === revision) accept(combineBatch(parts));
  } catch (error) {
    if (request === revision) report(error.message);
  }
});
get("backup").addEventListener("change", async ({currentTarget:input}) => {
  const file = input.files[0];
  input.value = "";
  if (!file) return;
  backupDialog.close();
  const request = ++revision;
  try {
    if (file.size > sizeLimit) throw new Error("Choose a backup file under 2 MB.");
    const content = await file.text();
    if (request !== revision) return;
    if (content.trim().startsWith("{")) {
      const backup = JSON.parse(content);
      if (!backup.kdfParams || typeof backup.encryptedData !== "string" || typeof backup.encryptionNonce !== "string") {
        throw new Error("Choose an Ente backup or a plain-text export.");
      }
      pendingBackup = backup;
      get("password-status").textContent = "";
      get("unlock").showModal();
      return;
    }
    importText(content);
  } catch (error) {
    if (request === revision) report(error instanceof SyntaxError ? "Choose a valid backup file." : error.message);
  }
});
get("unlock").addEventListener("close", () => {
  pendingBackup = undefined;
  get("password").value = "";
});
get("unlock-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.submitter;
  button.disabled = true;
  get("password-status").textContent = "Unlocking…";
  const backup = pendingBackup;
  const password = get("password").value;
  get("password").value = "";
  try {
    const clear = await runImport({kind:"ente", backup, password});
    if (backup === pendingBackup) {
      const result = parseExport(clear);
      get("unlock").close();
      accept(result);
    }
  } catch (error) {
    if (backup === pendingBackup) get("password-status").textContent = error.message;
  } finally { button.disabled = false; }
});
for (const button of document.querySelectorAll("[data-close]")) {
  button.addEventListener("click", () => button.closest("dialog").close());
}
const pasteDialog = get("paste-dialog");
get("paste").addEventListener("click", () => {
  get("paste-status").textContent = "";
  pasteDialog.showModal();
});
pasteDialog.addEventListener("close", () => get("import").reset());

get("import").addEventListener("submit", async (event) => {
  event.preventDefault();
  const links = get("links");
  const request = ++revision;
  const text = links.value.trim();
  const button = event.submitter;
  button.disabled = true;
  try {
    if (text.length > sizeLimit) throw new Error("Use setup text under 2 MB.");
    let result;
    if (text.startsWith("otpauth-migration:")) {
      const parts = [];
      for (const link of text.split(/\s+/)) parts.push(await runImport({kind:"migration", link}));
      result = combineBatch(parts);
    } else result = parseExport(text);
    if (request !== revision || !pasteDialog.open) return;
    if (!result.entries.length) throw new Error("No supported accounts found.");
    pasteDialog.close();
    accept(result);
  } catch (error) {
    if (request === revision && pasteDialog.open) {
      get("paste-status").textContent = error.message;
      links.focus();
    }
  } finally {
    button.disabled = false;
  }
});
get("filter").addEventListener("input", render);
get("entries").addEventListener("change", (event) => {
  const box = event.target;
  const index = Number(box.value);
  if (box.checked && !selected.has(index) && selected.size >= limit) {
    box.checked = false;
    get("selection-message").textContent = "Deselect an account before adding another.";
    return;
  }
  if (box.checked) selected.add(index);
  else selected.delete(index);
  get("selection-message").textContent = "";
  updateCount();
});
get("clear").addEventListener("click", () => {
  ++revision;
  accounts.forEach(({key}) => key.fill(0));
  accounts = [];
  selected.clear();
  get("links").value = "";
  get("entries").replaceChildren();
  get("review").hidden = true;
  report("Import cleared.");
  get("backup-import").focus();
});


const watchStatus = get("watch-status");
const connectButton = get("connect");
const states = {
  idle:"Disconnected",
  checking:"Connecting…",
  saving:"Working…",
  locked:"Unlock required",
  setup:"Setup needed",
  app_closed:"Open Authenticator",
  ready:"Watch ready",
  retry:"Disconnected",
};

const connectionHelp = get("connection-dialog");
get("connection-help").addEventListener("click", () => connectionHelp.showModal());
get("security").addEventListener("click", () => get("security-dialog").showModal());
const watch = new WatchAccounts(() => {
  installed = [];
  limit = legacyLimit;
  vault = null;
  watchModel = null;
  phase = "retry";
  watchStatus.textContent = "The watch disconnected.";
  refreshWatch();
});

get("google-guide").addEventListener("click", () => get("google-guide-dialog").showModal());

for (const [id, title] of [
  ["enlarge-guide", "Ente export guide"],
  ["enlarge-google", "Google Authenticator export guide"],
]) {
  get(id).addEventListener("click", () => {
    const viewer = get("guide-viewer");
    const source = get(id).querySelector("img");
    const image = viewer.querySelector("img");
    image.src = source.src;
    image.alt = source.alt;
    get("guide-title").textContent = title;
    viewer.showModal();
  });
}

refreshWatch();

function refreshWatch() {
  const listVisible = (watchReady() || phase === "saving") && installed.length > 0;
  get("installed").hidden = !listVisible;
  const savedState = get("saved-state");
  savedState.hidden = listVisible;
  savedState.textContent = {
    idle:"Connect your watch to see its accounts.",
    checking:"Reading accounts from the watch…",
    locked:"Accounts are locked.",
    setup:"Set up Authenticator to see the accounts on this watch.",
    app_closed:"Open Authenticator on the watch to see its accounts.",
    retry:"Check your watch to see its accounts.",
    saving:"Saving to your watch…",
    ready:"No accounts on your watch yet.",
  }[phase];
  get("change-pin").hidden = (!watchReady() && phase !== "saving") || vault !== "unlocked";
  get("change-pin").disabled = !watchReady();
  connectButton.disabled = busy();
  get("connect-label").textContent = !watch.selected ? "Connect watch" : watchReady() ? "Refresh watch" : "Check watch";
  const watchTitle = watchModel === 1 ? "Watch Pro 2" : "Your watch";
  get("watch-title").textContent = watchTitle;
  get("watch-target").textContent = watch.name;
  get("watch-target").hidden = !watch.name || watch.name === watchTitle;
  get("disconnect").hidden = !watch.selected || busy();
  get("watch-setup").hidden = phase !== "setup";
  connectButton.classList.toggle("quiet", watchReady());
  connectButton.classList.toggle("primary", !watchReady());
  get("watch-link").textContent = states[phase] ?? "";
  get("watch-link").dataset.state = phase;
  get("reset-app").hidden = get("change-pin").hidden;
  get("reset-app").disabled = !watchReady();
  get("watch-instructions").hidden = phase !== "idle";
  const rows = document.createDocumentFragment();
  installed.forEach((account,index) => {
    const row = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "installed-row";
    button.disabled = !watchReady();
    const label = document.createElement("span");
    label.textContent = account.issuer;
    const icon = document.createElement("span");
    icon.textContent = "⋯";
    icon.setAttribute("aria-hidden", "true");
    button.setAttribute("aria-label", `Edit ${account.issuer}`);
    const avatar = document.createElement("span");
    avatar.className = "avatar";
    avatar.setAttribute("aria-hidden", "true");
    setAvatar(avatar, account.issuer);
    const subtitle = document.createElement("small");
    subtitle.textContent = account.name;
    subtitle.hidden = !account.name || account.name === account.issuer;
    label.className = "account-text";
    label.append(subtitle);
    button.append(avatar, label, icon);
    button.addEventListener("click", () => editAccount(index));
    row.append(button);
    rows.append(row);
  });
  get("installed").replaceChildren(rows);
  if (lastRenderedInstalled !== installed) {
    lastRenderedInstalled = installed;
    if (!get("review").hidden) render();
  }
  updateCount();
}

async function device(action, fields = {}, inlineStatus = watchStatus, onSuccess, choose = false) {
  if (busy() || (action !== "list" && !watchReady())) return false;
  const expected = installed;
  const sentAccounts = new Set([...selected].map((index) => accounts[index]));
  phase = action === "list" ? "checking" : "saving";
  refreshWatch();
  inlineStatus.textContent = action === "reveal" ? "Reading setup key…" : states[phase];
  try {
    if (choose || !watch.selected) {
      await watch.choose();
      watchModel = null;
    }
    const data = await watch.perform(action, {expected, ...fields});
    installed = data.accounts;
    if (data.capacity !== undefined) limit = data.capacity;
    vault = data.vault;
    if (action === "list") watchModel = data.model ?? null;
    phase = data.pairAgain ? "setup" : vault === "locked" ? "locked" : "ready";
    if (action === "import") {
      for (const account of sentAccounts) account?.key.fill(0);
      const retained = new Set([...selected].map((index) => accounts[index]));
      accounts = accounts.filter((account) => !sentAccounts.has(account));
      selected.clear();
      accounts.forEach((account, index) => {
        if (retained.has(account)) selected.add(index);
      });
      if (!accounts.length) get("review").hidden = true;
      render();
    }
    if (inlineStatus !== watchStatus) inlineStatus.textContent = "";
    onSuccess?.(data);
    watchStatus.textContent = phase === "locked"
      ? "Unlock Authenticator on the watch, then select Check watch."
      : {
        pin:"Watch PIN changed.",
        list:"Accounts refreshed.",
        reset:"Authenticator reset on your watch.",
        reveal:"",
      }[action] ?? "Changes saved to your watch.";
    return true;
  } catch (error) {
    if (action === "list" || !(error instanceof WatchError) || error.retry) {
      phase = ["locked", "setup", "app_closed"].includes(error.code)
        ? error.code : watch.selected ? "retry" : "idle";
      installed = [];
      limit = legacyLimit;
      vault = null;
      watchModel = watch.watch.model ?? null;
    } else phase = "ready";
    inlineStatus.textContent = error.name === "NotFoundError" ? ""
      : error instanceof WatchError && (["setup", "app_closed", "locked", "changed"].includes(error.code) || !(error.retry && action !== "list")) ? error.message
      : action === "list" ? "Couldn’t reach the watch. Check Bluetooth and make sure Authenticator is open."
      : "Couldn’t confirm the change. Check the watch before trying again.";
    return false;
  } finally {
    refreshWatch();
  }
}

const manualDialog = get("manual-dialog");
get("enter-key").addEventListener("click", () => manualDialog.showModal());
manualDialog.addEventListener("close", () => {
  get("manual-entry").reset();
  get("manual-issuer").setCustomValidity("");
  manualError("");
});

const manualKey = get("manual-key");
function manualError(message) {
  get("manual-error").textContent = message;
  get("manual-error").hidden = !message;
  manualKey.setAttribute("aria-invalid", String(Boolean(message)));
  if (message) manualKey.setAttribute("aria-describedby", "manual-error");
  else manualKey.removeAttribute("aria-describedby");
}

manualKey.addEventListener("input", () => manualError(""));
get("manual-entry").addEventListener("submit", (event) => {
  event.preventDefault();
  const secret = manualKey.value.replace(/\s+/g, "").toUpperCase();
  const issuer = get("manual-issuer").value.trim();
  const name = get("manual-name").value.trim();
  const service = get("manual-issuer");
  if (!issuer) {
    service.setCustomValidity("Enter a service name.");
    service.reportValidity();
    return;
  }
  ++revision;
  const params = new URLSearchParams({
    secret,
    issuer,
    digits: get("manual-digits").value,
    period: get("manual-period").value,
  });
  try {
    if (!/^[A-Z2-7]+=*$/.test(secret)) throw new Error();
    const result = parseExport(`otpauth://totp/${encodeURIComponent(issuer)}:${encodeURIComponent(name)}?${params}`);
    manualKey.value = "";
    manualError("");
    manualDialog.close();
    accept(result);
  } catch {
    manualError("Enter a valid Base32 setup key using A–Z and 2–7.");
    manualKey.focus();
  }
});
get("manual-issuer").addEventListener("input", (event) => event.target.setCustomValidity(""));

const setupDialog = get("watch-setup-dialog");
const setupStatus = get("watch-setup-status");
const pairCode = get("watch-pair-code");
const disconnectDialog = get("disconnect-dialog");
let pairing;
get("disconnect").addEventListener("click", () => disconnectDialog.showModal());
get("confirm-disconnect").addEventListener("click", () => {
  disconnectDialog.close();
  watch.close();
  installed = [];
  limit = legacyLimit;
  vault = null;
  watchModel = null;
  phase = "idle";
  watchStatus.textContent = "";
  refreshWatch();
  connectButton.focus();
});
get("watch-setup").addEventListener("click", () => {
  setupStatus.textContent = "";
  pairCode.hidden = true;
  setupDialog.showModal();
});
setupDialog.addEventListener("close", () => {
  pairing?.abort();
  pairCode.textContent = "";
  pairCode.hidden = true;
});
get("approve-authenticator").addEventListener("click", async ({currentTarget:button}) => {
  button.disabled = true;
  const controller = new AbortController();
  pairing = controller;
  setupStatus.textContent = "Starting setup…";
  try {
    await watch.approve((code) => {
      pairCode.textContent = code;
      pairCode.hidden = false;
      setupStatus.textContent = "If the codes match, enter your PIN on the watch. Set one there if this is your first time.";
    }, controller.signal);
    if (!setupDialog.open) return;
    setupDialog.close();
    await device("list");
  } catch (error) {
    if (!controller.signal.aborted) setupStatus.textContent = error.message;
  } finally {
    button.disabled = false;
    pairing = undefined;
    refreshWatch();
  }
});
get("connect").addEventListener("click", () => device("list"));
get("send").addEventListener("click", () => {
  const chosen = accounts.filter((_, index) => selected.has(index)).map((item) =>
    ({...item, key:btoa(String.fromCharCode(...item.key))}));
  if (!chosen.length) return;
  if (vault !== "new") {
    device("import", {accounts:chosen});
    return;
  }
  setupAccounts = chosen;
  get("recovery").showModal();
});
const watchPin = get("watch-pin");
const confirmPin = get("watch-pin-confirm");
for (const input of [watchPin, confirmPin]) {
  input.addEventListener("input", () => confirmPin.setCustomValidity(""));
}
get("recovery-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (watchPin.value !== confirmPin.value) {
    confirmPin.setCustomValidity("PINs must match.");
    confirmPin.reportValidity();
    return;
  }
  const pin = watchPin.value;
  const chosen = setupAccounts;
  get("recovery-form").reset();
  get("recovery").close();
  device("import", {accounts:chosen, pin});
});
get("recovery").addEventListener("close", () => {
  setupAccounts = undefined;
  get("recovery-form").reset();
  confirmPin.setCustomValidity("");
});
const pinDialog = get("pin-change");
const pinForm = get("pin-form");
const pinStatus = get("pin-status");
const currentPin = get("current-pin");
const newPin = get("new-pin");
const newPinConfirm = get("new-pin-confirm");

get("change-pin").addEventListener("click", () => {
  pinStatus.textContent = "";
  pinDialog.showModal();
});
pinDialog.addEventListener("close", () => {
  pinForm.reset();
  newPin.setCustomValidity("");
  newPinConfirm.setCustomValidity("");
});
for (const input of [currentPin, newPin, newPinConfirm]) {
  input.addEventListener("input", () => {
    newPin.setCustomValidity("");
    newPinConfirm.setCustomValidity("");
  });
}
pinForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (newPin.value === currentPin.value) {
    newPin.setCustomValidity("Choose a different PIN.");
    newPin.reportValidity();
    return;
  }
  if (newPin.value !== newPinConfirm.value) {
    newPinConfirm.setCustomValidity("New PINs must match.");
    newPinConfirm.reportValidity();
    return;
  }
  const action = device("pin", {current_pin:currentPin.value, new_pin:newPin.value}, pinStatus);
  pinForm.reset();
  const submit = pinForm.querySelector('[type="submit"]');
  submit.disabled = true;
  try {
    if (await action) pinDialog.close();
    else if (watchReady() && pinDialog.open) currentPin.focus();
    else if (pinDialog.open) {
      watchStatus.textContent = pinStatus.textContent;
      pinDialog.close();
      connectButton.focus();
    }
  } finally {
    submit.disabled = false;
  }
});

const editDialog = get("edit");
const editForm = get("edit-form");
const editKey = get("edit-key");
const editStatus = get("edit-status");
function editAccount(index, staged = false) {
  if (busy() || (!staged && !watchReady())) return;
  editing = index;
  editStaged = staged;
  const account = (staged ? accounts : installed)[index];
  const settings = Number.isInteger(account.digits);
  get("edit-heading").textContent = staged ? "Edit before sending" : "Edit on your watch";
  get("issuer").value = account.issuer || account.name;
  get("name").value = account.issuer ? account.name : "";
  get("edit-settings").hidden = !settings;
  hideKey();
  get("edit-period").required = settings;
  if (settings) {
    get("edit-digits").value = account.digits;
    get("edit-period").value = account.period;
  }
  get("move-up").hidden = staged;
  get("move-down").hidden = staged;
  get("delete").hidden = staged;
  get("remove-staged").hidden = !staged;
  get("move-up").disabled = index === 0;
  get("move-down").disabled = index === installed.length - 1;
  editStatus.textContent = settings ? "" : "Update Authenticator on your watch to change its setup key or code settings here.";
  editDialog.showModal();
}
editDialog.addEventListener("close", () => {
  editForm.reset();
  hideKey();
});
editKey.addEventListener("input", () => editStatus.textContent = "");
editForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const issuer = get("issuer").value.trim();
  if (!issuer) {
    editStatus.textContent = "Enter a service name.";
    get("issuer").focus();
    return;
  }
  const name = get("name").value.trim();
  const fields = {index:editing, issuer, name};
  let key;
  if (!get("edit-settings").hidden) {
    fields.digits = Number(get("edit-digits").value);
    fields.period = Number(get("edit-period").value);
    const secret = editKey.value.replace(/\s+/g, "").toUpperCase();
    if (secret) {
      try {
        key = parseExport(`otpauth://totp/Account?secret=${encodeURIComponent(secret)}`).entries[0].key;
        fields.key = btoa(String.fromCharCode(...key));
      } catch {
        editStatus.textContent = "Enter a valid setup key using A–Z and digits 2–7.";
        editKey.focus();
        return;
      }
    }
  }
  if (editStaged) {
    const account = accounts[editing];
    Object.assign(account, {issuer, name, digits:fields.digits, period:fields.period});
    if (key) {
      account.key.fill(0);
      account.key = key;
    }
    ++revision;
    editDialog.close();
    render();
    get("review-title").focus();
    return;
  }
  key?.fill(0);
  editKey.value = "";
  const button = event.submitter;
  button.disabled = true;
  try {
    if (await device("edit", fields, editStatus)) {
      refreshWatch();
      editDialog.close();
      get("saved-title").focus();
    } else if (!watchReady()) {
      watchStatus.textContent = editStatus.textContent;
      editDialog.close();
      connectButton.focus();
    }
  } finally {
    button.disabled = false;
  }
});
const vaultAction = get("vault-action");
const vaultActionForm = get("vault-action-form");
const vaultActionStatus = get("vault-action-status");
const shownKey = get("shown-key");
const showKey = get("show-key");
let keyTimer;
let pendingVaultAction;

function hideKey() {
  clearTimeout(keyTimer);
  shownKey.textContent = "";
  shownKey.hidden = true;
  showKey.textContent = "Show current setup key";
}

function displayKey(key) {
  shownKey.textContent = key;
  shownKey.hidden = false;
  showKey.textContent = "Hide setup key";
  clearTimeout(keyTimer);
  keyTimer = setTimeout(hideKey, 20_000);
}

function base32(data) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = 0;
  let pending = 0;
  let value = "";
  for (const byte of data) {
    pending = (pending << 8) | byte;
    bits += 8;
    while (bits >= 5) {
      bits -= 5;
      value += alphabet[(pending >>> bits) & 31];
    }
  }
  if (bits) value += alphabet[(pending << (5 - bits)) & 31];
  return value;
}

function requestVaultAction(action) {
  if (!watchReady()) return;
  pendingVaultAction = action;
  const resetting = action === "reset";
  get("vault-action-title").textContent = resetting ? "Reset Authenticator?" : "Show setup key";
  get("vault-action-submit").textContent = resetting ? "Reset Authenticator" : "Show key";
  get("reset-description").hidden = !resetting;
  get("reset-confirm-label").hidden = !resetting;
  get("reset-confirm").required = resetting;
  vaultActionStatus.textContent = "";
  vaultAction.showModal();
}

document.addEventListener("visibilitychange", () => {
  if (document.hidden) hideKey();
});
get("reset-app").addEventListener("click", () => requestVaultAction("reset"));
showKey.addEventListener("click", () => {
  if (!shownKey.hidden) hideKey();
  else if (editStaged) displayKey(base32(accounts[editing].key));
  else requestVaultAction("reveal");
});
vaultAction.addEventListener("close", () => vaultActionForm.reset());
vaultActionForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const action = pendingVaultAction;
  const pin = get("vault-action-pin");
  const fields = action === "reset" ? {pin:pin.value, confirm:get("reset-confirm").checked}
    : {pin:pin.value, index:editing};
  const button = event.submitter;
  button.disabled = true;
  pin.value = "";
  try {
    if (await device(action, fields, vaultActionStatus, (data) => {
      if (action === "reveal" && vaultAction.open && editDialog.open) displayKey(data.key);
    })) {
      if (vaultAction.open) vaultAction.close();
    } else if (!watchReady()) {
      watchStatus.textContent = vaultActionStatus.textContent;
      if (vaultAction.open) vaultAction.close();
      if (editDialog.open) editDialog.close();
      connectButton.focus();
    } else if (vaultAction.open) pin.focus();
  } finally {
    button.disabled = false;
  }
});
get("remove-staged").addEventListener("click", () => {
  const kept = new Set([...selected].map((index) => accounts[index]));
  const [removed] = accounts.splice(editing, 1);
  removed.key.fill(0);
  selected.clear();
  accounts.forEach((account, index) => {
    if (kept.has(account)) selected.add(index);
  });
  ++revision;
  editDialog.close();
  get("review").hidden = !accounts.length;
  render();
  get(accounts.length ? "review-title" : "backup-import").focus();
});
for (const [id, step] of [["move-up",-1],["move-down",1]]) {
  get(id).addEventListener("click", () => {
    get("edit").close();
    device("move", {index:editing, target:editing+step});
  });
}
get("delete").addEventListener("click", () => {
  get("edit").close();
  get("confirm-name").textContent = installed[editing].issuer;
  get("confirm").showModal();
});
get("confirm-form").addEventListener("submit", (event) => {
  event.preventDefault();
  get("confirm").close();
  device("delete", {index:editing});
});
