/*---------------------------------------------------------------------------------------------
 *  Copyright (c) VSCodium. All rights reserved.
 *  Licensed under the MIT License. See License.txt in the project root for license information.
 *--------------------------------------------------------------------------------------------*/

import { app, BrowserWindow, WebContentsView, ipcMain } from 'electron';
import assert from 'node:assert';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const OUT_DIR = process.env.MULTIPLEXER_VERIFY_OUT_DIR;
const VSCODE_DIR = process.env.MULTIPLEXER_VERIFY_VSCODE_DIR;
if (!OUT_DIR || !VSCODE_DIR) {
	throw new Error('Missing MULTIPLEXER_VERIFY_OUT_DIR or MULTIPLEXER_VERIFY_VSCODE_DIR');
}
const VSCODE_OUT = path.join(VSCODE_DIR, 'out');

function makeTileHtml(label, sidebarColor, editorColor, headerColor) {
	return 'data:text/html;charset=utf-8,' + encodeURIComponent(`<!doctype html>
<html>
<head><style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { width: 100%; height: 100%; overflow: hidden; font-family: sans-serif; color: #fff; background: #282a37; }
  html.transparent-gap, body.transparent-gap { background: transparent !important; }
  .titlebar { position: fixed; top: 0; left: 0; right: 0; height: 36px; background: ${sidebarColor}; padding: 8px; font-weight: bold; }
  .sidebar { position: fixed; top: 36px; left: 0; width: 240px; bottom: 0; background: ${sidebarColor}; padding: 12px; }
  .editor { position: fixed; background: ${editorColor}; border: 2px solid #fff; display: flex; flex-direction: column; }
  .header { height: 30px; background: ${headerColor}; padding: 4px 8px; font-weight: bold; }
  .cols { display: flex; flex: 1; }
  .col1 { flex: 1; background: ${editorColor}; padding: 10px; }
  .col2 { flex: 1; background: #553388; padding: 10px; }
  body.compact .titlebar, body.compact .sidebar { visibility: hidden !important; }
</style></head>
<body>
  <div class="titlebar">TITLEBAR: ${label}</div>
  <div class="sidebar">SIDEBAR: ${label}</div>
  <div class="editor" id="ed">
    <div class="header">TILE: ${label}</div>
    <div class="cols"><div class="col1">LEFT: ${label}</div><div class="col2">RIGHT: ${label}</div></div>
  </div>
  <script>
    window.setPres = (active, rect) => {
      document.body.classList.toggle('compact', !active);
      document.documentElement.classList.toggle('transparent-gap', active);
      document.body.classList.toggle('transparent-gap', active);
      const ed = document.getElementById('ed');
      ed.style.left = rect.x + 'px';
      ed.style.top = rect.y + 'px';
      ed.style.width = rect.width + 'px';
      ed.style.height = rect.height + 'px';
    };
  </script>
</body>
</html>`);
}

const wait = ms => new Promise(r => setTimeout(r, ms));
async function until(pred, label, timeoutMs = 4000) {
	const end = Date.now() + timeoutMs;
	while (Date.now() < end) {
		const v = pred();
		if (v) { return v; }
		await wait(8);
	}
	throw new Error('Timeout waiting for: ' + label);
}

async function run() {
	const report = { unit: null, compositor: null };

	// 1. Execute compiled electron-main unit suite (multiplexerOverlay.test.js)
	const Mocha = require(path.join(VSCODE_DIR, 'node_modules/mocha'));
	const mocha = new Mocha({ ui: 'tdd', reporter: 'json' });
	mocha.suite.emit('pre-require', globalThis, 'multiplexer-overlay-unit', mocha);
	await import(pathToFileURL(path.join(VSCODE_OUT, 'vs/platform/multiplexer/test/electron-main/multiplexerOverlay.test.js')).href);
	const failedTests = [];
	const unitStats = await new Promise(resolve => {
		const runner = mocha.run(failures => resolve({ failures, passes: runner.stats.passes, tests: runner.stats.tests, failedTests }));
		runner.on('fail', (test, err) => failedTests.push({ title: test.fullTitle(), message: err?.message }));
	});
	report.unit = unitStats;
	assert.strictEqual(unitStats.failures, 0, `Unit test failures: ${JSON.stringify(failedTests)}`);

	// 2. Real Electron BrowserWindow + REAL compiled MultiplexerWindow + WebContentsTransitionCover proof
	const { MultiplexerWindow } = await import(pathToFileURL(path.join(VSCODE_OUT, 'vs/platform/multiplexer/electron-main/multiplexerWindow.js')).href);
	const { insertTileAtDropTarget } = await import(pathToFileURL(path.join(VSCODE_OUT, 'vs/platform/multiplexer/common/multiplexerLayout.js')).href);
	const { Emitter, Event } = await import(pathToFileURL(path.join(VSCODE_OUT, 'vs/base/common/event.js')).href);
	const { URI } = await import(pathToFileURL(path.join(VSCODE_OUT, 'vs/base/common/uri.js')).href);

	const win = new BrowserWindow({
		width: 1000, height: 700, show: false, backgroundColor: '#252525', frame: false,
		webPreferences: { sandbox: true, contextIsolation: true }
	});
	// Second show bypasses STARTF_USESHOWWINDOW=SW_HIDE on the isolated private desktop
	win.show();
	win.show();
	const hwndBuf = win.getNativeWindowHandle();
	const hwnd = hwndBuf.length >= 8 ? Number(hwndBuf.readBigUInt64LE(0)) : hwndBuf.readUInt32LE(0);
	fs.writeFileSync(path.join(OUT_DIR, 'hwnd.txt'), String(hwnd));

	const [contentW, contentH] = win.getContentSize();
	const host = { win, onDidClose: Event.None, getWebContents: () => undefined };
	// No coverFactory override -> exercises production WebContentsTransitionCover
	const mw = new MultiplexerWindow(host, {}, '#282a37');

	let holdAcks = false;
	async function createRealTile(id, sidebarColor, editorColor, headerColor, addImmediately = true) {
		const view = new WebContentsView({ webPreferences: { sandbox: true, contextIsolation: true, backgroundThrottling: false } });
		view.setBackgroundColor('#282a37');
		await view.webContents.loadURL(makeTileHtml(id, sidebarColor, editorColor, headerColor));
		const close = new Emitter();
		const destroy = new Emitter();
		const load = new Emitter();
		let lastPres;
		const applyPres = async pres => {
			await view.webContents.executeJavaScript(`window.setPres(${JSON.stringify(pres.active)}, ${JSON.stringify(pres.bounds)})`);
			if (typeof pres.generation === 'number') {
				ipcMain.emit('vscode:multiplexerPresentationReady', { sender: view.webContents }, pres.generation);
			}
		};
		const descriptor = { id, content: { kind: 'project' }, runtimeTarget: { id, label: id, workspace: URI.file('/' + id) } };
		const runtime = {
			isReady: true,
			descriptor,
			view,
			getWebContents: () => view.webContents,
			matches: sender => sender === view.webContents,
			onDidClose: close.event,
			onDidDestroy: destroy.event,
			onWillLoad: load.event,
			onDidChangeProfile: Event.None,
			setPresentation: pres => {
				lastPres = pres;
				if (!holdAcks) { void applyPres(pres); }
			},
			setTransparentBackground: t => view.setBackgroundColor(t ? '#00000000' : '#282a37'),
			setBackgroundColor: c => view.setBackgroundColor(c),
			dispose: () => {
				if (!win.isDestroyed()) { try { win.contentView.removeChildView(view); } catch { /* ignore */ } }
				close.fire();
				if (!view.webContents.isDestroyed()) { view.webContents.close({ waitForBeforeUnload: false }); }
			}
		};
		if (addImmediately) { mw.addTile(runtime); }
		return { id, descriptor, view, runtime, getLastPres: () => lastPres, flushPres: () => lastPres ? applyPres(lastPres) : Promise.resolve() };
	}

	// Build exact 3-tile split layout from the reported regression:
	//   Left column:  A (top-left, 380x332) + B (bottom-left, 380x332)
	//   Right column: C (full-height right, 380x664)
	const tileA = await createRealTile('A-top-left', '#223366', '#cc2222', '#aa0000', true);
	const tileC = await createRealTile('C-right-tall', '#662266', '#2222cc', '#0000aa', true);
	mw.activate('A-top-left');
	const tileB = await createRealTile('B-bottom-left', '#226633', '#22aa22', '#008800', false);
	mw.setLayout(insertTileAtDropTarget(mw.layoutState, tileB.descriptor, { kind: 'pane-edge', paneId: 'A-top-left', direction: 'down' }));
	mw.addTile(tileB.runtime);

	mw.activate('A-top-left');
	await wait(150);
	ipcMain.emit('vscode:multiplexerChrome', { sender: tileA.view.webContents }, { x: 240, y: 36, width: contentW - 240, height: contentH - 36 }, 240);
	await wait(300);

	async function snapStage(name) {
		const ackFile = path.join(OUT_DIR, `ack_${name}.txt`);
		if (fs.existsSync(ackFile)) { fs.unlinkSync(ackFile); }
		fs.writeFileSync(path.join(OUT_DIR, 'stage.txt'), name);
		await until(() => fs.existsSync(ackFile), `capture ack ${name}`, 3000);
	}

	await snapStage('0_steady_A');

	// Transition 1: A (top-left) -> C (full-height right)
	// Verifies Flash A (no empty dark hole in C during expanding) and Flash C (no stale A sidebar in A during shrinking)
	holdAcks = true;
	mw.activate('C-right-tall');
	await until(() => tileC.view.getBounds().width === contentW && win.contentView.children.length >= 4, 'expanding A->C');
	await snapStage('1_A_to_C_expanding_mid');

	await tileC.flushPres();
	await until(() => tileA.view.getBounds().width < contentW && win.contentView.children.length === 4, 'shrinking A->C');
	await snapStage('2_A_to_C_shrinking_mid');

	await tileA.flushPres();
	await until(() => win.contentView.children.length === 3, 'steady C after A->C');
	await wait(80);
	await snapStage('3_steady_C');

	// Transition 2: C (full-height right) -> A (top-left)
	// Verifies Flash B (no left-shifted / right-half-dark content in A during expanding)
	mw.activate('A-top-left');
	await until(() => tileA.view.getBounds().width === contentW && win.contentView.children.length >= 4, 'expanding C->A');
	await snapStage('4_C_to_A_expanding_mid');

	await tileA.flushPres();
	await until(() => tileC.view.getBounds().width < contentW && win.contentView.children.length === 4, 'shrinking C->A');
	await tileC.flushPres();
	await until(() => win.contentView.children.length === 3, 'steady A after C->A');

	// Switch to B (bottom-left) cleanly to set up Transition 3
	holdAcks = false;
	mw.activate('B-bottom-left');
	await until(() => tileB.view.getBounds().width === contentW && tileA.view.getBounds().width < contentW && win.contentView.children.length === 3, 'steady B');
	await wait(120);
	await snapStage('5_steady_B');

	// Transition 3: B (bottom-left, y=368..700) -> C (full-height right, y=36..700)
	// Verifies clamped paintToRect renders BOTH top and bottom halves of tall C with zero offscreen unrasterized strip
	holdAcks = true;
	mw.activate('C-right-tall');
	await until(() => tileC.view.getBounds().width === contentW && win.contentView.children.length >= 4, 'expanding B->C');
	await snapStage('6_B_to_C_expanding_mid');

	await tileC.flushPres();
	await until(() => tileB.view.getBounds().width < contentW && win.contentView.children.length === 4, 'shrinking B->C');
	await snapStage('7_B_to_C_shrinking_mid');

	await tileB.flushPres();
	await until(() => win.contentView.children.length === 3, 'steady C final');

	report.compositor = {
		contentSize: [contentW, contentH],
		finalChildrenCount: win.contentView.children.length,
		bounds: {
			A: tileA.view.getBounds(),
			B: tileB.view.getBounds(),
			C: tileC.view.getBounds()
		}
	};

	mw.dispose();
	assert.strictEqual(win.contentView.children.length, 0, 'dispose removes all tile and cover views');
	fs.writeFileSync(path.join(OUT_DIR, 'verify_report.json'), JSON.stringify(report, null, 2));
	fs.writeFileSync(path.join(OUT_DIR, 'stage.txt'), 'done');
	await wait(100);
	app.quit();
}

app.whenReady().then(run).catch(err => {
	fs.writeFileSync(path.join(OUT_DIR, 'verify_report.json'), JSON.stringify({ error: String(err), stack: err?.stack }, null, 2));
	fs.writeFileSync(path.join(OUT_DIR, 'stage.txt'), 'done');
	app.quit();
});
