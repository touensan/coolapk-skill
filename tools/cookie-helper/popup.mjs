import { SOURCES, prepareCookies } from './cookies.mjs';

const el = id => document.getElementById(id);
let header = '';
let revision = 0;
let downloadUrl;

function status(message, kind = '') {
  el('status').textContent = message;
  el('status').dataset.kind = kind;
}

function clearResult() {
  revision++;
  header = '';
  if (downloadUrl) URL.revokeObjectURL(downloadUrl);
  downloadUrl = undefined;
  el('fields').replaceChildren();
  el('summary').textContent = '';
  el('result').value = '';
  el('result').hidden = true;
  el('reveal').textContent = '显示内容';
  el('reveal').setAttribute('aria-expanded', 'false');
  for (const id of ['copy', 'download', 'reveal', 'clear']) el(id).disabled = true;
}

el('read').addEventListener('click', async () => {
  clearResult();
  const current = revision;
  el('read').disabled = true;
  status('正在读取本地会话…');
  try {
    const url = SOURCES[el('source').value];
    if (!url) throw new Error('Unknown source');
    const cookies = await chrome.cookies.getAll({ url });
    if (current !== revision) return;
    const result = prepareCookies(cookies);
    for (const field of result.fields) {
      const item = document.createElement('li');
      item.textContent = `${field.present ? '✓' : '缺少'} ${field.name}`;
      item.dataset.present = String(field.present);
      el('fields').append(item);
    }
    el('clear').disabled = false;
    if (!result.count) {
      status('未找到登录 Cookie。请在当前浏览器的普通窗口登录酷安，访问一次主站，再重新读取。', 'error');
    } else if (result.conflicts.length) {
      status('发现同名 Cookie 冲突。请退出酷安并重新登录，或切换读取来源后再试。', 'error');
    } else if (result.missing.length) {
      status(`登录字段不完整，缺少 ${result.missing.join('、')}。请登录后访问酷安主站，或切换读取来源。`, 'error');
    } else {
      header = result.header;
      for (const id of ['copy', 'download', 'reveal']) el(id).disabled = false;
      status('读取成功，可以复制或下载。', 'ok');
    }
    el('summary').textContent = `共 ${result.count} 个字段，含 ${result.httpOnlyCount} 个 HttpOnly。仅检查字段，账号有效性由 Skill 校验。`;
  } catch {
    if (current !== revision) return;
    clearResult();
    status('读取失败。请检查扩展的酷安站点访问权限，然后重试。', 'error');
  } finally {
    el('read').disabled = false;
  }
});

el('source').addEventListener('change', () => {
  clearResult();
  status('已切换来源，请重新读取。');
});

el('copy').addEventListener('click', async () => {
  if (!header) return;
  const current = revision;
  try {
    await navigator.clipboard.writeText(header);
    if (current === revision) status('已复制。可粘贴到你本地的 Cookie 文件中。', 'ok');
  } catch {
    if (current === revision) status('复制未获许可，请下载 .txt，或显示内容后手动复制。', 'error');
  }
});

el('download').addEventListener('click', () => {
  if (!header) return;
  if (downloadUrl) URL.revokeObjectURL(downloadUrl);
  downloadUrl = URL.createObjectURL(new Blob([header + '\n'], { type: 'text/plain;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = downloadUrl;
  link.download = 'coolapk-cookie.txt';
  link.click();
  status('已发起下载 coolapk-cookie.txt，请检查浏览器下载列表。', 'ok');
});

el('reveal').addEventListener('click', () => {
  if (!header) return;
  const show = el('result').hidden;
  el('result').hidden = !show;
  el('result').value = show ? header : '';
  el('reveal').textContent = show ? '隐藏内容' : '显示内容';
  el('reveal').setAttribute('aria-expanded', String(show));
});

el('clear').addEventListener('click', () => {
  clearResult();
  status('读取结果已清空。浏览器登录状态、剪贴板和已下载文件保持不变。');
});
window.addEventListener('pagehide', clearResult);
