/* Brings in populated results when the user changes layout. */
import {motionTokens} from '@fluentui/react-components';
import {useLayoutEffect, useRef} from 'react';
import type {RefObject} from 'react';

import type {View} from '../gallery-context';
import type {TemplateSummary} from '../template-answers';

interface Results {
  view: View;
  isCovered: boolean;
  matches: TemplateSummary[];
  messageId: number;
}

function enter(results: Element) {
  const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
  if (preference.matches || results.contains(document.activeElement)) {
    return undefined;
  }
  const entrance = results.animate(
    [
      {opacity: 0.65, transform: 'translateY(4px)'},
      {opacity: 1, transform: 'none'},
    ],
    {
      duration: motionTokens.durationNormal,
      easing: motionTokens.curveDecelerateMid,
    },
  );
  function stop() {
    entrance.cancel();
    results.removeEventListener('focusin', stop);
    preference.removeEventListener('change', stop);
  }
  results.addEventListener('focusin', stop);
  preference.addEventListener('change', stop);
  entrance.onfinish = stop;
  return stop;
}

export function useViewEntrance(
  page: RefObject<HTMLElement | null>,
  {view, isCovered, matches, messageId}: Results,
): void {
  const previousRef = useRef<Results>({view, isCovered, matches, messageId});
  useLayoutEffect(() => {
    const last = previousRef.current;
    previousRef.current = {view, isCovered, matches, messageId};
    if (
      view === last.view ||
      isCovered ||
      last.isCovered ||
      matches !== last.matches ||
      messageId !== last.messageId
    ) {
      return undefined;
    }
    const results = page.current?.querySelector(':scope > ul, :scope > table');
    return results ? enter(results) : undefined;
  }, [page, view, isCovered, matches, messageId]);
}
