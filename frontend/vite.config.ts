/// <reference types="vitest/config" />
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

const frontendRoot = fileURLToPath(new URL('.', import.meta.url));
// Canonical fixtures/schema live in the repo-level contracts/ folder (owned by C).
// The SPA reads them read-only; it never copies or redefines them.
const contractsDir = fileURLToPath(new URL('../contracts', import.meta.url));

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@contracts': contractsDir },
  },
  server: {
    host: '127.0.0.1',
    fs: { allow: [frontendRoot, contractsDir] },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
});
