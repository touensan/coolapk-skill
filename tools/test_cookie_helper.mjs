import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareCookies} from './cookie-helper/cookies.mjs';

const cookie = (name, value, extra = {}) => ({domain: '.coolapk.com', path: '/', name, value, ...extra});
const session = () => [cookie('SESSID', 'synthetic-session', {httpOnly:true}), cookie('uid', '12345'), cookie('username', '%E6%B5%8B%E8%AF%95'), cookie('token', 'synthetic=token')];

test('exports HttpOnly, encoded Unicode and embedded equals without corrupting values', () => {
  const result = prepareCookies(session());
  assert.equal(result.ready, true);
  assert.equal(result.httpOnlyCount, 1);
  assert.equal(result.header, 'SESSID=synthetic-session; uid=12345; username=%E6%B5%8B%E8%AF%95; token=synthetic=token');
});
test('empty and partial sessions cannot be copied', () => {
  assert.equal(prepareCookies([]).ready, false);
  const partial = prepareCookies(session().slice(0, 3));
  assert.deepEqual(partial.missing, ['token']);
  assert.equal(partial.header, '');
});
test('conflicting scopes are rejected rather than silently mixing identities', () => {
  const result = prepareCookies([...session(), cookie('uid', '54321', {domain: 'www.coolapk.com'})]);
  assert.deepEqual(result.conflicts, ['uid']);
  assert.equal(result.header, '');
  assert.equal(result.ready, false);
  assert.equal(prepareCookies([...session(), cookie('uid', '12345')]).ready, true);
});
test('expired, other-domain and partitioned cookies cannot complete a session', () => {
  for (const extra of [{expirationDate: 1}, {domain: 'evilcoolapk.com'}, {partitionKey: {topLevelSite:'https://example.com'}}]) {
    const values = session();
    values[3] = cookie('token', 'synthetic', extra);
    assert.equal(prepareCookies(values).ready, false);
  }
});
test('invalid header separators are rejected', () => {
  for (const [name, value] of [['token', 'bad\r\nheader'], ['a=b', 'value'], ['token', 'a;b']]) {
    assert.throws(() => prepareCookies([...session(), cookie(name, value)]), /格式异常/);
  }
});
