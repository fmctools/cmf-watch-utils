import {validateWp1App} from './wp1-app-storage.mjs';

export function setupWp1Apps(report, changed) {
  const input = document.getElementById('apps-files');
  const list = document.getElementById('apps-selection');
  const files = [];
  const names = new WeakMap();
  const render = () => {
    list.replaceChildren();
    files.forEach((file, index) => {
      const item = document.createElement('li');
      const name = document.createElement('span');
      name.textContent = names.get(file) || file.name;
      name.title = file.name;
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.textContent = '×';
      remove.setAttribute('aria-label', 'Remove ' + name.textContent);
      remove.onclick = () => { files.splice(index, 1); render(); changed(); };
      item.append(name, remove); list.append(item);
    });
  };
  async function add(selected) {
    const pending = await Promise.all(selected.map(async file => {
      if (file.size > 88160 || file.size < 64) throw Error(file.name + ': choose a Watch Pro canvas API 1.0 package up to 16 KiB of code plus an optional standard app icon.');
      const bytes = validateWp1App(new Uint8Array(await file.arrayBuffer()));
      const name = new TextDecoder().decode(bytes.subarray(8, 32)).replace(/\0.*$/, '');
      names.set(file, name);
      return file;
    }));
    const next = files.slice();
    for (const file of pending) {
      const at = next.findIndex(existing => names.get(existing) === names.get(file));
      if (at < 0) next.push(file); else next[at] = file;
    }
    if (next.length > 16) throw Error('Select at most sixteen Watch Pro apps.');
    files.splice(0, files.length, ...next);
    render(); changed();
  }
  input.onchange = async () => {
    const selected = [...input.files]; input.value = '';
    try {
      await add(selected);
      input.removeAttribute('aria-invalid');
      report('Apps selected. Choose Apply and restart to install them in the virtual watch.');
    } catch (error) {
      input.setAttribute('aria-invalid', 'true');
      report(error.message, true);
    }
  };
  return {
    get files() { return files.slice(); },
    restore: selected => add(selected),
    packages: () => Promise.all(files.map(async file => validateWp1App(new Uint8Array(await file.arrayBuffer())))),
  };
}
