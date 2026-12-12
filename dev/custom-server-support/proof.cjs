'use strict';
// Executed by the real editor's --extensionTestsPath in an isolated profile.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const crypto = require('node:crypto');
const vscode = require('vscode');
const support = require('./extension.cjs');
const metadata = require('./package.json');

exports.run = async function () {
  const run = process.env.WORKING_AREA_SERVER_PROOF;
  if (!run) throw new Error('Set WORKING_AREA_SERVER_PROOF to an isolated profile run directory; never run against an owner profile');
  const state = new Map();
  const context = {
    extensionPath: path.join(run, 'server-extension'),
    globalState: { get: key => state.get(key), update: async (key, value) => value === undefined ? state.delete(key) : state.set(key, value) },
    globalStorageUri: vscode.Uri.file(path.join(run, 'extension-state')),
    subscriptions: []
  };
  const config = () => vscode.workspace.getConfiguration('remote.SSH');
  const checks = [];
  const check = (condition, name) => { assert.ok(condition, name); checks.push(name); };
  try {
    await config().update('connectionBackend', 'ssh2', vscode.ConfigurationTarget.Global);
    await config().update('localServerDownload', 'off', vscode.ConfigurationTarget.Global);
    await support.configure(context);
    check(config().get('connectionBackend') === 'native' && config().get('localServerDownload') === 'always', 'Real configuration enables native local transfer');
    check(config().get('serverValidation') === 'strict' && config().get('serverVersion') === 'match', 'Strict matching is retained');
    check(config().get('serverInstallPath')['*'] === '~/.vscodium-working-area-server', 'Custom remote data root is separate from stock');
    const template = config().get('serverDownloadUrlTemplate');
    const url = template.replace('${commit}', metadata.serverDistribution.commit).replace('${os}', 'linux').replace('${arch}', 'x64');
    const resource = vscode.Uri.parse(url);
    const downloaded = await vscode.commands.executeCommand('_workbench.downloadResource', resource);
    const digest = crypto.createHash('sha256').update(await fs.readFile(downloaded.fsPath)).digest('hex');
    check(digest === metadata.serverDistribution.archives['linux-x64'].sha256, 'Real workbench download command copies the matching local server archive');
    check(await fs.stat(resource.fsPath), 'Local source archive survives copy');
    await fs.unlink(downloaded.fsPath);
    const unsupported = vscode.Uri.parse(template.replace('${commit}', metadata.serverDistribution.commit).replace('${os}', 'linux').replace('${arch}', 'arm64'));
    await assert.rejects(() => vscode.commands.executeCommand('_workbench.downloadResource', unsupported));
    checks.push('Unsupported architecture fails instead of receiving x64');
    // A user edit after setup belongs to the user, while unchanged pre-existing settings restore cleanly.
    await config().update('connectionBackend', 'ssh2', vscode.ConfigurationTarget.Global);
    await support.restore(context);
    check(config().inspect('connectionBackend').globalValue === 'ssh2', 'Restore preserves subsequent user edits');
    check(config().inspect('localServerDownload').globalValue === 'off', 'Restore restores unchanged pre-existing setting values');
    check(config().inspect('serverDownloadUrlTemplate').globalValue === undefined && config().inspect('serverInstallPath').globalValue === undefined, 'Restore removes only owned settings originally absent');
    await config().update('serverInstallPath', { 'important-host': '/existing/server' }, vscode.ConfigurationTarget.Global);
    await assert.rejects(() => support.configure(context), /Existing remote.SSH.serverInstallPath/);
    check(config().get('serverInstallPath')['important-host'] === '/existing/server', 'Conflicting host-specific paths are not overwritten');
    await config().update('serverInstallPath', undefined, vscode.ConfigurationTarget.Global);
    const corrupt = path.join(run, 'corrupt');
    await fs.mkdir(path.join(corrupt, 'servers', metadata.serverDistribution.commit), { recursive: true });
    await fs.writeFile(path.join(corrupt, 'servers', metadata.serverDistribution.commit, 'linux-x64.tar.gz'), 'invalid archive');
    await assert.rejects(() => support.configure({ ...context, extensionPath: corrupt }), /checksum mismatch/);
    check(config().inspect('serverInstallPath').globalValue === undefined, 'Corrupted archive rejected before configuration changes');
    await fs.writeFile(path.join(run, 'proof-result.json'), JSON.stringify({ status: 'passed', checks, desktopVersion: vscode.version, limits: ['Local smoke only; SSH/SCP verified separately by the remote smoke', 'No Windows/macOS/ARM/Alpine server artifact supplied'] }, null, 2));
  } catch (error) {
    await fs.writeFile(path.join(run, 'proof-result.json'), JSON.stringify({ status: 'failed', checks, error: error.stack }, null, 2));
    throw error;
  } finally {
    for (const subscription of context.subscriptions) subscription.dispose();
  }
};
