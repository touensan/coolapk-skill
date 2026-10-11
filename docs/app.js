'use strict';
const byId = id => document.getElementById(id);
function selectBrowser(browser) {
  for (const id of ['chrome', 'edge']) byId(id).setAttribute('aria-pressed', String(id === browser));
  byId('extensions-url').textContent = `${browser}://extensions/`;
  byId('load-label').textContent = browser === 'edge' ? '「加载解压缩的扩展」' : '「加载已解压的扩展程序」';
}
for (const id of ['chrome', 'edge']) byId(id).addEventListener('click', () => selectBrowser(id));
if (/Edg\//.test(navigator.userAgent)) selectBrowser('edge');
async function copyText(text, button, success) {
  try {
    await navigator.clipboard.writeText(text);
    const original = button.textContent;
    button.textContent = '已复制';
    byId('page-status').textContent = success;
    setTimeout(() => { button.textContent = original; }, 1800);
  } catch {
    byId('page-status').textContent = '浏览器未允许复制，请选中页面上的文字手动复制。';
  }
}
byId('copy-url').addEventListener('click', event => copyText(byId('extensions-url').textContent, event.currentTarget, '地址已复制，请粘贴到浏览器地址栏打开。'));
byId('copy-command').addEventListener('click', event => copyText(byId('command').textContent, event.currentTarget, '命令已复制，请先把文件路径替换为实际下载位置。'));
