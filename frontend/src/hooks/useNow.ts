import { useEffect, useState } from 'react';
import type { Clock } from '../services/clock';

/** Re-renders every `intervalMs` with the injected clock's current time. */
export function useNow(clock: Clock, intervalMs = 1000): number {
  const [now, setNow] = useState(() => clock.now());
  useEffect(() => {
    setNow(clock.now());
    const id = setInterval(() => setNow(clock.now()), intervalMs);
    return () => clearInterval(id);
  }, [clock, intervalMs]);
  return now;
}
