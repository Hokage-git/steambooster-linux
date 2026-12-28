import { expect, test } from 'bun:test';
import { runInNewContext } from 'node:vm';
import { websiteBridgeScript } from '../src/website-bridge';
import { resolveWebsiteRequest } from '../src/website-host';

function openPage(origin: string, pathname: string) {
  const page: Record<string, any> = {
    location: { origin, pathname }, addEventListener() {}, dispatchEvent() {},
    Event, setTimeout, clearTimeout,
    send(json: string) {
      const request = JSON.parse(json);
      page.reply({ id: request.id, ok: true, result: request.method === 'getFriendData' ? request.args : request.method });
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

test('only the event page exposes friends methods and forwards the selected Steam ID', async () => {
  const api = openPage('https://steambalance.cc', '/booster/viral/');
  expect(typeof api.getFriends).toBe('function');
  await expect(api.getFriends()).resolves.toBe('getFriends');
  await expect(api.getFriendData('76561198000000001')).resolves.toEqual(['76561198000000001']);
  expect(openPage('https://steambalance.cc', '/c/3f4d').getFriends).toBeUndefined();
});

test('host maps only valid event friend requests to the framework delegate', () => {
  const request = resolveWebsiteRequest;
  const event = 'https://steambalance.cc/booster/viral';
  expect(request(event, 'getFriends', [])).toEqual({delegate:'friendsData', args:[{op:'list'}]});
  expect(request(event, 'getFriendData', ['76561198000000001'])).toEqual({
    delegate:'friendsData', args:[{op:'friend', steamId:'76561198000000001'}],
  });
  expect(() => request(event, 'getFriendData', ['invalid'])).toThrow();
  expect(() => request('https://steambalance.cc/c/3f4d', 'getFriends', [])).toThrow();
  expect(() => request('https://example.com/booster/viral', 'getFriends', [])).toThrow();
});

test('does not expose account data on the catalog or another site', () => {
  expect(openPage('https://steambalance.cc', '/booster/catalogue')).toBeUndefined();
  expect(openPage('https://example.com', '/booster/viral')).toBeUndefined();
});
