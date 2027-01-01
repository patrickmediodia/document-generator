// Displays a read-only PDF.
import {
  Card,
  makeStyles,
  shorthands,
  Toolbar,
  ToolbarButton,
  tokens,
} from '@fluentui/react-components';
import {ZoomInRegular, ZoomOutRegular} from '@fluentui/react-icons';
import {useCallback, useLayoutEffect, useRef, useState} from 'react';
import type {ReactElement} from 'react';
import {belowSmall} from '@/components/breakpoints';
import {Reader} from './reader';
interface Props {
  bytes: Uint8Array | null;
  onReady: () => void;
  onFailure: () => void;
}
const useStyles = makeStyles({
  root: {
    display: 'flex',
    flexDirection: 'column',
    height: '100%',
    minHeight: 0,
    minWidth: 0,
  },
  tools: {
    flexWrap: 'wrap',
    gap: tokens.spacingHorizontalXS,
    justifyContent: 'center',
  },
  scroll: {
    display: 'block',
    padding: `${tokens.spacingVerticalXXL} ${tokens.spacingHorizontalXXXL}`,
    [belowSmall]: {
      padding: `${tokens.spacingVerticalM} ${tokens.spacingHorizontalXS}`,
    },
    borderRadius: 0,
    overflow: 'auto',
    '::after': {display: 'none'},
    border: `${tokens.strokeWidthThick} solid transparent`,
    ':focus-visible': shorthands.borderColor(tokens.colorStrokeFocus2),
    scrollbarGutter: 'stable both-edges',
    overflowAnchor: 'none',
    flexGrow: 1,
    backgroundColor: tokens.colorNeutralBackground3,
    // With a gutter on both edges, Chromium stops one gutter short of the end.
    '& [data-wide]': {
      minWidth: 'fit-content',
      paddingInlineEnd: tokens.spacingHorizontalL,
    },
    // The outline shows the page's edge in forced colors, which drop shadows.
    '& .pdfViewer .page': {
      boxShadow: tokens.shadow8,
      outline: `${tokens.strokeWidthThin} solid transparent`,
    },
    '& .pdfViewer .page.loadingIcon::after': {backgroundImage: 'none'},
  },
});
async function loadAdapter() {
  const adapter = await import('./adapter');
  return adapter.openPdf;
}

export function PdfViewer({bytes, onReady, onFailure}: Props): ReactElement {
  const [label, setLabel] = useState('');
  const readerRef = useRef<Reader | null>(null);
  const callbacksRef = useRef({ready: onReady, failure: onFailure});
  useLayoutEffect(() => {
    callbacksRef.current = {ready: onReady, failure: onFailure};
  });
  const attachReader = useCallback((host: HTMLDivElement | null) => {
    readerRef.current?.dispose();
    readerRef.current = host ? new Reader(host, setLabel) : null;
  }, []);
  useLayoutEffect(() => {
    if (!bytes) {
      return undefined;
    }
    return readerRef.current?.load(loadAdapter(), bytes, {
      ready: () => callbacksRef.current.ready(),
      failure: () => callbacksRef.current.failure(),
    });
  }, [bytes]);
  const styles = useStyles();
  return (
    <div className={styles.root}>
      <Toolbar aria-label="Preview controls" className={styles.tools}>
        {label}
        <ToolbarButton
          type="button"
          onClick={() => readerRef.current?.magnify(0.8)}
          aria-label="Zoom out"
          icon={<ZoomOutRegular />}
        />
        <ToolbarButton
          type="button"
          onClick={() => readerRef.current?.magnify(1.25)}
          aria-label="Zoom in"
          icon={<ZoomInRegular />}
        />
        <ToolbarButton
          type="button"
          onClick={() => readerRef.current?.magnify(0)}
        >
          Fit to width
        </ToolbarButton>
      </Toolbar>
      <Card
        appearance="subtle"
        focusMode="tab-only"
        role="region"
        ref={attachReader}
        aria-label="Preview"
        className={styles.scroll}
      />
    </div>
  );
}
