// Ruble amounts the way Steam's RU market prints them: thousands grouped with
// a no-break space, decimal comma, no trailing zeros for whole amounts
// («27 334», «148 387,16»). The currency sign stays in the UI strings.
const RUB_FORMAT = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 });

export function formatRub(value: number): string {
  return RUB_FORMAT.format(value);
}

export function formatMarketPrice(rub: number, country: string | null, rate: number | null): string {
  const original = `${formatRub(rub)} ₽`;
  const estimate = country === 'KZ' && rate !== null && rate > 0 ? rub * rate : NaN;
  return Number.isFinite(estimate)
    ? `${original} (≈ ${formatRub(estimate)} ₸)`
    : original;
}

export function parseRubToKzt(xml: string): number | null {
  const rub = xml.match(/<item>\s*<title>RUB<\/title>([\s\S]*?)<\/item>/)?.[1];
  if (!rub) return null;
  const amount = Number(rub.match(/<description>([\d.]+)<\/description>/)?.[1]);
  const units = Number(rub.match(/<quant>(\d+)<\/quant>/)?.[1]);
  const rate = amount / units;
  return Number.isFinite(rate) && rate > 0 ? rate : null;
}
