import { expect, test } from 'bun:test';
import { formatMarketPrice as label, parseRubToKzt as parse } from '../src/lib/format';

test('only the KZ store region gets an indicative KZT amount', () => {
  expect(label(100, 'KZ', 5.57)).toContain('≈ 557 ₸');
  expect(label(100, 'RU', 5.57)).toBe('100 ₽');
  expect(label(100, null, 5.57)).toBe('100 ₽');
  expect(label(100, 'KZ', null)).toBe('100 ₽');
});

test('reads the rate per ruble and rejects missing or invalid values', () => {
  expect(parse('<item><title>USD</title><description>500</description><quant>1</quant></item>')).toBeNull();
  expect(parse('<item><title>RUB</title><description>55.70</description><quant>10</quant></item>')).toBe(5.57);
  expect(parse('<item><title>RUB</title><description>5.57</description><quant>0</quant></item>')).toBeNull();
});
