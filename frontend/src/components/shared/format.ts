/**
 * Display-only formatting. Wire amounts stay integer minor units; we divide by
 * 100 only to render, and never send a rounded value back to the server.
 */
const TAIPEI = 'Asia/Taipei';

export function formatMinor(minor: number, options: { signed?: boolean } = {}): string {
  if (!Number.isSafeInteger(minor)) return '—';
  const negative = minor < 0;
  const abs = Math.abs(minor);
  const whole = Math.trunc(abs / 100);
  const cents = abs % 100;
  const body = `NT$${whole.toLocaleString('en-US')}${cents ? `.${String(cents).padStart(2, '0')}` : ''}`;
  if (negative) return `-${body}`;
  return options.signed && minor > 0 ? `+${body}` : body;
}

/** 100 bps = 1%. */
export function formatBps(bps: number): string {
  const pct = bps / 100;
  return `${Number.isInteger(pct) ? pct : pct.toFixed(2)}%`;
}

export function formatDateTime(iso: string): string {
  const ms = Date.parse(iso);
  if (Number.isNaN(ms)) return iso;
  return new Intl.DateTimeFormat('zh-TW', {
    timeZone: TAIPEI,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(ms);
}

export function formatTime(ms: number): string {
  return new Intl.DateTimeFormat('zh-TW', {
    timeZone: TAIPEI,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(ms);
}

export function formatRemaining(ms: number): string {
  if (ms <= 0) return '已過期';
  const total = Math.ceil(ms / 1000);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${String(s).padStart(2, '0')}`;
}

/** Plain-language state version: v0 → 「初始資料」, vN → 「第 N 次更新」. */
export function versionLabel(stateVersion: number): string {
  return stateVersion === 0 ? '初始資料' : `第 ${stateVersion} 次更新`;
}
