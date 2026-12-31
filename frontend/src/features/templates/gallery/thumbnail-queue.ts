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

const tasks = new Map<Element, (nearby: boolean) => void>();
let observer: IntersectionObserver | undefined;

function pause() {
  observer?.disconnect();
  observer = undefined;
  for (const update of tasks.values()) {
    update(false);
  }
}

function resume() {
  if (observer || document.hidden) {
    return;
  }
  observer = new IntersectionObserver(
    (entries, source) => {
      if (source === observer) {
        for (const entry of entries) {
          tasks.get(entry.target)?.(entry.isIntersecting);
        }
      }
    },
    {rootMargin: `${margin}px`},
  );
  for (const target of tasks.keys()) {
    observer.observe(target);
  }
}

function visibilityChanged() {
  if (document.hidden) {
    pause();
  } else {
    resume();
  }
}

export function useThumbnailQueue(isShown: boolean): void {
  useLayoutEffect(() => {
    if (!isShown || typeof IntersectionObserver === 'undefined') {
      return undefined;
    }
    const controller = new AbortController();
    const {signal} = controller;
    window.addEventListener('blur', pause, {signal});
    window.addEventListener('focus', resume, {signal});
    window.addEventListener('pagehide', pause, {signal});
    window.addEventListener('pageshow', resume, {signal});
    document.addEventListener('visibilitychange', visibilityChanged, {signal});
    resume();
    return () => {
      controller.abort();
      pause();
    };
  }, [isShown]);
}

export function watchThumbnail(
  card: Element,
  show: (nearby: boolean) => void,
  draw: (signal: AbortSignal, checkDistance: () => void) => Promise<void>,
): () => void {
  let controller: AbortController | undefined;
  async function start() {
    const attempt = controller;
    if (attempt && near(card)) {
      await draw(attempt.signal, () => {
        if (!near(card)) {
          attempt.abort();
        }
      });
    }
  }
  function update(nearby: boolean) {
    if (nearby && !controller) {
      controller = new AbortController();
      show(true);
      waiting.add(start);
      startNext();
    } else if (!nearby && controller) {
      controller.abort();
      controller = undefined;
      waiting.delete(start);
      show(false);
    }
  }
  tasks.set(card, update);
  observer?.observe(card);
  return () => {
    update(false);
    observer?.unobserve(card);
    tasks.delete(card);
  };
}
