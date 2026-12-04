'use strict';
const vscode = require('vscode');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { pathToFileURL } = require('node:url');
const distribution = require('./package.json').serverDistribution;
const backupKey = 'previousSshSettings';

function settings(extensionPath) {
  const base = pathToFileURL(path.join(extensionPath, 'servers')).href;
  return {
    ...distribution.sshSettings,
    serverDownloadUrlTemplate: `${base}/\${commit}/\${os}-\${arch}.tar.gz`
  };
}

async function validate(context) {
  const ssh = vscode.extensions.getExtension('jeanp413.open-remote-ssh');
  if (ssh?.packageJSON.version !== '0.6.2') throw new Error('This package requires the verified Open Remote SSH 0.6.2 native transfer implementation.');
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

async function configure(context) {
  await validate(context);
  const config = vscode.workspace.getConfiguration('remote.SSH');
  const desired = settings(context.extensionPath);
  const currentBackup = context.globalState.get(backupKey);
  // Refuse to discard host-specific paths: they may point at an unrelated running server.
  const paths = config.inspect('serverInstallPath')?.globalValue;
  if (paths && Object.keys(paths).length && !equal(paths, desired.serverInstallPath)) {
    throw new Error('Existing remote.SSH.serverInstallPath overrides must be reviewed before enabling the isolated Working Area server. No SSH settings changed.');
  }
  if (!currentBackup) {
    const previous = {};
    for (const key of Object.keys(desired)) {
      const value = config.inspect(key)?.globalValue;
      previous[key] = value === undefined ? { present: false } : { present: true, value };
    }
    await context.globalState.update(backupKey, { previous, applied: desired });
  } else {
    // Keep the original restore point across package upgrades.
    await context.globalState.update(backupKey, { ...currentBackup, applied: desired });
  }
  try {
    for (const [key, value] of Object.entries(desired)) await config.update(key, value, vscode.ConfigurationTarget.Global);
  } catch (error) {
    await restore(context);
    throw error;
  }
}

async function restore(context) {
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

async function activate(context) {
  const seed = path.join(context.globalStorageUri.fsPath, 'settings-backup.json');
  if (!context.globalState.get(backupKey)) {
    try {
      const backup = JSON.parse(await fs.promises.readFile(seed, 'utf8'));
      await context.globalState.update(backupKey, backup);
      await fs.promises.unlink(seed);
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
    }
  }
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
  // Installation itself is not consent to change SSH settings in another editor/profile.
}

module.exports = { activate, settings, configure, restore, validate };
