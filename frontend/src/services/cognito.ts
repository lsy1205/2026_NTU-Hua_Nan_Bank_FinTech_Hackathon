import type { AppConfig } from './config';

const PENDING_KEY = 'finflow.cognito.pending';
const LOGIN_TIMEOUT_MS = 10 * 60 * 1000;
const LOOPBACK = new Set(['localhost', '127.0.0.1']);

interface CognitoConfig {
  domain: string;
  clientId: string;
  scope: string;
}

export interface CognitoSession {
  accessToken: string;
  expiresAt: number;
}

type Browser = Pick<Window, 'crypto' | 'fetch'> & {
  history: Pick<History, 'replaceState'>;
  location: Pick<Location, 'origin' | 'href' | 'assign'>;
  sessionStorage: Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>;
};

export function readCognitoConfig(
  app: AppConfig,
  pageOrigin: string,
  env: Record<string, string | undefined> = import.meta.env,
): CognitoConfig | null {
  if (app.apiMode === 'mock') return null;
  const api = new URL(app.apiBaseUrl);
  const page = new URL(pageOrigin);
  const domain = env.VITE_COGNITO_DOMAIN?.trim();
  const clientId = env.VITE_COGNITO_CLIENT_ID?.trim();
  const scope = env.VITE_COGNITO_SCOPE?.trim();
  if (!domain && !clientId && !scope && LOOPBACK.has(page.hostname) && LOOPBACK.has(api.hostname)) return null;
  if (!domain || !clientId || !scope || /\s/.test(scope)) throw new Error('Cognito 設定不完整');
  const login = new URL(domain);
  if (login.protocol !== 'https:' || (domain !== login.origin && domain !== `${login.origin}/`)
      || api.protocol !== 'https:' || api.username || api.password
      || (page.protocol !== 'https:' && page.hostname !== 'localhost')) {
    throw new Error('Cognito 與 FinFlow API 需要有效的 HTTPS 設定');
  }
  return { domain: login.origin, clientId, scope };
}

function randomHex(crypto: Crypto): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(32)), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

async function challengeFor(crypto: Crypto, verifier: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier));
  return btoa(String.fromCharCode(...new Uint8Array(digest))).replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '');
}

export function createCognitoClient(config: CognitoConfig, browser: Browser = window) {
  const redirectUri = `${browser.location.origin}/`;

  return {
    async login() {
      const verifier = randomHex(browser.crypto);
      const state = randomHex(browser.crypto);
      const challenge = await challengeFor(browser.crypto, verifier);
      browser.sessionStorage.setItem(PENDING_KEY, JSON.stringify({ verifier, state, createdAt: Date.now() }));
      const authorize = new URL('/oauth2/authorize', config.domain);
      authorize.search = new URLSearchParams({
        response_type: 'code', client_id: config.clientId, redirect_uri: redirectUri,
        scope: `openid ${config.scope}`, state, code_challenge: challenge, code_challenge_method: 'S256',
      }).toString();
      browser.location.assign(authorize.toString());
    },

    async completeLogin(): Promise<CognitoSession | null> {
      const callback = new URL(browser.location.href);
      if (!callback.searchParams.has('code') && !callback.searchParams.has('error')) return null;
      const params = new URLSearchParams(callback.searchParams);
      for (const key of ['code', 'state', 'error', 'error_description']) callback.searchParams.delete(key);
      browser.history.replaceState(null, '', callback.toString());
      return exchangeCallback(params);
    },

    logout() {
      try {
        browser.sessionStorage.removeItem(PENDING_KEY);
      } finally {
        const logout = new URL('/logout', config.domain);
        logout.search = new URLSearchParams({ client_id: config.clientId, logout_uri: redirectUri }).toString();
        browser.location.assign(logout.toString());
      }
    },
  };

  async function exchangeCallback(params: URLSearchParams): Promise<CognitoSession> {
    const raw = browser.sessionStorage.getItem(PENDING_KEY);
    browser.sessionStorage.removeItem(PENDING_KEY);
    const pending = raw ? JSON.parse(raw) : null;
    const code = params.get('code');
    if (params.has('error') || !code || !pending || typeof pending.state !== 'string'
        || !/^[a-f0-9]{64}$/.test(pending.state) || params.get('state') !== pending.state
        || typeof pending.verifier !== 'string' || !/^[a-f0-9]{64}$/.test(pending.verifier)
        || typeof pending.createdAt !== 'number' || Date.now() - pending.createdAt > LOGIN_TIMEOUT_MS
        || pending.createdAt > Date.now()) {
      throw new Error('Cognito 登入已中斷或逾時');
    }

    const response = await browser.fetch(new URL('/oauth2/token', config.domain), {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({
        grant_type: 'authorization_code', client_id: config.clientId, redirect_uri: redirectUri,
        code, code_verifier: pending.verifier,
      }),
      credentials: 'omit', cache: 'no-store', signal: AbortSignal.timeout(15_000),
    });
    if (!response.ok) throw new Error('Cognito 無法完成登入');
    const { access_token, expires_in, token_type } = await response.json();
    if (typeof access_token !== 'string' || !access_token || typeof token_type !== 'string' || token_type.toLowerCase() !== 'bearer'
        || !Number.isSafeInteger(expires_in) || expires_in <= 0 || expires_in > 86_400) {
      throw new Error('Cognito 登入回應無效');
    }
    return { accessToken: access_token, expiresAt: Date.now() + expires_in * 1000 };
  }
}

export type CognitoClient = ReturnType<typeof createCognitoClient>;
