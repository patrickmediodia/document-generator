/* Lets a test set the color scheme that the system prefers. */
import {vi} from 'vitest';

type Listener = (query: {media: string; matches: boolean}) => void;

interface ColorSchemeStub {
  set: (next: boolean) => void;
  /** How many listeners follow the color preference. */
  listenerCount: () => number;
}

const darkSchemeQuery = '(prefers-color-scheme: dark)';

/**
 * Stands in for window.matchMedia, which jsdom does not provide. Only the dark
 * color scheme query can match.
 */
export function stubColorScheme(dark: boolean): ColorSchemeStub {
  const listeners = new Map<Listener, string>();
  let isDark = dark;

  function matches(media: string) {
    return media === darkSchemeQuery && isDark;
  }

  vi.stubGlobal('matchMedia', (media: string) => ({
    media,
    get matches() {
      return matches(media);
    },
    addEventListener: (_type: string, listener: Listener) => {
      listeners.set(listener, media);
    },
    removeEventListener: (_type: string, listener: Listener) => {
      listeners.delete(listener);
    },
  }));

  return {
    set(next: boolean) {
      isDark = next;
      listeners.forEach((media, listener) =>
        listener({media, matches: matches(media)}),
      );
    },
    listenerCount: () =>
      [...listeners.values()].filter((media) => media === darkSchemeQuery)
        .length,
  };
}
