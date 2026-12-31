/* Keeps the decorative first page separate from the card's controls. */
import {Skeleton, SkeletonItem, makeStyles} from '@fluentui/react-components';
import {DocumentTextRegular} from '@fluentui/react-icons';
import {useLayoutEffect, useRef, useState} from 'react';
import type {ReactElement} from 'react';

import {belowSmall} from '@/components/breakpoints';
import {watchThumbnail} from './thumbnail-queue';
import {loadThumbnail} from './load-thumbnail';

const useStyles = makeStyles({
  paper: {
    width: '78px',
    height: '104px',
    [belowSmall]: {width: '48px', height: '64px'},
  },
  page: {
    width: 'auto',
    height: '104px',
    maxWidth: 'calc(100% - 104px)',
    objectFit: 'contain',
    [belowSmall]: {maxWidth: '48px', height: '64px'},
  },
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

export function Thumbnail({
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
        return;
      }
      try {
        const bitmap = await loadThumbnail(id, signal, checkDistance);
        if (bitmap === 'pending') {
          pending += 1;
          return;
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
    }
    return watchThumbnail(card, show, load);
  }, [id]);
  return (
    <div ref={frameRef} className={className} aria-hidden>
      {state === 'loading' && (
        <Skeleton>
          <SkeletonItem className={styles.paper} />
        </Skeleton>
      )}
      {state === 'failed' ? (
        <DocumentTextRegular />
      ) : (
        <canvas
          className={styles.page}
          hidden={state !== 'ready'}
          width={0}
          height={0}
          ref={canvasRef}
        />
      )}
    </div>
  );
}
