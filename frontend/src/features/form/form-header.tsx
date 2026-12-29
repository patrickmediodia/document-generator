/* The top of the form's drawer: what the drawer holds, and Close. */
import {
  Button,
  DialogTrigger,
  DrawerHeader,
  DrawerHeaderTitle,
  makeStyles,
  useMergedRefs,
} from '@fluentui/react-components';
import {DismissRegular} from '@fluentui/react-icons';
import {useEffect, useRef} from 'react';
import type {ReactElement, RefObject} from 'react';

import {appName} from '@/app-name.json';
import {isolated} from '@/lib/isolate-name';

const useStyles = makeStyles({
  // Stays whole when a long name needs more than one line.
  title: {alignItems: 'flex-start'},
  name: {margin: 0, minWidth: 0, overflowWrap: 'anywhere'},
});

interface DrawerTopProps {
  title: string;
  headingRef?: RefObject<HTMLHeadingElement | null> | undefined;
}

export function DrawerTop({title, headingRef}: DrawerTopProps): ReactElement {
  const styles = useStyles();
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const ref = useMergedRefs(headingRef);

  return (
    <DrawerHeader>
      <DrawerHeaderTitle
        className={styles.title}
        heading={{as: 'h1', ref, tabIndex: -1, className: styles.name}}
        action={
          // The drawer hears this as a request to close.
          <DialogTrigger action="close" disableButtonEnhancement>
            <Button
              appearance="subtle"
              icon={<DismissRegular />}
              aria-label="Close"
              title="Close"
            />
          </DialogTrigger>
        }
      >
        {title}
      </DrawerHeaderTitle>
    </DrawerHeader>
  );
}

/** A form's heading, which takes focus and names the browser's tab. */
export function FormHeader({name}: {name: string}): ReactElement {
  const headingRef = useRef<HTMLHeadingElement>(null);

  // A restored template can change its name, which moves no focus.
  useEffect(() => headingRef.current?.focus(), []);

  useEffect(() => {
    const title = document.head.querySelector('title');
    if (!title) {
      return undefined;
    }
    const before = title.text;
    title.text = `${isolated(name)} - ${appName}`;
    return () => {
      title.text = before;
    };
  }, [name]);

  return <DrawerTop title={name} headingRef={headingRef} />;
}
