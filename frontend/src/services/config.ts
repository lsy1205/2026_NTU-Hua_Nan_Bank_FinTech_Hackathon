/**
 * Public, build-time configuration. Everything VITE_* is shipped to the browser,
 * so this file must never read or hold credentials.
 */
export type ApiMode = 'mock' | 'live';

export interface AppConfig {
  apiMode: ApiMode;
  apiBaseUrl: string;
  appLabel: string;
}

export function readConfig(env: Record<string, string | undefined> = import.meta.env): AppConfig {
  const apiMode: ApiMode = env.VITE_API_MODE === 'live' ? 'live' : 'mock';
  return {
    apiMode,
    apiBaseUrl: env.VITE_API_BASE_URL || 'http://127.0.0.1:8000',
    appLabel: env.VITE_APP_LABEL || 'FinFlow Mock Demo',
  };
}

export const config: AppConfig = readConfig();
