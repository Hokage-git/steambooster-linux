import { expect, test } from 'bun:test';
import { runInNewContext } from 'node:vm';
import { websiteBridgeScript } from '../src/website-bridge';

function openPage(origin: string, pathname: string) {
  const page: Record<string, any> = {
    location: { origin, pathname }, addEventListener() {}, dispatchEvent() {},
    Event, setTimeout, clearTimeout,
    send(json: string) {
      const request = JSON.parse(json);
      page.reply({ id: request.id, ok: true, result: request.method });
    },
  };
  runInNewContext(websiteBridgeScript('send', 'reply'), page);
  return page.SteamBooster;
}

test('valuation page exposes only its read operations', async () => {
  const api = openPage('https://steambalance.cc', '/booster/viral');
  await expect(api.getRateAccountData()).resolves.toBe('getRateAccountData');
  await expect(api.getSteamId()).resolves.toBe('getSteamId');
  expect(api.purchaseKey).toBeUndefined();
  expect(api.activateKey).toBeUndefined();
});

test('does not expose account data on the catalog or another site', () => {
  expect(openPage('https://steambalance.cc', '/booster/catalogue')).toBeUndefined();
  expect(openPage('https://example.com', '/booster/viral')).toBeUndefined();
});
