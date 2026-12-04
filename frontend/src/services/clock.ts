/**
 * Injectable clock. Live mode uses the real clock; mock mode uses a simulated
 * clock anchored at the fixture time (2026-12-04T06:00:00Z) so fixture plans
 * have a meaningful 10-minute validity window. The UI labels the simulated clock.
 */
export interface Clock {
  now(): number;
  readonly simulated: boolean;
}

export const systemClock: Clock = { now: () => Date.now(), simulated: false };

export const MOCK_CLOCK_ANCHOR = Date.parse('2026-12-04T06:00:00Z');

/** Simulated clock: starts at `anchor` and advances with real elapsed time. */
export function createSimulatedClock(anchor = MOCK_CLOCK_ANCHOR, realNow: () => number = Date.now): Clock & {
  advance(ms: number): void;
  reset(): void;
} {
  let start = realNow();
  let offset = 0;
  return {
    simulated: true,
    now: () => anchor + (realNow() - start) + offset,
    advance(ms: number) {
      offset += ms;
    },
    reset() {
      start = realNow();
      offset = 0;
    },
  };
}
