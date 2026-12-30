// Displays a read-only PDF.
import {
  Card,
  makeStyles,
  Toolbar,
  ToolbarButton,
  tokens,
} from '@fluentui/react-components';
import {ZoomInRegular, ZoomOutRegular} from '@fluentui/react-icons';
import {useCallback, useLayoutEffect, useRef, useState} from 'react';
import type {ReactElement} from 'react';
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
    padding: 0,
    borderRadius: 0,
    overflow: 'auto',
    '::after': {display: 'none'},
    ':focus-visible': {
      outlineStyle: 'solid',
      outlineWidth: tokens.strokeWidthThick,
      outlineColor: tokens.colorStrokeFocus2,
      outlineOffset: `calc(-1 * ${tokens.strokeWidthThick})`,
    },
    scrollbarGutter: 'stable',
    overflowAnchor: 'none',
    flexGrow: 1,
    backgroundColor: tokens.colorNeutralBackground3,
    '& .pdfViewer .page.loadingIcon::after': {backgroundImage: 'none'},
  },
});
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
    return readerRef.current?.load(
      import('./adapter').then((module) => module.openPdf),
      bytes,
      {
        ready: () => callbacksRef.current.ready(),
        failure: () => callbacksRef.current.failure(),
      },
    );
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
