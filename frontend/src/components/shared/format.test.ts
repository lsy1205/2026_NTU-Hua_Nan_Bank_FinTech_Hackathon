import { describe, expect, it } from 'vitest';
import { formatBps, formatDateTime, formatMinor, formatRemaining } from './format';

describe('formatMinor (display only: minor / 100)', () => {
  it.each([
    [15_000_000, 'NT$150,000'],
    [60_000, 'NT$600'],
    [6_000, 'NT$60'],
    [1_500, 'NT$15'],
    [150, 'NT$1.50'],
    [5, 'NT$0.05'],
    [0, 'NT$0'],
    [-300_000, '-NT$3,000'],
  ])('%i → %s', (minor, text) => {
    expect(formatMinor(minor)).toBe(text);
  });

  it('signs positive values on request and rejects non-integers', () => {
    expect(formatMinor(60_000, { signed: true })).toBe('+NT$600');
    expect(formatMinor(1.5)).toBe('—');
  });
});

describe('other formats', () => {
  it('bps', () => {
    expect(formatBps(300)).toBe('3%');
    expect(formatBps(50)).toBe('0.50%');
  });
  it('renders UTC in Asia/Taipei', () => {
    expect(formatDateTime('2026-12-04T06:00:00Z')).toContain('14:00');
  });
  it('countdown', () => {
    expect(formatRemaining(600_000)).toBe('10:00');
    expect(formatRemaining(0)).toBe('已過期');
  });
});
