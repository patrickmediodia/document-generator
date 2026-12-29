/* Remembers the field that had focus last, to give it focus again. */
import {useLayoutEffect, useRef, useState} from 'react';

interface LastField {
  /** Told of every element that takes focus among the fields. */
  note: (element: Element) => void;
  /** Focuses it, or the first field if there is none. */
  focus: (fallback: () => void) => void;
}

export function useLastField(isAsked: boolean): LastField {
  const frameRef = useRef(0);
  useLayoutEffect(() => {
    if (isAsked) {
      cancelAnimationFrame(frameRef.current);
    }
  }, [isAsked]);

  const [field] = useState<LastField>(() => {
    let last: HTMLElement | undefined;
    return {
      note(element) {
        if (element instanceof HTMLElement) {
          last = element;
        }
      },
      focus(fallback) {
        // Wait until the question lets go of focus, unless another has opened.
        frameRef.current = requestAnimationFrame(() => {
          if (last?.isConnected === true) {
            last.focus();
          } else {
            fallback();
          }
        });
      },
    };
  });
  return field;
}
