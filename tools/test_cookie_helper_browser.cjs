// Uses only synthetic cookies in a fresh, disposable browser profile.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const http = require('node:http');
const crypto = require('node:crypto');
const {chromium} = require(process.env.COOLAPK_PLAYWRIGHT_PATH || 'playwright');

(async () => {
  const root = path.resolve(__dirname, '..');
  const extension = path.join(root, 'tools/cookie-helper');
  const profile = await fs.mkdtemp(path.join(os.tmpdir(), 'coolapk-helper-test-'));
  const errors = [];
  const externalRequests = [];
  const server = http.createServer(async (request, response) => {
    const pathname = new URL(request.url, 'http://localhost').pathname;
    const file = path.resolve(root, 'docs', '.' + (pathname === '/' ? '/index.html' : pathname));
    if (!file.startsWith(path.join(root, 'docs') + path.sep)) return response.writeHead(403).end();
    try {
      const data = await fs.readFile(file);
      const type = {'.html':'text/html', '.css':'text/css', '.js':'text/javascript', '.svg':'image/svg+xml'}[path.extname(file)] || 'application/octet-stream';
      response.writeHead(200, {'Content-Type':type}); response.end(data);
    } catch { response.writeHead(404).end(); }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  let context;
  try {
    context = await chromium.launchPersistentContext(profile, {
      headless:true, channel:'chromium',
      ...(process.env.COOLAPK_CHROMIUM_PATH ? {executablePath:process.env.COOLAPK_CHROMIUM_PATH} : {}),
      args:['--no-sandbox', `--disable-extensions-except=${extension}`, `--load-extension=${extension}`],
      ignoreDefaultArgs:['--disable-extensions'],
    });
    context.on('page', page => page.on('pageerror', error => errors.push(error.message)));
    context.on('request', request => {
      if (/^https?:/.test(request.url()) && !request.url().startsWith('http://127.0.0.1:')) externalRequests.push(request.url());
    });
    await context.route('https://**/*', route => route.abort());
    const extensionId = crypto.createHash('sha256').update(extension).digest('hex').slice(0,32).replace(/[0-9a-f]/g, c => String.fromCharCode(97 + parseInt(c,16)));
    const popup = await context.newPage();
    await popup.goto(`chrome-extension://${extensionId}/popup.html`);
    await popup.locator('#read').click();
    await popup.locator('#status[data-kind="error"]').waitFor();
    assert.match(await popup.locator('#status').innerText(), /未找到/);
    assert.equal(await popup.locator('#copy').isDisabled(), true);
    const synthetic = [
      {name:'SESSID', value:'synthetic-browser-session', httpOnly:true},
      {name:'uid', value:'12345'}, {name:'username', value:'%E6%B5%8B%E8%AF%95'},
      {name:'token', value:'synthetic-browser-token'},
    ].map(cookie => ({domain:'.coolapk.com', path:'/', secure:true, sameSite:'Lax', ...cookie}));
    await context.addCookies(synthetic.slice(0,3));
    await popup.locator('#read').click();
    await popup.locator('#status[data-kind="error"]').waitFor();
    assert.match(await popup.locator('#status').innerText(), /token/);
    await context.addCookies([synthetic[3]]);
    await popup.locator('#read').click();
    await popup.locator('#status[data-kind="ok"]').waitFor();
    assert.match(await popup.locator('#summary').innerText(), /1 个 HttpOnly/);
    assert.equal(await popup.locator('#result').isHidden(), true);
    assert.equal(await popup.locator('#result').inputValue(), '');
    await popup.locator('#reveal').click();
    const exported = await popup.locator('#result').inputValue();
    assert.ok(exported.includes('SESSID=synthetic-browser-session'));
    await popup.locator('#reveal').click();
    assert.equal(await popup.locator('#result').inputValue(), '');
    // Observe the value while still executing the browser's real clipboard call.
    await popup.evaluate(() => {
      const original = navigator.clipboard.writeText.bind(navigator.clipboard);
      navigator.clipboard.writeText = async text => { await original(text); window.testCopied = text; };
    });
    await popup.locator('#copy').click();
    await popup.waitForFunction(() => Boolean(window.testCopied));
    assert.equal(await popup.evaluate(() => window.testCopied), exported);
    const downloadPromise = popup.waitForEvent('download');
    await popup.locator('#download').click();
    const download = await downloadPromise;
    assert.equal(download.suggestedFilename(), 'coolapk-cookie.txt');
    assert.equal(await fs.readFile(await download.path(), 'utf8'), exported + '\n');
    await popup.locator('#source').selectOption('account');
    assert.equal(await popup.locator('#copy').isDisabled(), true);
    await popup.locator('#read').click();
    await popup.locator('#status[data-kind="ok"]').waitFor();
    await popup.locator('#clear').click();
    assert.equal(await popup.locator('#copy').isDisabled(), true);
    assert.equal(await popup.locator('#result').inputValue(), '');
    // A host-only login must not leak into a different source's export.
    await context.clearCookies();
    await context.addCookies(synthetic.map(cookie => ({...cookie, domain:'www.coolapk.com'})));
    await popup.locator('#read').click();
    await popup.locator('#status[data-kind="error"]').waitFor();
    assert.match(await popup.locator('#status').innerText(), /未找到/);

    const site = await context.newPage();
    const origin = `http://127.0.0.1:${server.address().port}`;
    await context.grantPermissions(['clipboard-read', 'clipboard-write'], {origin});
    await site.setViewportSize({width:1280,height:900});
    await site.goto(origin);
    await site.locator('#edge').click();
    assert.equal(await site.locator('#extensions-url').innerText(), 'edge://extensions/');
    await site.locator('#copy-url').click();
    await site.waitForFunction(() => document.getElementById('copy-url').textContent === '已复制');
    assert.equal(await site.evaluate(() => navigator.clipboard.readText()), 'edge://extensions/');
    await site.locator('#copy-command').click();
    await site.waitForFunction(() => document.getElementById('copy-command').textContent === '已复制');
    assert.match(await site.evaluate(() => navigator.clipboard.readText()), /scripts\/coolapk auth-import/);
    const zipPromise = site.waitForEvent('download');
    await site.locator('.hero-actions [download]').click();
    const zipDownload = await zipPromise;
    assert.deepEqual(await fs.readFile(await zipDownload.path()), await fs.readFile(path.join(root,'docs/downloads/coolapk-cookie-helper.zip')));
    for (const width of [1280,390]) {
      await site.setViewportSize({width,height:900});
      assert.equal(await site.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    }
    assert.deepEqual(errors, []);
    assert.deepEqual(externalRequests, []);
    console.log('PASS: Chromium HttpOnly, empty/partial sessions, reveal/hide, real clipboard, downloads, source isolation, page controls, desktop/mobile overflow; no external requests or JS errors.');
  } finally {
    if (context) await context.close();
    await new Promise(resolve => server.close(resolve));
    await fs.rm(profile, {recursive:true,force:true});
  }
})().catch(error => { console.error(error); process.exitCode=1; });
