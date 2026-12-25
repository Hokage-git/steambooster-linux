import { CURRENCY_SYM } from './currency';

// Keep only known service method codes; never log arbitrary server strings.
const METHODS = new Set([
  'paypalych-sbp', 'paypalych-card', 'pk-sbp', 'payi-sbp', 'platega-sbp', 'cardlink-sbp',
]);
const OUTCOMES = [
  'redirect-received', 'no-redirect', 'rejected', 'invalid-response', 'transport-error',
] as const;
export type PaymentOutcome = typeof OUTCOMES[number];

export function sanitizePaymentDiagnostic(value: unknown) {
  if (!value || typeof value !== 'object') return null;
  const d = value as Record<string, unknown>;
  if (!OUTCOMES.some(outcome => outcome === d.outcome)) return null;
  const currency = (code: unknown) =>
    typeof code === 'string' && Object.hasOwn(CURRENCY_SYM, code) ? code : 'unknown';
  return {
    method: typeof d.method === 'string' && METHODS.has(d.method) ? d.method : 'other',
    detectedCurrency: currency(d.detectedCurrency),
    sentCurrency: currency(d.sentCurrency),
    status: typeof d.status === 'number' && Number.isInteger(d.status) && d.status >= 100 && d.status <= 599
      ? d.status : null,
    outcome: d.outcome,
    hasRedirect: d.hasRedirect === true,
    hasOrder: d.hasOrder === true,
  };
}
export type PaymentDiagnostic = NonNullable<ReturnType<typeof sanitizePaymentDiagnostic>>;
