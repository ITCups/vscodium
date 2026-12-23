import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const { chromium } = createRequire(new URL('../vscode/package.json', import.meta.url))('playwright-core');

test('window menu takes clicks over a project header and returns them on dismissal', async t => {
	const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_EXECUTABLE });
	t.after(() => browser.close());
	const page = await browser.newPage();
	await page.setContent(`
		<div class="monaco-workbench windows">
			<div class="part titlebar" style="height:30px">
				<div class="titlebar-container"><div class="titlebar-left"><div class="menubar">
					<div class="menubar-menu-button open">Terminal
						<div class="menubar-menu-items-holder" style="top:30px;left:300px">
							<button style="width:240px;height:24px">New Terminal</button>
						</div>
					</div>
				</div></div></div>
			</div>
			<div class="native-multiplexer">
				<div class="multiplexer-tile-header" style="left:300px;top:30px;width:400px;--tile-header-height:32px">
					<button style="width:240px;height:24px">Project</button>
				</div>
			</div>
		</div>`);
	for (const path of ['base/browser/ui/menu/menubar.css', 'workbench/browser/parts/titlebar/media/titlebarpart.css', 'workbench/electron-browser/multiplexer/multiplexer.css']) {
		await page.addStyleTag({ path: fileURLToPath(new URL(`../vscode/src/vs/${path}`, import.meta.url)) });
	}
	const hit = () => page.evaluate(() => document.elementFromPoint(420, 42)?.textContent.trim());
	assert.equal(await hit(), 'New Terminal');
	await page.locator('.menubar-menu-items-holder').evaluate(menu => menu.remove());
	assert.equal(await hit(), 'Project');
	const menu = page.locator('.menubar-menu-button');
	await menu.evaluate(button => { button.style.visibility = 'visible'; });
	await page.locator('body').evaluate(body => body.classList.add('multiplexer-compact'));
	assert.equal(await menu.isVisible(), false, 'compact titlebar descendants must not cover the machine and project labels');
	await page.locator('body').evaluate(body => body.classList.remove('multiplexer-compact'));
	assert.equal(await menu.isVisible(), true);
});
