/* The drawer over the gallery, which a template's form is shown in. */
import {
  makeStaticStyles,
  makeStyles,
  OverlayDrawer,
  tokens,
  useMergedRefs,
} from '@fluentui/react-components';
import {useEffect, useRef} from 'react';
import type {ReactElement, ReactNode} from 'react';

// A narrower window, such as a phone's, gives it the whole screen. A share of
// the window leaves its scroll bar out, which vw would not.
const width = 'min(640px, 100%)';

// Fluent locks the page's scrolling only if it scrolls as the drawer opens,
// which a gallery that is still loading does not.
const useScrollLock = makeStaticStyles({
  // The scroll bar's place is kept, so that nothing moves sideways without it.
  html: {scrollbarGutter: 'stable'},
  'html:has([data-form-drawer])': {overflowY: 'hidden'},
});

const useStyles = makeStyles({
  drawer: {
    width,
    // The whole drawer scrolls when its top and bottom leave the fields too
    // little room.
    overflowY: 'auto',
    // A field that takes focus is shown whole when the drawer is what scrolls.
    scrollPaddingBlock: tokens.spacingVerticalXL,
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
  useScrollLock();
  const styles = useStyles();
  const drawerRef = useRef<HTMLDivElement>(null);
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const ref = useMergedRefs(drawerRef);

  // Focus belongs on the title. Fluent gives it to Close when the drawer opens
  // with its content already there: a form that loads after an earlier one, or
  // one that Forward brings back before the drawer has slid away.
  useEffect(() => {
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- this must run after the drawer's own effect, which gives Close the focus
    if (isOpen) {
      drawerRef.current?.querySelector('h1')?.focus();
    }
  }, [isOpen]);

  return (
    <OverlayDrawer
      ref={ref}
      data-form-drawer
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
