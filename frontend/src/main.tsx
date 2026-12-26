/* Starts the app in the page. */
import {StrictMode} from 'react';
import {createRoot} from 'react-dom/client';

import {App} from './app/app';

const root = document.getElementById('root');
if (!root) {
  throw new Error('The application root element is missing.');
}

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
