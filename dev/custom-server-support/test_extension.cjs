'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const fsp = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const Module = require('node:module');

const metadata = require('./package.json');
const distribution = metadata.serverDistribution;

function makeMockVscode(opts = {}) {
  const globalValues = new Map(Object.entries(opts.initialSettings || {}));
  const registered = new Map();
  const messages = { info: [], error: [] };
  let failOnKey = opts.failOnKey || null;
  let updateDelayMs = opts.updateDelayMs || 0;
  let sshVersion = opts.sshVersion === undefined ? (distribution.requiredSshExtensionVersion || '0.6.2') : opts.sshVersion;

  const vscode = {
    ConfigurationTarget: { Global: 1 },
    env: { appRoot: opts.appRoot },
    extensions: {
      getExtension(id) {
        if (id === 'jeanp413.open-remote-ssh' && sshVersion !== null) {
          return { packageJSON: { version: sshVersion } };
        }
        return undefined;
      }
    },
    workspace: {
      getConfiguration(section) {
        assert.equal(section, 'remote.SSH');
        return {
          inspect(key) {
            return { globalValue: globalValues.has(key) ? globalValues.get(key) : undefined };
          },
          get(key) {
            return globalValues.get(key);
          },
          async update(key, value) {
            if (updateDelayMs > 0) await new Promise(r => setTimeout(r, updateDelayMs));
            if (failOnKey && key === failOnKey) {
              throw new Error(`Simulated settings write error on ${key}`);
            }
            if (value === undefined) globalValues.delete(key);
            else globalValues.set(key, value);
          }
        };
      }
    },
    commands: {
      registerCommand(name, cb) {
        registered.set(name, cb);
        return { dispose() { registered.delete(name); } };
      }
    },
    window: {
      async showInformationMessage(msg) { messages.info.push(msg); },
      async showErrorMessage(msg) { messages.error.push(msg); }
    }
  };
  return {
    vscode,
    globalValues,
    registered,
    messages,
    setFailOnKey(k) { failOnKey = k; },
    setSshVersion(v) { sshVersion = v; }
  };
}

function loadExtensionWithMock(mockVscode) {
  const extPath = require.resolve('./extension.cjs');
  delete require.cache[extPath];
  const origLoad = Module._load;
  Module._load = function (request, parent, isMain) {
    if (request === 'vscode') return mockVscode;
    return origLoad.apply(this, arguments);
  };
  try {
    return require('./extension.cjs');
  } finally {
    Module._load = origLoad;
  }
}

async function setupFixture({ productVersion = distribution.desktopVersion, productCommit = distribution.commit, archiveBytes = null } = {}) {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'vscodium-ext-test-'));
  const appRoot = path.join(dir, 'app');
  const extensionPath = path.join(dir, 'ext');
  const globalStoragePath = path.join(dir, 'storage');
  await fsp.mkdir(appRoot, { recursive: true });
  await fsp.mkdir(path.join(extensionPath, 'servers', distribution.commit), { recursive: true });
  await fsp.mkdir(globalStoragePath, { recursive: true });
  await fsp.writeFile(path.join(appRoot, 'product.json'), JSON.stringify({ version: productVersion, commit: productCommit }));

  const archivePath = path.join(extensionPath, 'servers', distribution.commit, 'linux-x64.tar.gz');
  const realArchive = path.join(__dirname, '..', '..', distribution.archives['linux-x64'].source);
  if (archiveBytes !== null) {
    await fsp.writeFile(archivePath, archiveBytes);
  } else if (fs.existsSync(realArchive)) {
    await fsp.copyFile(realArchive, archivePath);
  } else {
    // Fallback: patch distribution checksum in test when local archive isn't built
    await fsp.writeFile(archivePath, 'synthetic-server-bytes');
  }
  const actualSha = crypto.createHash('sha256').update(await fsp.readFile(archivePath)).digest('hex');

  const state = new Map();
  const context = {
    extensionPath,
    globalStorageUri: { fsPath: globalStoragePath },
    globalState: {
      get: k => state.get(k),
      update: async (k, v) => (v === undefined ? state.delete(k) : state.set(k, v))
    },
    subscriptions: []
  };
  return { dir, appRoot, extensionPath, globalStoragePath, context, state, actualSha, cleanup: () => fsp.rm(dir, { recursive: true, force: true }) };
}

test('activate registers commands even when settings-backup.json seed is corrupt JSON', async () => {
  const fx = await setupFixture();
  try {
    await fsp.writeFile(path.join(fx.globalStoragePath, 'settings-backup.json'), '{truncated json');
    const mockEnv = makeMockVscode({ appRoot: fx.appRoot });
    const ext = loadExtensionWithMock(mockEnv.vscode);
    await ext.activate(fx.context);
    assert.ok(mockEnv.registered.has('workingAreaServer.configure'), 'configure command must register despite corrupt seed');
    assert.ok(mockEnv.registered.has('workingAreaServer.disable'), 'disable command must register despite corrupt seed');
    assert.equal(fx.state.get('previousSshSettings'), undefined);
  } finally {
    await fx.cleanup();
  }
});

test('activate imports valid settings-backup.json seed and unlinks it', async () => {
  const fx = await setupFixture();
  try {
    const seedPath = path.join(fx.globalStoragePath, 'settings-backup.json');
    const seedData = {
      previous: { connectionBackend: { present: true, value: 'ssh2' } },
      applied: { connectionBackend: 'native' }
    };
    await fsp.writeFile(seedPath, JSON.stringify(seedData));
    const mockEnv = makeMockVscode({ appRoot: fx.appRoot });
    const ext = loadExtensionWithMock(mockEnv.vscode);
    await ext.activate(fx.context);
    assert.deepEqual(fx.state.get('previousSshSettings'), seedData);
    assert.equal(fs.existsSync(seedPath), false);
  } finally {
    await fx.cleanup();
  }
});

test('validate rejects wrong SSH version, wrong desktop version/commit, and bad checksum', async () => {
  const fx = await setupFixture({ archiveBytes: 'corrupt' });
  try {
    const mockEnv = makeMockVscode({ appRoot: fx.appRoot, sshVersion: '0.6.1' });
    const ext = loadExtensionWithMock(mockEnv.vscode);
    await assert.rejects(() => ext.validate(fx.context), /Open Remote SSH/);

    mockEnv.setSshVersion(distribution.requiredSshExtensionVersion || '0.6.2');
    await fsp.writeFile(path.join(fx.appRoot, 'product.json'), JSON.stringify({ version: '0.0.0', commit: distribution.commit }));
    await assert.rejects(() => ext.validate(fx.context), /requires desktop/);

    await fsp.writeFile(path.join(fx.appRoot, 'product.json'), JSON.stringify({ version: distribution.desktopVersion, commit: distribution.commit }));
    await assert.rejects(() => ext.validate(fx.context), /checksum mismatch/);
  } finally {
    await fx.cleanup();
  }
});

test('configure + restore handles pre-existing unchanged values, absent values, user edits, and partial-write rollback without losing upgrade backup', async () => {
  const fx = await setupFixture();
  const origSha = distribution.archives['linux-x64'].sha256;
  distribution.archives['linux-x64'].sha256 = fx.actualSha;
  try {
    const mockEnv = makeMockVscode({
      appRoot: fx.appRoot,
      initialSettings: {
        connectionBackend: 'ssh2',
        localServerDownload: 'off'
      }
    });
    const ext = loadExtensionWithMock(mockEnv.vscode);

    // First configure succeeds
    await ext.configure(fx.context);
    assert.equal(mockEnv.globalValues.get('connectionBackend'), 'native');
    assert.equal(mockEnv.globalValues.get('localServerDownload'), 'always');
    const savedBackup = fx.state.get('previousSshSettings');
    assert.equal(savedBackup.previous.connectionBackend.value, 'ssh2');
    assert.equal(savedBackup.previous.localServerDownload.value, 'off');
    assert.equal(savedBackup.previous.serverDownloadUrlTemplate.present, false);

    // Simulate failed upgrade write mid-loop: original error surfaces AND pre-upgrade backup survives
    mockEnv.setFailOnKey('serverValidation');
    await assert.rejects(() => ext.configure(fx.context), /Simulated settings write error on serverValidation/);
    assert.deepEqual(fx.state.get('previousSshSettings'), savedBackup, 'Pre-upgrade backup must not be cleared on failed upgrade');
    mockEnv.setFailOnKey(null);

    // User edits connectionBackend after configure, leaves localServerDownload unchanged
    mockEnv.globalValues.set('connectionBackend', 'custom-user-backend');
    await ext.restore(fx.context);
    assert.equal(mockEnv.globalValues.get('connectionBackend'), 'custom-user-backend', 'Subsequent user edit must be preserved');
    assert.equal(mockEnv.globalValues.get('localServerDownload'), 'off', 'Unchanged pre-existing setting must restore to original value');
    assert.equal(mockEnv.globalValues.has('serverDownloadUrlTemplate'), false, 'Originally absent setting must be removed');
    assert.equal(mockEnv.globalValues.has('serverInstallPath'), false);
    assert.equal(fx.state.get('previousSshSettings'), undefined);
  } finally {
    distribution.archives['linux-x64'].sha256 = origSha;
    await fx.cleanup();
  }
});

test('concurrent configure and restore calls serialize cleanly without interleaving', async () => {
  const fx = await setupFixture();
  const origSha = distribution.archives['linux-x64'].sha256;
  distribution.archives['linux-x64'].sha256 = fx.actualSha;
  try {
    const mockEnv = makeMockVscode({
      appRoot: fx.appRoot,
      initialSettings: { connectionBackend: 'ssh2' },
      updateDelayMs: 5
    });
    const ext = loadExtensionWithMock(mockEnv.vscode);
    await Promise.all([ext.configure(fx.context), ext.restore(fx.context)]);
    // Because restore serialized AFTER configure, original value is cleanly restored
    assert.equal(mockEnv.globalValues.get('connectionBackend'), 'ssh2');
    assert.equal(fx.state.get('previousSshSettings'), undefined);
  } finally {
    distribution.archives['linux-x64'].sha256 = origSha;
    await fx.cleanup();
  }
});
