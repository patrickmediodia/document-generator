/* Limits thumbnail work in this tab to two cards near the viewport. */
import {useLayoutEffect} from 'react';

const margin = 300;
const waiting = new Set<() => Promise<void>>();
let running = 0;

function startNext() {
  const maxInFlight = 2;
  const next = waiting.values().next().value;
  if (!next || running >= maxInFlight) {
    return;
  }
  waiting.delete(next);
  running += 1;
  void next().finally(() => {
    running -= 1;
    startNext();
  });
}

function near(card: Element) {
  const {top, bottom} = card.getBoundingClientRect();
  return (
    card.isConnected && bottom >= -margin && top <= window.innerHeight + margin
  );
}

type Action = 'load' | 'stop' | 'reset' | 'hide' | 'clear';
const tasks = new Map<Element, (action: Action) => void>();
const maxHiddenPictures = 50;
/** The cards that a search hides and that keep a picture, first hidden first. */
const hiddenKept = new Set<(action: Action) => void>();
let observer: IntersectionObserver | undefined;

let covered = false;

function blocked() {
  return covered || document.hidden;
}

function updateAll(action: Action) {
  for (const update of tasks.values()) {
    update(action);
  }
}

function disconnect() {
  observer?.disconnect();
  observer = undefined;
}

function leave() {
  disconnect();
  updateAll('clear');
}

function actionFor({isIntersecting, target}: IntersectionObserverEntry) {
  if (isIntersecting) {
    return blocked() ? undefined : 'load';
  }
  return target.hasAttribute('hidden') ? 'hide' : 'clear';
}

function resume() {
  if (observer || blocked() || typeof IntersectionObserver === 'undefined') {
    return;
  }
  observer = new IntersectionObserver(
    (entries, source) => {
      if (source === observer) {
        for (const entry of entries) {
          const action = actionFor(entry);
          if (action !== undefined) {
            tasks.get(entry.target)?.(action);
          }
        }
        // After the cards that come back have left, drop the last ones hidden.
        for (const update of [...hiddenKept].slice(maxHiddenPictures)) {
          update('clear');
        }
      }
    },
    {rootMargin: `${margin}px`},
  );
  for (const target of tasks.keys()) {
    observer.observe(target);
  }
}

function stopOrRestart() {
  if (blocked()) {
    updateAll('stop');
  } else {
    updateAll('reset');
    disconnect();
    resume();
  }
}

export function useThumbnailQueue(isShown: boolean, matches: unknown): void {
  useLayoutEffect(() => {
    covered = !isShown;
    stopOrRestart();
  }, [isShown]);
  // An observer reports only changes, so a card that a search brings back far
  // from view would keep its picture. A new observer reports every card.
  useLayoutEffect(() => {
    disconnect();
    resume();
  }, [matches]);
  useLayoutEffect(() => {
    const controller = new AbortController();
    const {signal} = controller;
    window.addEventListener('pagehide', leave, {signal});
    window.addEventListener('pageshow', resume, {signal});
    document.addEventListener('visibilitychange', stopOrRestart, {signal});
    return () => {
      controller.abort();
      leave();
    };
  }, []);
}

export function watchThumbnail(
  card: Element,
  show: (nearby: boolean) => void,
  draw: (signal: AbortSignal, checkDistance: () => void) => Promise<boolean>,
): () => void {
  let controller: AbortController | undefined;
  let finished: AbortController | undefined;
  async function start() {
    const attempt = controller;
    if (attempt && near(card)) {
      const isFinal = await draw(attempt.signal, () => {
        if (!near(card)) {
          attempt.abort();
        }
      });
      if (isFinal) {
        finished = attempt;
      }
    }
  }
  function isDrawn() {
    return controller !== undefined && finished === controller;
  }
  function load() {
    if (!controller) {
      controller = new AbortController();
      show(true);
      waiting.add(start);
      startNext();
    }
  }
  function release(isPaused: boolean) {
    controller?.abort();
    waiting.delete(start);
    if (controller && !isPaused) {
      controller = undefined;
      show(false);
    }
  }
  function update(action: Action) {
    if (action === 'load' || action === 'clear') {
      hiddenKept.delete(update);
    }
    if (action === 'load') {
      load();
    } else if (action === 'hide' && isDrawn()) {
      hiddenKept.add(update);
    } else if (!(action === 'reset' && isDrawn())) {
      release(action === 'stop');
    }
  }
  tasks.set(card, update);
  observer?.observe(card);
  return () => {
    update('clear');
    observer?.unobserve(card);
    tasks.delete(card);
  };
}
