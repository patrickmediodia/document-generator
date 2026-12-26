/* Remembers the field that had focus last, to give it focus again. */
import {useState} from 'react';

import {focusField} from './focus-field';

interface LastField {
  /** Told of every element that takes focus among the fields. */
  note: (element: Element) => void;
  /** Focuses it, or the field with this ID if there is none. */
  focus: (firstFieldId: string | undefined) => void;
}

export function useLastField(): LastField {
  const [field] = useState<LastField>(() => {
    let last: HTMLElement | undefined;
    return {
      note(element) {
        if (element instanceof HTMLElement) {
          last = element;
        }
      },
      focus(firstFieldId) {
        if (last?.isConnected === true) {
          last.focus();
        } else if (firstFieldId !== undefined) {
          focusField(firstFieldId);
        }
      },
    };
  });
  return field;
}
