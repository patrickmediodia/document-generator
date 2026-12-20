import {fileURLToPath, URL} from 'node:url';

import tailwindcss from '@tailwindcss/vite';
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
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {'@': fileURLToPath(new URL('./src', import.meta.url))},
  },
  server: {proxy: apiProxy, strictPort: true},
  preview: {proxy: apiProxy, strictPort: true},
});
