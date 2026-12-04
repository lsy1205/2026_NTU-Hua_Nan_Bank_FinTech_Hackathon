import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Button, Spinner } from '../components/shared';
import { setAccessToken } from '../services/api';
import type { CognitoClient, CognitoSession } from '../services/cognito';

export function CognitoGate({ client, children }: {
  client: CognitoClient;
  children: (logout: () => void) => ReactNode;
}) {
  const initialSession = useRef<Promise<CognitoSession | null> | null>(null);
  const [session, setSession] = useState<CognitoSession | null>(null);
  const [loading, setLoading] = useState(true);
  const [redirecting, setRedirecting] = useState(false);
  const [message, setMessage] = useState('');

  useEffect(() => {
    let active = true;
    let timer: number | undefined;
    initialSession.current ??= client.completeLogin();
    void initialSession.current.then((result) => {
      if (!active || !result || result.expiresAt <= Date.now()) return;
      setAccessToken(result.accessToken, result.expiresAt);
      setSession(result);
      timer = window.setTimeout(() => {
        setAccessToken(null);
        setSession(null);
        setMessage('登入已到期，請重新登入。');
      }, result.expiresAt - Date.now());
    }).catch(() => {
      if (active) setMessage('登入未完成，請重新登入。');
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => {
      active = false;
      window.clearTimeout(timer);
      setAccessToken(null);
    };
  }, [client]);

  async function login() {
    setRedirecting(true);
    setMessage('');
    try {
      await client.login();
    } catch {
      setMessage('無法開啟 Cognito 登入，請重試。');
      setRedirecting(false);
    }
  }

  function logout() {
    setAccessToken(null);
    setSession(null);
    try {
      client.logout();
    } catch {
      setMessage('已清除本機登入。無法開啟 Cognito 登出頁，請重試。');
    }
  }

  if (session) return <>{children(logout)}</>;

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 p-6">
      <h1 className="text-2xl font-bold">登入 FinFlow</h1>
      {loading ? <Spinner label="確認登入狀態…" /> : (
        <>
          {message && <p role="alert" className="text-sm">{message}</p>}
          <Button onClick={() => void login()} disabled={redirecting}>使用 Cognito 登入</Button>
        </>
      )}
    </main>
  );
}
