/* Greets the current account and asks before discarding work across tabs. */
import {
  Button,
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogSurface,
  DialogTitle,
  DialogTrigger,
  makeStyles,
  tokens,
} from '@fluentui/react-components';
import type {ReactElement} from 'react';
import {appName} from '@/app-name.json';

import {belowSmall} from '@/components/breakpoints';
import {useDialogStyles} from '@/components/dialog-styles';
import {countsOncePerPress} from '@/components/repeated-presses';

const useStyles = makeStyles({
  name: {
    marginInlineStart: 'auto',
    minWidth: 0,
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },
  hello: {[belowSmall]: {display: 'none'}},
  exit: {
    flexShrink: 0,
    [belowSmall]: {minWidth: 0, paddingInline: tokens.spacingHorizontalS},
  },
  detail: {overflowWrap: 'anywhere', color: tokens.colorNeutralForeground2},
});

export function Account({
  name,
  signOut,
}: {
  name: string;
  signOut: () => void;
}): ReactElement {
  const styles = useStyles();
  const layout = useDialogStyles();
  return (
    <>
      <span className={styles.name} title={name}>
        <span className={styles.hello}>Hi, </span>
        <bdi>{name}</bdi>
      </span>
      <Dialog>
        <DialogTrigger disableButtonEnhancement>
          <Button className={styles.exit} appearance="subtle">
            Sign out
          </Button>
        </DialogTrigger>
        <DialogSurface className={layout.surface} {...countsOncePerPress}>
          <DialogBody className={layout.body}>
            <DialogTitle>Sign out of {appName}?</DialogTitle>
            <DialogContent className={styles.detail}>
              <p>
                Signed in as <bdi>{name}</bdi>. Signing out discards unsent
                answers in all open tabs.
              </p>
              Your provider stays signed in. On a shared computer, also sign out
              of your provider and close the browser.
            </DialogContent>
            <DialogActions>
              <DialogTrigger action="close" disableButtonEnhancement>
                <Button>Cancel</Button>
              </DialogTrigger>
              <Button appearance="primary" onClick={signOut}>
                Sign out
              </Button>
            </DialogActions>
          </DialogBody>
        </DialogSurface>
      </Dialog>
    </>
  );
}
