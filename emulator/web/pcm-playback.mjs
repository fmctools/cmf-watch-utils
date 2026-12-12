import { speakerSlice } from './speaker.mjs';
export function setupPcmPlayback(control, getRuntime, running) {
  let context,
    gain,
    cursor,
    epoch,
    scheduledUntil = 0,
    changed = 0,
    version,
    packet;
  function unlock() {
    if (!control.checked) return;
    try {
      if (!context) {
        context = new AudioContext({ latencyHint: 'interactive' });
        gain = context.createGain();
        gain.connect(context.destination);
      }
      gain.gain.value = 1;
      if (context.state === 'suspended') context.resume().catch(() => {});
    } catch {
      control.checked = false;
    }
  }
  control.addEventListener('change', () => {
    if (control.checked) unlock();
    else if (gain) gain.gain.value = 0;
  });
  window.addEventListener('pointerup', unlock, { capture: true, passive: true });
  window.addEventListener('keydown', unlock, { capture: true, passive: true });
  return {
    tick() {
      const runtime = getRuntime();
      if (!runtime || !running()) return;
      try {
        const stat = runtime.FS.stat('/watch/speaker.pcm'),
          key = `${stat.ino}:${stat.mtime.getTime()}`;
        if (key !== version) {
          const bytes = runtime.FS.readFile('/watch/speaker.pcm');
          if (bytes.length < 12 || bytes.length % 2) return;
          const data = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
          packet = {
            data,
            rate: data.getUint32(0, true),
            end: data.getUint32(4, true),
            epoch: data.getUint32(8, true)
          };
          packet.first = packet.end - (bytes.length - 12) / 2;
          changed = performance.now();
          version = key;
        }
        if (!packet || !packet.rate || packet.first < 0) return;
        if (!control.checked || context?.state !== 'running') {
          cursor = packet.end;
          return;
        }
        if (epoch !== packet.epoch) {
          epoch = packet.epoch;
          cursor = undefined;
          scheduledUntil = 0;
        }
        const slice = speakerSlice({
          ...packet,
          cursor,
          now: context.currentTime,
          scheduledUntil,
          delay: 0.25,
          flush: performance.now() - changed > 140
        });
        if (!slice) return;
        const buffer = context.createBuffer(1, slice.length, packet.rate),
          samples = buffer.getChannelData(0);
        for (let i = 0; i < slice.length; i++)
          samples[i] = packet.data.getInt16(12 + 2 * (slice.start - packet.first + i), true) / 32768;
        const source = context.createBufferSource();
        source.buffer = buffer;
        source.connect(gain);
        source.start(slice.when);
        scheduledUntil = slice.when + slice.length / packet.rate;
        cursor = slice.start + slice.length;
      } catch (error) {
        if (error.name !== 'ErrnoError') {
          control.checked = false;
          if (gain) gain.gain.value = 0;
        }
      }
    }
  };
}
