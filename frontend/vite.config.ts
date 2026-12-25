/// <reference types="vitest/config" />
import {fileURLToPath, URL} from 'node:url';

import react from '@vitejs/plugin-react';
import {defineConfig} from 'vite';

const apiProxy = {
  '/api':
    process.env.DOCGEN_BROWSER_TEST === '1'
      ? 'http://127.0.0.1:18000'
      : 'http://127.0.0.1:8000',
};

// Vite loads its configuration from the default export.
export default defineConfig({
  plugins: [react()],
  // The page size check reads from this which files load together.
  build: {manifest: true},
  resolve: {
    alias: {'@': fileURLToPath(new URL('./src', import.meta.url))},
  },
  test: {
    coverage: {
      // Instruments the page's files only, so no other code runs slower.
      provider: 'istanbul',
      // Every file of the page, also one that no test loads.
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/**/*.test-helper.ts'],
      reporter: ['text-summary', 'html', 'json-summary'],
      reportsDirectory: '../coverage/page',
    },
  },
  // Without CORS headers, no other origin can read what these servers answer.
  server: {cors: false, proxy: apiProxy, strictPort: true},
  preview: {cors: false, proxy: apiProxy, strictPort: true},
});
