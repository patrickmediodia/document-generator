// Displays a read-only PDF.
import {
  makeStyles,
  Toolbar,
  ToolbarButton,
  tokens,
} from '@fluentui/react-components';
import {ZoomInRegular, ZoomOutRegular} from '@fluentui/react-icons';
import {useLayoutEffect, useRef, useState} from 'react';
import {createReader} from './reader';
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
    position: 'relative',
    overflow: 'auto',
    scrollbarGutter: 'stable',
    overflowAnchor: 'none',
    flexGrow: 1,
    backgroundColor: tokens.colorNeutralBackground3,
    '& .pdfViewer .page.loadingIcon::after': {backgroundImage: 'none'},
  },
});
export function PdfViewer({bytes, onReady, onFailure}: Props) {
  const scroll = useRef<HTMLElement>(null);
  const [label, setLabel] = useState('');
  const reader = useRef<ReturnType<typeof createReader> | null>(null);
  const callbacks = useRef({ready: onReady, failure: onFailure});
  useLayoutEffect(() => {
    callbacks.current = {ready: onReady, failure: onFailure};
  });
  useLayoutEffect(() => {
    const host = scroll.current;
    if (!host) return;
    const instance = createReader(host, setLabel);
    reader.current = instance;
    return instance.dispose;
  }, []);
  useLayoutEffect(() => {
    if (!bytes) return;
    return reader.current?.load(
      import('./adapter').then((module) => module.openPdf),
      bytes,
      {
        ready: () => callbacks.current.ready(),
        failure: () => callbacks.current.failure(),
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
          onClick={() => reader.current?.magnify(0.8)}
          aria-label="Zoom out"
          icon={<ZoomOutRegular />}
        />
        <ToolbarButton
          type="button"
          onClick={() => reader.current?.magnify(1.25)}
          aria-label="Zoom in"
          icon={<ZoomInRegular />}
        />
        <ToolbarButton type="button" onClick={() => reader.current?.magnify(0)}>
          Fit to width
        </ToolbarButton>
      </Toolbar>
      <section
        ref={scroll}
        aria-label="Preview"
        className={styles.scroll}
        tabIndex={0}
      />
    </div>
  );
}
