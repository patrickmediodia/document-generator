/* How Vite builds and serves the page, and how Vitest tests it. */
/// <reference types="vitest/config" />
import {fileURLToPath, URL} from 'node:url';

import react from '@vitejs/plugin-react';
import {defineConfig} from 'vite';
import type {ProxyOptions} from 'vite';

import app from './src/app-name.json' with {type: 'json'};

const apiProxy: Record<string, ProxyOptions> = {
  '/api': {
    target:
      process.env.DOCGEN_BROWSER_TEST === '1'
        ? 'http://127.0.0.1:18000'
        : 'http://127.0.0.1:8000',
    // The app answers only to its own address.
    changeOrigin: true,
    configure: (proxy) => {
      // The app may answer before a file has arrived. The browser can lose
      // that answer if its connection closes while it is still sending, so
      // keep the connection and throw the rest of the file away.
      proxy.on('proxyRes', (answer, request) => {
        delete answer.headers.connection;
        request.unpipe();
        request.resume();
      });
    },
  },
};

// Vite loads its configuration from the default export.
export default defineConfig({
  plugins: [react()],
  // index.html reads the name from this.
  define: {'import.meta.env.APP_NAME': JSON.stringify(app.appName)},
  build: {
    // The page size check reads from this which files load together.
    manifest: true,
    // A few hundred bytes shared by two later parts go into one that is always
    // there, and make no file of their own.
    rollupOptions: {output: {experimentalMinChunkSize: 1000}},
  },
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
