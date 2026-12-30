/* Keeps form access and dismissal available throughout a template preview. */
import {
  Button,
  Caption1,
  Dialog,
  DialogActions,
  DialogSurface,
  DialogTitle,
  makeStyles,
  Spinner,
  tokens,
  useMergedRefs,
} from '@fluentui/react-components';
import {useEffect, useRef} from 'react';
import type {ReactElement} from 'react';

import {belowSmall} from '@/components/breakpoints';
import {countsOncePerPress} from '@/components/repeated-presses';
import {isolated} from '@/lib/isolate-name';

import {useOpenForm} from '@/components/form-link';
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
  title: {
    overflowWrap: 'anywhere',
    maxHeight: '20dvh',
    overflowY: 'auto',
    flexShrink: 0,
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
  const navigateToForm = useOpenForm(template.id);
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    closeRef.current?.focus();
  }, []);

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
        className={styles.surface}
        {...countsOncePerPress}
        backdrop={countsOncePerPress}
      >
        <DialogTitle
          className={styles.title}
        >{`Preview of ${isolated(template.name)}`}</DialogTitle>
        <div className={styles.details}>
          <Caption1>Fields are blank in this preview.</Caption1>
        </div>
        <div className={styles.reader}>
          <Spinner label="Making the preview…" />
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
