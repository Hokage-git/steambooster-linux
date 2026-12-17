import type { PluginContext } from '@steambalance/booster-framework/api-types';
import { formatMarketPrice, parseRubToKzt } from './format';

const request = 'booster-skins.market-country.request';
const response = 'booster-skins.market-country.response';
const selector = '[data-sb-market-rub]';
const ratesUrl = 'https://nationalbank.kz/rss/rates_all.xml';

export function serveMarketCountry(ctx: PluginContext): () => void {
  return ctx.sb.bus.subscribe(request, (data: unknown) => {
    if (typeof data !== 'string' || data.length > 64) return;
    const user = ctx.sb.steam.getCurrentUser()?.steamId;
    void (async () => {
      const country = user ? await ctx.sb.steam.getStoreCountry() : null;
      ctx.sb.bus.publish(response, {
        id: data, country: user && user === ctx.sb.steam.getCurrentUser()?.steamId ? country : null,
      });
    })().catch(() => {});
  });
}

export function showMarketCurrency(ctx: PluginContext, signal: AbortSignal): () => void {
  const body = document.body;
  if (!body || signal.aborted) return () => {};
  let country: string | null = null;
  let rate: number | null = null;
  let fetchedAt = 0;
  let fetching = false;
  let id = '';
  let disposed = false;
  let frame: number | undefined;
  let expiry: ReturnType<typeof setTimeout>;

  function render(el: HTMLElement) {
    const rub = Number(el.dataset.sbMarketRub);
    if (!Number.isFinite(rub) || rub < 0) return;
    const estimate = country === 'KZ' && rate
      ? formatMarketPrice(rub, country, rate).match(/\(≈ .*\)$/)?.[0]
      : undefined;
    const existing = el.querySelector<HTMLElement>(':scope > [data-sb-market-kzt]');
    if (!estimate) { existing?.remove(); return; }
    if (existing?.textContent === ` ${estimate}`) return;
    const suffix = existing ?? document.createElement('span');
    suffix.setAttribute('data-sb-market-kzt', '');
    suffix.title = 'Ориентировочно по курсу Национального Банка Казахстана';
    suffix.textContent = ` ${estimate}`;
    if (!existing) el.append(suffix);
  }
  function renderAll() { body.querySelectorAll<HTMLElement>(selector).forEach(render); }
  function refresh() {
    id = crypto.randomUUID();
    clearTimeout(expiry);
    expiry = setTimeout(() => { id = ''; country = null; renderAll(); }, 6000);
    ctx.sb.bus.publish(request, id);
  }
  const unsubscribe = ctx.sb.bus.subscribe(response, (raw: unknown) => {
    const data = raw as { id?: unknown; country?: unknown } | null;
    if (!data || !id || data.id !== id) return;
    id = '';
    clearTimeout(expiry);
    country = typeof data.country === 'string' ? data.country : null;
    renderAll();
    if (country !== 'KZ' || fetching || Date.now() - fetchedAt < (rate ? 3_600_000 : 60_000)) return;
    fetching = true;
    void (async () => {
      try {
        const result = await ctx.sb.net.fetch(ratesUrl, { timeoutMs: 5000 });
        rate = result.ok ? parseRubToKzt(await result.text()) : null;
      } catch { rate = null; }
      finally {
        fetching = false;
        fetchedAt = Date.now();
        if (!disposed) renderAll();
      }
    })();
  });
  const observer = new MutationObserver((changes) => {
    if (frame !== undefined || !changes.some((change) => [...change.addedNodes].some(
      (node) => node instanceof Element && (node.matches(selector) || node.querySelector(selector)),
    ))) return;
    frame = requestAnimationFrame(() => { frame = undefined; renderAll(); });
  });
  observer.observe(body, { childList: true, subtree: true });
  const interval = setInterval(refresh, 60_000);
  window.addEventListener('focus', refresh);
  refresh();
  function cleanup() {
    if (disposed) return;
    disposed = true;
    unsubscribe();
    observer.disconnect();
    clearInterval(interval);
    clearTimeout(expiry);
    if (frame !== undefined) cancelAnimationFrame(frame);
    window.removeEventListener('focus', refresh);
    signal.removeEventListener('abort', cleanup);
    country = null;
    renderAll();
  }
  signal.addEventListener('abort', cleanup, { once: true });
  return cleanup;
}
