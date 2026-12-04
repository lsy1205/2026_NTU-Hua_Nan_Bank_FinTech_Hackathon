/**
 * The one API client the SPA uses. Mock and live share the FinFlowApi interface,
 * so components never know (or care) which one is active. A2 imports `api` from
 * here and never fetches a second API.
 */
import type { FinFlowApi } from './client';
import { createSimulatedClock, systemClock, type Clock } from './clock';
import { config } from './config';
import { createLiveClient } from './liveClient';
import { createMockClient, type MockControls } from '../mocks/mockClient';

export type { FinFlowApi } from './client';

/** JWT lives in memory only; never persisted to storage or .env. */
let accessToken: { value: string; expiresAt: number } | null = null;
export function setAccessToken(token: string | null, expiresAt = Infinity): void {
  accessToken = token ? { value: token, expiresAt } : null;
}

function build(): { api: FinFlowApi; clock: Clock; mockControls: MockControls | null } {
  if (config.apiMode === 'live') {
    return {
      api: createLiveClient({
        baseUrl: config.apiBaseUrl,
        getAccessToken: () => accessToken && Date.now() < accessToken.expiresAt ? accessToken.value : null,
      }),
      clock: systemClock,
      mockControls: null,
    };
  }
  const simulated = createSimulatedClock();
  const mock = createMockClient({ clock: simulated });
  const { controls, ...mockApi } = mock;
  return { api: mockApi, clock: simulated, mockControls: controls };
}

const built = build();

export const api: FinFlowApi = built.api;
/** Clock that matches the active API (simulated in mock mode; label it in the UI). */
export const clock: Clock = built.clock;
/** Non-null only in mock mode. */
export const mockControls: MockControls | null = built.mockControls;
