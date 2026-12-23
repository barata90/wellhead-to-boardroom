const en = (options?: Intl.NumberFormatOptions) => new Intl.NumberFormat('en-US', options);

export const int = (v: number) => en({ maximumFractionDigits: 0 }).format(v);
export const dec = (v: number, digits = 1) => en({ minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v);
export const usd = (v: number) => (v < 0 ? '-$' : '$') + int(Math.abs(v));
export const usd2 = (v: number) => (v < 0 ? '-$' : '$') + dec(Math.abs(v), 2);
export const signedUsd2 = (v: number) => (v < 0 ? '-' : '+') + usd2(Math.abs(v));
/** $8.23 million; three significant digits read well in a sentence. */
export const usdM = (v: number, digits = 2) => `$${dec(v / 1e6, digits)} million`;
export const pct = (v: number, digits = 0) => `${dec(v * 100, digits)}%`;

const utc = (iso: string) => new Date(`${iso.length === 7 ? `${iso}-01` : iso}T00:00:00Z`);
const parts = (iso: string, options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('en-US', { ...options, timeZone: 'UTC' }).format(utc(iso));

/** 28 Oct 2025, the order that the form and the SAP screens use. */
export const day = (iso: string) => `${utc(iso).getUTCDate()} ${parts(iso, { month: 'short' })} ${utc(iso).getUTCFullYear()}`;
export const dayShort = (iso: string) => `${utc(iso).getUTCDate()} ${parts(iso, { month: 'short' })}`;
export const month = (iso: string) => parts(iso, { month: 'long', year: 'numeric' });
export const monthShort = (iso: string) => parts(iso, { month: 'short', year: 'numeric' });
export const monthName = (iso: string) => parts(iso, { month: 'short' });
export const time = (iso: string) => utc(iso).getTime();
export const daysBetween = (a: string, b: string) => Math.round((time(b) - time(a)) / 864e5);

/** Formats a value with the format of its measure in the KPI catalog. */
export function measure(value: number, format: string): string {
  switch (format) {
    case 'usd':
      return Math.abs(value) >= 1e6 ? `${value < 0 ? '-' : ''}$${dec(Math.abs(value) / 1e6, 2)} M` : usd(value);
    case 'usd2':
      return usd2(value);
    case 'percent':
      return pct(value, 1);
    case 'number1':
      return dec(value, 1);
    case 'number2':
      return dec(value, 2);
    default:
      return int(value);
  }
}
