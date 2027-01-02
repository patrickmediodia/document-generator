/* Holds a move away from a form until the person decides about the answers. */
import {useBlocker, useRouter} from '@tanstack/react-router';
import {useCallback, useEffect, useRef, useState} from 'react';

import type {Closing} from '@/features/form/close-question';
import {keepLastAnswersCheck} from '@/lib/answers-at-risk';

export function useCloseForm(
  isOpen: boolean,
  visit: number,
): {close: () => void; closing: Closing} {
  const router = useRouter();
  const checkRef = useRef<() => boolean>(null);
  const leavingRef = useRef(false);
  const [asked, setAsked] = useState(false);
  const setCheck = useCallback((check: (() => boolean) | null) => {
    checkRef.current = check;
    keepLastAnswersCheck(check);
  }, []);
  const wouldLose = useCallback(
    () => !leavingRef.current && checkRef.current?.() === true,
    [],
  );
  const blocker = useBlocker({
    disabled: !isOpen,
    withResolver: true,
    shouldBlockFn: wouldLose,
    enableBeforeUnload: wouldLose,
  });
  const backAtForm =
    blocker.status === 'blocked' &&
    blocker.next.pathname === blocker.current.pathname;
  if (asked && backAtForm) {
    setAsked(false);
  }

  useEffect(() => {
    leavingRef.current = false;
  }, [visit]);
  useEffect(() => {
    // Forward while Back is waiting already returned to the form. Reset would reload it.
    if (backAtForm) {
      blocker.proceed();
    }
  }, [backAtForm, blocker]);

  function stay() {
    setAsked(false);
    blocker.reset?.();
  }
  function leave() {
    if (leavingRef.current) {
      return;
    }
    leavingRef.current = true;
    setAsked(false);
    if (blocker.status === 'blocked') {
      blocker.proceed();
    } else if (router.state.location.state.fromGallery === true) {
      router.history.back({ignoreBlocker: true});
    } else {
      void router.navigate({
        to: '/',
        replace: true,
        resetScroll: false,
        ignoreBlocker: true,
      });
    }
  }
  function close() {
    if (wouldLose()) {
      setAsked(true);
    } else {
      leave();
    }
  }
  return {
    close,
    closing: {
      checkRef: setCheck,
      isAsked: asked || (blocker.status === 'blocked' && !backAtForm),
      onStay: stay,
      onDiscard: leave,
    },
  };
}
