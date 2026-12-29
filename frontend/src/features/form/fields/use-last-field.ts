/* Remembers the field that had focus last, to give it focus again. */
import {useLayoutEffect, useRef, useState} from 'react';

import {focusField} from './focus-field';

interface LastField {
  /** Told of every element that takes focus among the fields. */
  note: (element: Element) => void;
  /** Focuses it, or the field with this ID if there is none. */
  focus: (firstFieldId: string | undefined) => void;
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
      focus(firstFieldId) {
        // Wait until the question lets go of focus, unless another has opened.
        frameRef.current = requestAnimationFrame(() => {
          if (last?.isConnected === true) {
            last.focus();
          } else if (firstFieldId !== undefined) {
            focusField(firstFieldId);
          }
        });
      },
    };
  });
  return field;
}
