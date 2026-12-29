const number = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 2 });
const day = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });
const moment = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

export function formatNumber(value: number): string {
  return number.format(value);
}

/** The code, not a symbol: several currencies share the same sign. */
export function formatMoney(amount: number, currency: string): string {
  const cents = Number.isInteger(amount) ? 0 : 2;
  const digits = new Intl.NumberFormat("en-GB", { minimumFractionDigits: cents, maximumFractionDigits: cents });
  return `${currency} ${digits.format(amount)}`;
}

export function formatDate(iso: string): string {
  // A plain date has no time zone, so it must not shift to the day before.
  return day.format(new Date(iso.length === 10 ? `${iso}T12:00:00` : iso));
}

export function formatDateTime(iso: string): string {
  return moment.format(new Date(iso));
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${number.format(count)} ${count === 1 ? one : many}`;
}

export function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}
