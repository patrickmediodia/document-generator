/* Answers the app, when it asks, whether closing the form would lose work. */
import {useLayoutEffect} from 'react';

import type {Closing} from './close-question';

// Both readers give what the form holds at the moment that they are called.
export function useClosingCheck(
  keepCheck: Closing['keepCheck'],
  /** Closing cancels a document that is being made. */
  isMaking: () => boolean,
  hasUnsavedAnswers: () => boolean,
): void {
  useLayoutEffect(() => {
    keepCheck(() => isMaking() || hasUnsavedAnswers());
    return () => keepCheck(undefined);
  });
}
