/* Keeps the upload fingerprint available above the preview. */
import {
  Button,
  Caption1,
  makeStyles,
  tokens,
  useMergedRefs,
} from '@fluentui/react-components';
import {
  CopyRegular,
  DismissRegular,
  FingerprintRegular,
} from '@fluentui/react-icons';
import {useEffect, useRef, useState} from 'react';
import type {ReactElement} from 'react';

import {formatDate} from '../format-date';
import type {TemplateSummary} from '../template-answers';
import {useCopy} from './use-copy';

const useStyles = makeStyles({
  anchor: {position: 'relative', flexShrink: 0},
  floating: {
    position: 'absolute',
    zIndex: 1,
    top: '100%',
    insetInlineStart: 0,
    paddingTop: tokens.spacingVerticalXS,
    width: 'min(300px, 100vw - 32px)',
  },
  card: {
    display: 'grid',
    gridTemplateColumns: '1fr auto',
    gap: tokens.spacingVerticalXS,
    padding: tokens.spacingHorizontalM,
    borderRadius: tokens.borderRadiusMedium,
    boxShadow: tokens.shadow16,
    color: tokens.colorNeutralForeground1,
    backgroundColor: tokens.colorNeutralBackground1,
  },
  value: {
    gridColumn: '1 / -1',
    fontFamily: tokens.fontFamilyMonospace,
    overflowWrap: 'anywhere',
    userSelect: 'all',
  },
  feedback: {gridColumn: '1 / -1'},
});

const feedback = {
  copied: 'Copied',
  refused: 'Select the fingerprint to copy it manually.',
};

function FingerprintCard({
  template,
  onHide,
}: {
  template: TemplateSummary;
  onHide: () => void;
}): ReactElement {
  const styles = useStyles();
  const {copy, outcome} = useCopy(template.sha256);
  return (
    <div className={styles.floating}>
      <div className={styles.card} role="group" aria-label="Fingerprint">
        <code className={styles.value}>{template.sha256}</code>
        <Button icon={<CopyRegular />} onClick={copy}>
          Copy fingerprint
        </Button>
        <Button
          appearance="subtle"
          icon={<DismissRegular />}
          aria-label="Hide fingerprint"
          onClick={onHide}
        />
        <Caption1 role="status" className={styles.feedback}>
          {outcome === undefined
            ? `Uploaded ${formatDate(template.uploaded_at)}`
            : feedback[outcome]}
        </Caption1>
      </div>
    </div>
  );
}

export function PreviewFingerprint({
  template,
}: {
  template: TemplateSummary;
}): ReactElement {
  const styles = useStyles();
  const [mode, setMode] = useState<'closed' | 'hover' | 'pinned'>('closed');
  const anchorRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const open = mode !== 'closed';

  function hide() {
    setMode('closed');
    triggerRef.current?.focus();
  }

  useEffect(() => {
    if (!open) {
      return undefined;
    }
    function escape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.stopPropagation();
        event.preventDefault();
        if (anchorRef.current?.contains(document.activeElement) === true) {
          triggerRef.current?.focus();
        }
        setMode('closed');
      }
    }
    function dismiss(event: PointerEvent) {
      if (
        event.target instanceof Node &&
        anchorRef.current?.contains(event.target) !== true
      ) {
        setMode('closed');
      }
    }
    document.addEventListener('keydown', escape, true);
    document.addEventListener('pointerdown', dismiss, true);
    return () => {
      document.removeEventListener('keydown', escape, true);
      document.removeEventListener('pointerdown', dismiss, true);
    };
  }, [open]);

  return (
    <div
      ref={anchorRef}
      className={styles.anchor}
      onPointerEnter={(event) => {
        if (!open && event.pointerType === 'mouse') {
          setMode('hover');
        }
      }}
      onPointerLeave={(event) => {
        if (
          mode === 'hover' &&
          !event.currentTarget.contains(document.activeElement)
        ) {
          setMode('closed');
        }
      }}
      onBlurCapture={(event) => {
        if (
          event.relatedTarget instanceof Node &&
          !event.currentTarget.contains(event.relatedTarget)
        ) {
          setMode('closed');
        }
      }}
    >
      <Button
        ref={useMergedRefs(triggerRef)}
        icon={<FingerprintRegular />}
        aria-expanded={open}
        onClick={() => setMode(mode === 'pinned' ? 'closed' : 'pinned')}
      >
        Fingerprint
      </Button>
      {open && <FingerprintCard template={template} onHide={hide} />}
    </div>
  );
}
