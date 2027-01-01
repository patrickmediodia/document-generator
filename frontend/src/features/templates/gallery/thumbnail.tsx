/* Keeps the decorative first page separate from the card's controls. */
import {
  Skeleton,
  SkeletonItem,
  makeStyles,
  mergeClasses,
  tokens,
} from '@fluentui/react-components';
import {DocumentTextRegular} from '@fluentui/react-icons';
import {memo, useLayoutEffect, useRef, useState} from 'react';
import type {ReactElement} from 'react';

import {belowSmall} from '@/components/breakpoints';
import {watchThumbnail} from './thumbnail-queue';
import {loadThumbnail} from './load-thumbnail';

const paper = {
  position: 'absolute',
  top: tokens.spacingVerticalS,
  width: `calc(100% - 2 * ${tokens.spacingHorizontalS})`,
  [belowSmall]: {
    top: tokens.spacingVerticalXS,
    width: `calc(100% - 2 * ${tokens.spacingHorizontalXS})`,
  },
} as const;

const placeholder = {
  ...paper,
  bottom: 0,
  [belowSmall]: {...paper[belowSmall], bottom: 'auto', aspectRatio: '3 / 4'},
} as const;

const useStyles = makeStyles({
  frame: {position: 'relative', overflow: 'hidden'},
  paper,
  placeholder,
  stencil: {
    '::before': {
      ...placeholder,
      content: '""',
      backgroundColor: tokens.colorNeutralStencil1,
    },
  },
  ready: {
    '::before': {opacity: 0},
    '@media (prefers-reduced-motion: no-preference)': {
      '::before': {
        transitionProperty: 'opacity',
        transitionDuration: tokens.durationFast,
      },
      '& canvas': {
        animationName: {from: {opacity: 0}, to: {opacity: 1}},
        animationDuration: tokens.durationFast,
        animationTimingFunction: tokens.curveDecelerateMin,
      },
    },
  },
  wave: {height: '100%'},
});

function draw(page: HTMLCanvasElement, bitmap: ImageBitmap) {
  page.width = bitmap.width;
  page.height = bitmap.height;
  const context = page.getContext('2d');
  if (!context) {
    throw new Error('Canvas unavailable');
  }
  context.drawImage(bitmap, 0, 0);
}

function FirstPage({
  id,
  className,
}: {
  id: string;
  className: string;
}): ReactElement {
  const styles = useStyles();
  const frameRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [state, setState] = useState<'idle' | 'loading' | 'ready' | 'failed'>(
    typeof IntersectionObserver === 'undefined' ? 'failed' : 'idle',
  );
  useLayoutEffect(() => {
    const card = frameRef.current?.closest('li');
    if (!card || !canvasRef.current) {
      return undefined;
    }
    const maxPendingRetries = 1;
    let pending = 0;
    function show(nearby: boolean) {
      if (!nearby && canvasRef.current) {
        canvasRef.current.width = 0;
      }
      if (canvasRef.current) {
        setState(nearby ? 'loading' : 'idle');
      }
    }
    async function load(signal: AbortSignal, checkDistance: () => void) {
      if (pending > maxPendingRetries || !canvasRef.current) {
        return false;
      }
      try {
        const bitmap = await loadThumbnail(id, signal, checkDistance);
        if (bitmap === 'pending') {
          pending += 1;
          return false;
        }
        try {
          if (!signal.aborted) {
            draw(canvasRef.current, bitmap);
            setState('ready');
          }
        } finally {
          bitmap.close();
        }
      } catch {
        if (!signal.aborted) {
          setState('failed');
        }
      }
      return !signal.aborted;
    }
    return watchThumbnail(card, show, load);
  }, [id]);
  return (
    <div
      ref={frameRef}
      className={mergeClasses(
        className,
        styles.frame,
        state !== 'failed' && styles.stencil,
        state === 'ready' && styles.ready,
      )}
      aria-hidden
    >
      {state === 'loading' && (
        <Skeleton className={styles.placeholder}>
          <SkeletonItem className={styles.wave} />
        </Skeleton>
      )}
      {state === 'failed' ? (
        <DocumentTextRegular />
      ) : (
        <canvas
          className={styles.paper}
          hidden={state !== 'ready'}
          width={0}
          height={0}
          ref={canvasRef}
        />
      )}
    </div>
  );
}

export const Thumbnail = memo(FirstPage);
