/* Reveals and copies one upload's fingerprint on a card or in preview. */
import {
  Button,
  Caption1,
  makeStyles,
  mergeClasses,
  Subtitle2,
  tokens,
  Tooltip,
  useMergedRefs,
  usePositioning,
  useTimeout,
} from '@fluentui/react-components';
import {CopyRegular, DismissRegular, InfoRegular} from '@fluentui/react-icons';
import {useEffect, useRef} from 'react';
import type {ReactElement} from 'react';

import type {TemplateSummary} from '../template-answers';
import {useCopy} from './use-copy';
import type {FingerprintState} from './use-fingerprint';

const useStyles = makeStyles({
  anchor: {flexShrink: 0, width: 'fit-content'},
  trigger: {
    color: tokens.colorNeutralForeground4,
    ':not(:hover, :focus) svg': {opacity: 0.84},
    ':hover': {color: tokens.colorNeutralForeground1},
    ':focus': {color: tokens.colorNeutralForeground1},
  },
  card: {
    position: 'fixed',
    zIndex: 2,
    width: 'min(300px, 100vw - 40px)',
    boxSizing: 'border-box',
    maxHeight: 'calc(100dvh - 16px)',
    overflowY: 'auto',
    display: 'grid',
    alignItems: 'center',
    gridTemplateColumns: '1fr auto auto',
    gap: tokens.spacingVerticalXS,
    padding: tokens.spacingHorizontalM,
    borderRadius: tokens.borderRadiusMedium,
    boxShadow: tokens.shadow16,
    color: tokens.colorNeutralForeground1,
    backgroundColor: tokens.colorNeutralBackground1,
    '@supports (backdrop-filter: blur(8px))': {
      '@media (forced-colors: none) and (prefers-reduced-transparency: no-preference)':
        {
          backdropFilter: 'blur(8px)',
          backgroundColor: tokens.colorNeutralBackgroundAlpha2,
        },
    },
  },
  heading: {margin: 0},
  value: {
    gridColumn: '1 / -1',
    fontFamily: tokens.fontFamilyMonospace,
    fontSize: tokens.fontSizeBase200,
    lineHeight: tokens.lineHeightBase200,
    maxWidth: '32ch',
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
    <>
      <Subtitle2 as="h3" className={styles.heading}>
        Fingerprint
      </Subtitle2>
      <Tooltip
        content="Copy fingerprint"
        relationship="inaccessible"
        positioning="above-end"
      >
        <Button
          size="small"
          appearance="subtle"
          icon={<CopyRegular />}
          aria-label="Copy fingerprint"
          onClick={copy}
        />
      </Tooltip>
      <Button
        size="small"
        appearance="subtle"
        icon={<DismissRegular />}
        aria-label="Hide fingerprint"
        onClick={onHide}
      />
      <code className={styles.value}>{template.sha256}</code>
      <Caption1 role="status" className={styles.feedback}>
        {outcome === undefined ? null : feedback[outcome]}
      </Caption1>
    </>
  );
}

function useDismissFingerprint(
  open: boolean,
  setSelection: FingerprintState['setSelection'],
) {
  const anchorRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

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
        setSelection(undefined);
      }
    }
    function dismiss(event: PointerEvent) {
      if (
        event.target instanceof Node &&
        anchorRef.current?.contains(event.target) !== true
      ) {
        setSelection(undefined);
      }
    }
    document.addEventListener('keydown', escape, true);
    document.addEventListener('pointerdown', dismiss, true);
    return () => {
      document.removeEventListener('keydown', escape, true);
      document.removeEventListener('pointerdown', dismiss, true);
    };
  }, [open, setSelection]);

  function hide() {
    triggerRef.current?.focus();
    setSelection(undefined);
  }

  return {anchorRef, triggerRef, hide};
}

export function FingerprintPanel({
  template,
  panel: {selection, setSelection},
  label = 'Fingerprint',
  className,
}: {
  template: TemplateSummary;
  panel: FingerprintState;
  label?: string;
  className?: string;
}): ReactElement {
  const styles = useStyles();
  const {id} = template;
  const [deferHide, cancelHide] = useTimeout();
  const hoveredRef = useRef(false);
  const open = selection?.id === id;
  const pinned = open && selection.mode === 'pinned';
  const {targetRef, containerRef} = usePositioning({
    enabled: open,
    position: 'below',
    align: 'end',
    strategy: 'fixed',
    overflowBoundaryPadding: 8,
  });

  const {anchorRef, triggerRef, hide} = useDismissFingerprint(
    open,
    setSelection,
  );

  return (
    <div
      ref={anchorRef}
      className={mergeClasses(styles.anchor, className)}
      onPointerEnter={(event) => {
        if (event.pointerType === 'mouse') {
          cancelHide();
          hoveredRef.current = true;
          if (!open && (!selection || selection.mode === 'hover')) {
            setSelection({id, mode: 'hover'});
          }
        }
      }}
      onPointerLeave={() => {
        hoveredRef.current = false;
        if (open && selection.mode === 'hover') {
          deferHide(() => {
            setSelection((current) =>
              current === selection ? undefined : current,
            );
          }, 300);
        }
      }}
      onFocusCapture={() => {
        cancelHide();
        if (!pinned) {
          setSelection({id, mode: 'focus'});
        }
      }}
      onBlurCapture={(event) => {
        const next = event.relatedTarget;
        if (event.currentTarget.contains(next)) {
          return;
        }
        const hovered = hoveredRef.current;
        setSelection((current) => {
          if (current?.id !== id) {
            return current;
          }
          if (current.mode === 'pinned') {
            return hovered || !(next instanceof Node) ? current : undefined;
          }
          return hovered ? {id, mode: 'hover'} : undefined;
        });
      }}
    >
      <Button
        ref={useMergedRefs(triggerRef, targetRef)}
        appearance="subtle"
        className={styles.trigger}
        icon={<InfoRegular />}
        aria-label={label}
        aria-expanded={open}
        onClick={() => setSelection(pinned ? undefined : {id, mode: 'pinned'})}
      />
      {open && (
        <div
          ref={containerRef}
          className={styles.card}
          role="group"
          aria-label="Fingerprint"
        >
          <FingerprintCard template={template} onHide={hide} />
        </div>
      )}
    </div>
  );
}
