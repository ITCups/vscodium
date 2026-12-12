'use strict';
const vscode = require('vscode');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { pathToFileURL } = require('node:url');
const distribution = require('./package.json').serverDistribution;
const requiredSshVersion = distribution.requiredSshExtensionVersion || '0.6.2';
const backupKey = 'previousSshSettings';
let operationChain = Promise.resolve();

function serialize(fn) {
  const next = operationChain.then(fn, fn);
  operationChain = next.then(() => undefined, () => undefined);
  return next;
}

function settings(extensionPath) {
  const base = pathToFileURL(path.join(extensionPath, 'servers')).href;
  return {
    ...distribution.sshSettings,
    serverDownloadUrlTemplate: `${base}/\${commit}/\${os}-\${arch}.tar.gz`
  };
}

async function validate(context) {
  const ssh = vscode.extensions.getExtension('jeanp413.open-remote-ssh');
  if (ssh?.packageJSON.version !== requiredSshVersion) throw new Error(`This package requires the verified Open Remote SSH ${requiredSshVersion} native transfer implementation.`);
  const product = JSON.parse(await fs.promises.readFile(path.join(vscode.env.appRoot, 'product.json'), 'utf8'));
  if (product.version !== distribution.desktopVersion || product.commit !== distribution.commit) {
    throw new Error(`This server requires desktop ${distribution.desktopVersion} / ${distribution.commit}; this desktop is ${product.version} / ${product.commit}. Install its matching server package instead.`);
  }
  for (const [platform, archive] of Object.entries(distribution.archives)) {
    const hash = createHash('sha256');
    for await (const chunk of fs.createReadStream(path.join(context.extensionPath, 'servers', distribution.commit, `${platform}.tar.gz`))) hash.update(chunk);
    if (hash.digest('hex') !== archive.sha256) throw new Error(`Bundled ${platform} server checksum mismatch. Reinstall the server package.`);
  }
}

function equal(a, b) { return JSON.stringify(a) === JSON.stringify(b); }

async function configureImpl(context) {
  await validate(context);
  const config = vscode.workspace.getConfiguration('remote.SSH');
  const desired = settings(context.extensionPath);
  const currentBackup = context.globalState.get(backupKey);
  // Refuse to discard host-specific paths: they may point at an unrelated running server.
  const paths = config.inspect('serverInstallPath')?.globalValue;
  if (paths && Object.keys(paths).length && !equal(paths, desired.serverInstallPath)) {
    throw new Error('Existing remote.SSH.serverInstallPath overrides must be reviewed before enabling the isolated Working Area server. No SSH settings changed.');
  }
  const previousValues = {};
  for (const key of Object.keys(desired)) {
    const value = config.inspect(key)?.globalValue;
    previousValues[key] = value === undefined ? { present: false } : { present: true, value };
  }
  const nextBackup = currentBackup
    ? { ...currentBackup, applied: desired }
    : { previous: previousValues, applied: desired };
  await context.globalState.update(backupKey, nextBackup);
  const writtenKeys = [];
  try {
    for (const [key, value] of Object.entries(desired)) {
      await config.update(key, value, vscode.ConfigurationTarget.Global);
      writtenKeys.push(key);
    }
  } catch (error) {
    // Best-effort revert only keys modified during this attempt without discarding
    // an existing pre-upgrade restore point or masking the original failure.
    for (const key of writtenKeys.reverse()) {
      try {
        const prior = previousValues[key];
        await config.update(key, prior.present ? prior.value : undefined, vscode.ConfigurationTarget.Global);
      } catch { /* preserve original error */ }
    }
    try {
      await context.globalState.update(backupKey, currentBackup);
    } catch { /* preserve original error */ }
    throw error;
  }
}

async function restoreImpl(context) {
  const backup = context.globalState.get(backupKey);
  if (!backup) return;
  const config = vscode.workspace.getConfiguration('remote.SSH');
  for (const [key, old] of Object.entries(backup.previous)) {
    // Never overwrite a subsequent user edit.
    if (equal(config.inspect(key)?.globalValue, backup.applied[key])) {
      await config.update(key, old.present ? old.value : undefined, vscode.ConfigurationTarget.Global);
    }
  }
  await context.globalState.update(backupKey, undefined);
}

function configure(context) { return serialize(() => configureImpl(context)); }
function restore(context) { return serialize(() => restoreImpl(context)); }

async function activate(context) {
  const command = (name, action) => vscode.commands.registerCommand(name, async () => {
    try {
      await action(context);
      await vscode.window.showInformationMessage(name.endsWith('configure')
        ? 'Offline Remote SSH configured for Linux x64. Missing servers will be copied from this desktop into ~/.vscodium-working-area-server. Reconnect normally.'
        : 'Previous SSH settings restored where unchanged. Remote installations were retained.');
    } catch (error) {
      await vscode.window.showErrorMessage(`Working Area Server: ${error.message}`);
      throw error;
    }
  });
  context.subscriptions.push(command('workingAreaServer.configure', configure), command('workingAreaServer.disable', restore));
  // Import any install-seeded restore point after commands are registered so a
  // corrupt or locked seed file never prevents configure/disable registration.
  const seed = path.join(context.globalStorageUri.fsPath, 'settings-backup.json');
  if (!context.globalState.get(backupKey)) {
    try {
      const backup = JSON.parse(await fs.promises.readFile(seed, 'utf8'));
      if (backup && typeof backup === 'object' && backup.previous && backup.applied) {
        await context.globalState.update(backupKey, backup);
        try { await fs.promises.unlink(seed); } catch { /* leave seed if locked; globalState now owns it */ }
      }
    } catch (error) {
      if (error?.code !== 'ENOENT') {
        console.error('Working Area Server: ignoring invalid settings-backup.json seed:', error.message || error);
      }
    }
  }
  // Installation itself is not consent to change SSH settings in another editor/profile.
}

module.exports = { activate, settings, configure, restore, validate };
