/*
 * Lets one press of a button count once: neither the second click of a double
 * click nor the repeats of a held Enter press a button again.
 */
import type {KeyboardEvent, MouseEvent} from 'react';

/**
 * A second click lands wherever a button or a link has come up meanwhile, or on
 * a button whose answer has already arrived.
 */
function stopRepeatedClick(event: MouseEvent): void {
  if (event.detail > 1) {
    event.stopPropagation();
    // Stopping the event alone still lets a link be followed.
    event.preventDefault();
  }
}

/** A second click would also move focus to a button that has come up. */
function keepFocus(event: MouseEvent): void {
  const {target} = event;
  // Elsewhere, a double click still selects a word.
  if (event.detail > 1 && target instanceof Element) {
    if (target.closest('button')) {
      event.preventDefault();
    }
  }
}

/** A held Enter would otherwise also press what comes up under the focus. */
function stopHeldKey(event: KeyboardEvent): void {
  if (event.repeat && event.key === 'Enter') {
    event.preventDefault();
  }
}

/** For the element that holds the buttons. */
export const countsOncePerPress = {
  onMouseDownCapture: keepFocus,
  onClickCapture: stopRepeatedClick,
  onKeyDownCapture: stopHeldKey,
};
