import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './app/App';
import { CognitoGate } from './app/CognitoGate';
import { createCognitoClient, readCognitoConfig } from './services/cognito';
import { config } from './services/config';
import './index.css';

const root = document.getElementById('root');
if (!root) throw new Error('#root missing');
const appRoot = createRoot(root);
try {
  const cognito = readCognitoConfig(config, window.location.origin);
  const app = cognito ? (
    <CognitoGate client={createCognitoClient(cognito)}>
      {(logout) => <App onLogout={logout} />}
    </CognitoGate>
  ) : <App />;
  appRoot.render(<StrictMode>{app}</StrictMode>);
} catch {
  appRoot.render(<main role="alert" className="p-6">FinFlow 登入設定有誤，請聯絡管理者。</main>);
}
