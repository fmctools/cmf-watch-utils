import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createWp1Lifecycle } from '../web/wp1-lifecycle.mjs';

test('WP1 startup stays busy through the stock initialization reboot', () => {
  const s = createWp1Lifecycle(); let log = '*** Booting Zephyr OS build stock ***\n';
  assert.equal(s.read(log), undefined); assert.equal(s.phase, 'starting');
  log += 'system reboot, type 0x0!\n'; assert.equal(s.read(log), 'restarting');
  assert.equal(s.read(log), undefined);
  log += '*** Booting Zephyr OS build stock ***\n'; assert.equal(s.read(log), 'starting');
  log += 'default_app: launcher\n'; assert.equal(s.read(log), 'ready');
  log += 'default5.wfc missing\n'; assert.equal(s.read(log), undefined); assert.equal(s.phase, 'ready');
});

test('WP1 accepts split UART lines and rolling logs without replaying old boot events', () => {
  const s = createWp1Lifecycle(); let log = 'noise\nsystem re';
  assert.equal(s.read(log), undefined);
  log += 'boot, type 0x0!\n'; assert.equal(s.read(log), 'restarting');
  log += '*** Booting Zephyr OS build stock ***\ndefault_app: launcher\n' + 'x'.repeat(400) + '\n';
  assert.equal(s.read(log), 'ready');
  log = log.slice(100) + 'new activity\n'; assert.equal(s.read(log), undefined);
  log += 'system reboot, type 0x0!\n'; assert.equal(s.read(log), 'restarting');
});

test('WP1 handles a full startup in one read and re-synchronizes after an observation gap', () => {
  const s = createWp1Lifecycle();
  assert.equal(s.read('system reboot, type 0x0!\n*** Booting Zephyr OS build stock ***\ndefault_app: launcher\n'), 'ready');
  assert.equal(s.read('different log window\nsystem reboot, type 0x0!\n'), 'restarting');
});
