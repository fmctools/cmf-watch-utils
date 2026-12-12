export async function prepareHostedIsolation({status, controls}, environment = globalThis) {
  const {location, history, navigator, document} = environment;
  if (!document.body.hasAttribute('data-hosted')) return true;
  const url = new URL(location.href);
  if (environment.crossOriginIsolated) {
    if (url.searchParams.has('isolation-reload')) {
      url.searchParams.delete('isolation-reload');
      history.replaceState(null, '', url);
    }
    return true;
  }
  controls.forEach(control => { control.disabled = true; });
  if (!navigator.serviceWorker || url.searchParams.has('isolation-reload')) {
    status('This browser could not start the emulator workers. Try a recent desktop version of Chrome or Edge.', true);
    return false;
  }
  status('Preparing browser emulation...');
  let reloading = false;
  const reload = () => {
    if (reloading) return;
    reloading = true;
    url.searchParams.set('isolation-reload', '1');
    location.replace(url);
  };
  navigator.serviceWorker.addEventListener('controllerchange', reload, {once: true});
  try {
    await navigator.serviceWorker.register('./isolation-worker.js');
    if (navigator.serviceWorker.controller) reload();
  } catch {
    navigator.serviceWorker.removeEventListener('controllerchange', reload);
    status('The browser blocked the emulator worker. Check that service workers are allowed for this site.', true);
  }
  return false;
}
