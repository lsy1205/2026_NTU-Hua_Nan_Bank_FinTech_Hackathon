import { createHash, webcrypto } from 'node:crypto';
import { describe, expect, it, vi } from 'vitest';
import { createCognitoClient, readCognitoConfig } from './cognito';

const appOrigin = 'https://app.example.test';
const settings = { domain: 'https://auth.example.test', clientId: 'demo-client', scope: 'finflow/access' };

function browserFixture() {
  const storage = new Map<string, string>();
  const location = { origin: appOrigin, href: `${appOrigin}/`, assign: vi.fn((url: string) => url) };
  const fetch = vi.fn<typeof window.fetch>().mockResolvedValue(new Response(JSON.stringify({
    access_token: 'synthetic-access-token', token_type: 'Bearer', expires_in: 600,
  })));
  const browser = {
    location,
    sessionStorage: {
      getItem: (key: string) => storage.get(key) ?? null,
      setItem: (key: string, value: string) => storage.set(key, value),
      removeItem: (key: string) => storage.delete(key),
    },
    crypto: webcrypto as unknown as Crypto,
    fetch,
    history: { replaceState: (_: unknown, __: string, url?: string | URL | null) => { if (url) location.href = String(url); } },
  };
  return { browser, location, fetch, storage };
}

describe('Cognito public client', () => {
  it('requires HTTPS and a complete Cognito setup for cloud live builds', () => {
    const app = { apiMode: 'live' as const, apiBaseUrl: 'https://api.example.test', appLabel: 'FinFlow' };
    const env = { VITE_COGNITO_DOMAIN: settings.domain, VITE_COGNITO_CLIENT_ID: settings.clientId, VITE_COGNITO_SCOPE: settings.scope };
    expect(() => readCognitoConfig(app, appOrigin, {})).toThrow();
    expect(() => readCognitoConfig(app, appOrigin, { ...env, VITE_COGNITO_DOMAIN: 'http://auth.example.test' })).toThrow();
    expect(readCognitoConfig(app, appOrigin, env)).toEqual(settings);
    expect(readCognitoConfig({ ...app, apiBaseUrl: 'http://127.0.0.1:8000' }, 'http://127.0.0.1:5173', {})).toBeNull();
    expect(readCognitoConfig({ ...app, apiMode: 'mock' }, appOrigin, {})).toBeNull();
  });

  it('uses S256 PKCE, consumes the callback once and keeps tokens out of storage', async () => {
    const { browser, location, fetch, storage } = browserFixture();
    const client = createCognitoClient(settings, browser);
    await client.login();
    const authorize = new URL(location.assign.mock.calls[0][0]);
    expect(authorize.pathname).toBe('/oauth2/authorize');
    expect(authorize.searchParams.get('response_type')).toBe('code');
    expect(authorize.searchParams.get('code_challenge_method')).toBe('S256');
    expect(authorize.searchParams.get('scope')).toBe('openid finflow/access');
    const callback = `${appOrigin}/?code=synthetic-code&state=${authorize.searchParams.get('state')}`;
    location.href = callback;

    await expect(client.completeLogin()).resolves.toMatchObject({ accessToken: 'synthetic-access-token' });
    expect(location.href).toBe(`${appOrigin}/`);
    expect(storage.size).toBe(0);
    const [endpoint, request] = fetch.mock.calls[0];
    expect(String(endpoint)).toBe(`${settings.domain}/oauth2/token`);
    const body = request?.body as URLSearchParams;
    expect(body.get('code')).toBe('synthetic-code');
    expect(body.get('redirect_uri')).toBe(`${appOrigin}/`);
    expect(body.has('client_secret')).toBe(false);
    expect(authorize.searchParams.get('code_challenge')).toBe(createHash('sha256').update(body.get('code_verifier')!).digest('base64url'));

    location.href = callback;
    await expect(client.completeLogin()).rejects.toThrow();
    expect(fetch).toHaveBeenCalledTimes(1);
    client.logout();
    const logout = new URL(location.assign.mock.calls[1][0]);
    expect(logout.pathname).toBe('/logout');
    expect(logout.searchParams.get('logout_uri')).toBe(`${appOrigin}/`);
  });

  it('rejects mismatched state without calling the token endpoint', async () => {
    const { browser, location, fetch, storage } = browserFixture();
    const client = createCognitoClient(settings, browser);
    await client.login();
    location.href = `${appOrigin}/?code=synthetic-code&state=other`;
    await expect(client.completeLogin()).rejects.toThrow();
    expect(fetch).not.toHaveBeenCalled();
    expect(storage.size).toBe(0);
  });
});
