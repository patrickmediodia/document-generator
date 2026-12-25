/* Shows a template's whole hash, and copies it. */
import {
  Button,
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogSurface,
  DialogTitle,
  makeStyles,
  tokens,
} from '@fluentui/react-components';
import {CopyRegular} from '@fluentui/react-icons';
import type {ReactElement} from 'react';

import type {TemplateSummary} from '../template-answers';
import {useCopy} from './use-copy';

const useStyles = makeStyles({
  // On a short screen the whole dialog scrolls, so a long title cannot push the
  // buttons out of reach.
  surface: {overflowY: 'auto'},
  body: {maxHeight: 'none'},
  title: {overflowWrap: 'anywhere'},
  text: {marginBlock: tokens.spacingVerticalS},
  hash: {
    display: 'block',
    padding: tokens.spacingHorizontalM,
    borderRadius: tokens.borderRadiusMedium,
    backgroundColor: tokens.colorNeutralBackground3,
    fontFamily: tokens.fontFamilyMonospace,
  },
  // A margin parts the groups, so that a selection has no spaces.
  group: {display: 'inline-block', marginInlineEnd: tokens.spacingHorizontalS},
  refused: {color: tokens.colorPaletteRedForeground1},
});

const outcomes = {
  copied: 'Fingerprint copied.',
  refused:
    "The browser didn't copy it. Select the characters and copy them yourself.",
};

function inGroups(hash: string) {
  const groups = hash.match(/.{1,8}/gu) ?? [];
  // The same group can come twice.
  return groups.map((group, position) => ({key: `${position}`, group}));
}

interface FingerprintDialogProps {
  template: TemplateSummary;
  onClose: () => void;
}

export function FingerprintDialog({
  template: {name, sha256},
  onClose,
}: FingerprintDialogProps): ReactElement {
  const styles = useStyles();
  const {outcome, copy} = useCopy(sha256);

  return (
    <Dialog
      open
      onOpenChange={(_event, data) => {
        if (!data.open) {
          onClose();
        }
      }}
    >
      <DialogSurface className={styles.surface}>
        <DialogBody className={styles.body}>
          <DialogTitle className={styles.title} action={null}>
            {`Fingerprint of "${name}"`}
          </DialogTitle>
          <DialogContent>
            <p className={styles.text}>SHA-256 hash of the uploaded file</p>
            <code className={styles.hash}>
              {inGroups(sha256).map(({key, group}) => (
                <span key={key} className={styles.group}>
                  {group}
                </span>
              ))}
            </code>
            <p className={styles.text}>
              Files with the same 64 characters are exactly the same. Saving a
              file again in Word can change its fingerprint, even if the text is
              the same.
            </p>
            <div
              role="status"
              className={outcome === 'refused' ? styles.refused : undefined}
            >
              {outcome === undefined ? null : outcomes[outcome]}
            </div>
          </DialogContent>
          <DialogActions>
            <Button onClick={onClose}>Close</Button>
            <Button appearance="primary" icon={<CopyRegular />} onClick={copy}>
              Copy fingerprint
            </Button>
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}
