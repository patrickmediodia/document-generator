/* The drawer over the gallery, which a template's form is shown in. */
import {makeStyles, OverlayDrawer} from '@fluentui/react-components';
import type {ReactElement, ReactNode} from 'react';

// A narrower window, such as a phone's, gives it the whole screen.
const width = 'min(640px, 100vw)';

const useStyles = makeStyles({
  drawer: {
    width,
    // In a low window the whole drawer scrolls, so that its top and bottom do
    // not squeeze out the fields.
    '@media (max-height: 479px)': {overflowY: 'auto'},
  },
});

interface FormDrawerProps {
  /** False slides the drawer away. */
  isOpen: boolean;
  /** Close, Escape or a click beside the drawer. */
  onClose: () => void;
  /** The drawer has slid away. */
  onGone: () => void;
  children: ReactNode;
}

export function FormDrawer({
  isOpen,
  onClose,
  onGone,
  children,
}: FormDrawerProps): ReactElement {
  const styles = useStyles();

  return (
    <OverlayDrawer
      className={styles.drawer}
      position="end"
      open={isOpen}
      onOpenChange={(_event, data) => {
        // The second click of a double click that opened the drawer lands
        // beside it.
        const isSecondClick =
          data.type === 'backdropClick' && data.event.detail > 1;
        if (!data.open && !isSecondClick) {
          onClose();
        }
      }}
      surfaceMotion={{
        onMotionFinish: (_event, data) => {
          if (data.direction === 'exit') {
            onGone();
          }
        },
      }}
    >
      {children}
    </OverlayDrawer>
  );
}
