import { fireEvent, render, screen } from '@testing-library/react';
import { StrictMode } from 'react';
import { expect, it, vi } from 'vitest';
import { setAccessToken } from '../services/api';
import { CognitoGate } from './CognitoGate';

vi.mock('../services/api', () => ({ setAccessToken: vi.fn() }));

it('keeps the app gated until sign-in and clears the token on logout', async () => {
  const expiresAt = Date.now() + 60_000;
  const client = {
    completeLogin: vi.fn().mockResolvedValue({ accessToken: 'synthetic-access-token', expiresAt }),
    login: vi.fn(), logout: vi.fn(),
  };
  render(<StrictMode><CognitoGate client={client}>
    {(logout) => <button onClick={logout}>登出</button>}
  </CognitoGate></StrictMode>);

  expect(screen.queryByRole('button', { name: '登出' })).not.toBeInTheDocument();
  fireEvent.click(await screen.findByRole('button', { name: '登出' }));
  expect(client.completeLogin).toHaveBeenCalledTimes(1);
  expect(setAccessToken).toHaveBeenCalledWith('synthetic-access-token', expiresAt);
  expect(setAccessToken).toHaveBeenLastCalledWith(null);
  expect(client.logout).toHaveBeenCalledOnce();
  expect(screen.getByRole('button', { name: '使用 Cognito 登入' })).toBeInTheDocument();
});
