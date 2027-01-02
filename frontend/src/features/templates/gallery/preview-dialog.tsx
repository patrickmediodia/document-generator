/* Keeps form access and dismissal available throughout a template preview. */
import {
  Button,
  Caption1,
  Dialog,
  DialogActions,
  DialogSurface,
  DialogTitle,
  makeStyles,
  tokens,
  useMergedRefs,
} from '@fluentui/react-components';
import {useEffect, useLayoutEffect, useRef, useState} from 'react';
import type {ReactElement} from 'react';

import {belowSmall} from '@/components/breakpoints';
import {countsOncePerPress} from '@/components/repeated-presses';
import {isolated} from '@/lib/isolate-name';

import {useOpenForm} from '@/components/form-link';
import {FingerprintPanel} from './fingerprint-panel';
import {useFingerprint} from './use-fingerprint';
import {TemplatePreview} from './template-preview';
import type {TemplateSummary} from '../template-answers';

const useStyles = makeStyles({
  surface: {
    width: 'calc(100% - 48px)',
    maxWidth: '960px',
    height: 'calc(100dvh - 48px)',
    display: 'flex',
    flexDirection: 'column',
    gap: tokens.spacingVerticalM,
    overflowY: 'auto',
    [belowSmall]: {
      width: 'calc(100% - 16px)',
      height: 'calc(100dvh - 16px)',
      padding: tokens.spacingHorizontalS,
      gap: tokens.spacingVerticalS,
    },
  },
  header: {
    display: 'flex',
    flexShrink: 0,
    alignItems: 'start',
    justifyContent: 'space-between',
    gap: tokens.spacingHorizontalS,
  },
  title: {
    overflowWrap: 'anywhere',
    maxHeight: '20dvh',
    overflowY: 'auto',
  },
  details: {
    display: 'flex',
    alignItems: 'center',
    gap: tokens.spacingHorizontalS,
    color: tokens.colorNeutralForeground2,
  },
  reader: {
    flexGrow: 1,
    minHeight: '144px',
    display: 'grid',
    gridTemplateColumns: 'minmax(0, 1fr)',
    gridTemplateRows: 'minmax(0, 1fr)',
    borderRadius: tokens.borderRadiusMedium,
    backgroundColor: tokens.colorNeutralBackground3,
  },
  actions: {
    flexDirection: 'row',
    justifyContent: 'end',
    flexWrap: 'wrap',
  },
});

interface PreviewProps {
  template: TemplateSummary;
  onClose: () => void;
  onLeave: () => void;
}

export function PreviewDialog({
  template,
  onClose,
  onLeave,
}: PreviewProps): ReactElement {
  const styles = useStyles();
  const panel = useFingerprint();
  const name = isolated(template.name);
  const navigateToForm = useOpenForm(template.id);
  const [attempt, setAttempt] = useState(0);
  const surfaceRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    closeRef.current?.focus();
  }, [attempt]);

  useLayoutEffect(() => {
    function dismiss() {
      if (surfaceRef.current) {
        surfaceRef.current.style.display = 'none';
      }
      onClose();
    }
    function visibilityChanged() {
      if (document.hidden) {
        dismiss();
      }
    }
    function restored(event: PageTransitionEvent) {
      if (event.persisted) {
        dismiss();
      }
    }
    window.addEventListener('blur', dismiss);
    window.addEventListener('pagehide', dismiss);
    window.addEventListener('pageshow', restored);
    document.addEventListener('visibilitychange', visibilityChanged);
    return () => {
      window.removeEventListener('blur', dismiss);
      window.removeEventListener('pagehide', dismiss);
      window.removeEventListener('pageshow', restored);
      document.removeEventListener('visibilitychange', visibilityChanged);
    };
  }, [onClose]);

  function openForm() {
    onLeave();
    navigateToForm();
  }

  return (
    <Dialog
      open
      onOpenChange={(_event, data) => {
        if (!data.open) {
          onClose();
        }
      }}
    >
      <DialogSurface
        ref={useMergedRefs(surfaceRef)}
        className={styles.surface}
        aria-label={`Preview of ${name}`}
        {...countsOncePerPress}
        backdrop={countsOncePerPress}
      >
        <div className={styles.header}>
          <DialogTitle className={styles.title}>{name}</DialogTitle>
          <FingerprintPanel template={template} panel={panel} />
        </div>
        <div className={styles.details}>
          <Caption1>
            Shows the uploaded template with its empty fields as boxes, without
            your answers.
          </Caption1>
        </div>
        <div className={styles.reader}>
          <TemplatePreview
            key={attempt}
            templateId={template.id}
            onDismiss={onClose}
            onRetry={() => {
              panel.setSelection(undefined);
              setAttempt(attempt + 1);
            }}
          />
        </div>
        <DialogActions className={styles.actions}>
          <Button ref={useMergedRefs(closeRef)} onClick={onClose}>
            Close
          </Button>
          <Button appearance="primary" onClick={openForm}>
            Use this template
          </Button>
        </DialogActions>
      </DialogSurface>
    </Dialog>
  );
}
