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

/** A second click would also move focus to what has come up. */
function keepFocus(event: MouseEvent): void {
  const {target} = event;
  // Elsewhere, a double click still selects a word.
  if (event.detail > 1 && target instanceof Element) {
    if (target.closest('button, a')) {
      event.preventDefault();
    }
  }
}

/** Whether the latest series of clicks began on a button or a link. */
let beganOnButton = false;

/**
 * The later clicks of such a series move focus nowhere, also where the page has
 * moved and left nothing under the pointer.
 */
function keepFocusInSeries(event: MouseEvent): void {
  const {detail, target} = event;
  if (detail === 1) {
    beganOnButton =
      target instanceof Element && target.closest('button, a') !== null;
  } else if (beganOnButton) {
    event.preventDefault();
  }
}

/** A held Enter would otherwise also press what comes up under the focus. */
function stopHeldKey(event: KeyboardEvent): void {
  if (event.repeat && event.key === 'Enter') {
    event.preventDefault();
  }
}

/** For a page whose content moves after a click. */
export const keepsFocusThroughSeries = {
  onMouseDownCapture: keepFocusInSeries,
};

/** For the element that holds the buttons. */
export const countsOncePerPress = {
  onMouseDownCapture: keepFocus,
  onClickCapture: stopRepeatedClick,
  onKeyDownCapture: stopHeldKey,
};
