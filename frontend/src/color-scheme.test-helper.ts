import {vi} from 'vitest';

interface ColorSchemeStub {
  set: (next: boolean) => void;
  listenerCount: () => number;
}

/** Stands in for the system color preference, which jsdom does not provide. */
export function stubColorScheme(dark: boolean): ColorSchemeStub {
  const query = '(prefers-color-scheme: dark)';
  const listeners = new Set<() => void>();
  let matches = dark;

  vi.stubGlobal('matchMedia', (media: string) => ({
    media,
    get matches() {
      return media === query && matches;
    },
    addEventListener: (_type: string, listener: () => void) => {
      listeners.add(listener);
    },
    removeEventListener: (_type: string, listener: () => void) => {
      listeners.delete(listener);
    },
  }));

  return {
    set(next: boolean) {
      matches = next;
      listeners.forEach((listener) => listener());
    },
    listenerCount: () => listeners.size,
  };
}
