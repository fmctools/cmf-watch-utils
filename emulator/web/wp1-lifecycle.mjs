export function createWp1Lifecycle() {
  let previous = '', partial = '', phase = 'starting';
  return {
    get phase() { return phase; },
    read(log) {
      let added;
      if (log.startsWith(previous)) added = log.slice(previous.length);
      else {
        const anchor = previous.slice(-256), at = anchor ? log.lastIndexOf(anchor) : -1;
        if (at >= 0) added = log.slice(at + anchor.length);
        else { added = log; partial = ''; }
      }
      previous = log;
      const text = partial + added, end = text.lastIndexOf('\n');
      partial = text.slice(end + 1).slice(-4096);
      const before = phase;
      for (const event of text.slice(0, end + 1).matchAll(/\*\*\* Booting Zephyr OS build[^\n]*|system reboot, type[^\n]*|default_app:[^\n]*/g)) {
        if (event[0].startsWith('system reboot')) phase = 'restarting';
        else if (event[0].startsWith('default_app:')) phase = 'ready';
        else phase = 'starting';
      }
      return before === phase ? undefined : phase;
    }
  };
}
