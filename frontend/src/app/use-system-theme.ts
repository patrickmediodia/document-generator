/* Gives the light or dark theme, as the system prefers. */
import {webDarkTheme, webLightTheme} from '@fluentui/react-components';
import type {Theme} from '@fluentui/react-components';
import {useSyncExternalStore} from 'react';

const darkSchemeQuery = '(prefers-color-scheme: dark)';

function subscribe(onChange: () => void) {
  const query = window.matchMedia(darkSchemeQuery);
  query.addEventListener('change', onChange);
  return () => query.removeEventListener('change', onChange);
}

function prefersDark() {
  return window.matchMedia(darkSchemeQuery).matches;
}

/** Returns the Fluent theme that matches the system color preference. */
export function useSystemTheme(): Theme {
  return useSyncExternalStore(subscribe, prefersDark)
    ? webDarkTheme
    : webLightTheme;
}
