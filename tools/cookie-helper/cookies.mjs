export const SOURCES = Object.freeze({
  www: 'https://www.coolapk.com/',
  api: 'https://api.coolapk.com/v6/account/checkLoginInfo',
  account: 'https://account.coolapk.com/',
});
export const REQUIRED = Object.freeze(['SESSID', 'uid', 'username', 'token']);

// getAll({url}) already applies domain/path rules and returns browser order.
// Conflicting duplicate names cannot be safely flattened for the Python importer.
export function prepareCookies(cookies, now = Date.now() / 1000) {
  const values = new Map();
  const conflicts = new Set();
  let httpOnlyCount = 0;
  for (const cookie of cookies) {
    if (!/(^|\.)coolapk\.com$/i.test(cookie.domain)) continue;
    if (cookie.partitionKey) continue;
    if (cookie.expirationDate !== undefined && cookie.expirationDate <= now) continue;
    if (!/^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$/.test(cookie.name)
        || /[;\r\n\x00-\x1f\x7f]/.test(cookie.value)) {
      throw new Error('Cookie 格式异常，请重新登录酷安后再读取。');
    }
    if (values.has(cookie.name) && values.get(cookie.name) !== cookie.value) {
      conflicts.add(cookie.name);
    }
    values.set(cookie.name, cookie.value);
    if (cookie.httpOnly) httpOnlyCount++;
  }
  const missing = REQUIRED.filter(name => !values.get(name));
  const ready = values.size > 0 && !missing.length && !conflicts.size;
  return {
    ready,
    count: values.size,
    httpOnlyCount,
    missing,
    conflicts: [...conflicts],
    fields: REQUIRED.map(name => ({ name, present: Boolean(values.get(name)) })),
    // Never return an ambiguous or incomplete credential for copying.
    header: ready ? [...values].map(([name, value]) => `${name}=${value}`).join('; ') : '',
  };
}
