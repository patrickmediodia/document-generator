// Gives this folder its lint rules, which are with the page's and its packages.
import {browserTestConfig} from '../../frontend/eslint/browser-tests.js';

export default browserTestConfig(import.meta.dirname);
