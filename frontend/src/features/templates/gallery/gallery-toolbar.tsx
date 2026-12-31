/* The gallery's heading, the way to the recycle bin and its controls. */
import {
  Button,
  makeStyles,
  Menu,
  MenuList,
  MenuPopover,
  MenuTrigger,
  Tooltip,
  useMergedRefs,
  tokens,
  typographyStyles,
} from '@fluentui/react-components';
import {BinRecycleRegular, MoreHorizontalRegular} from '@fluentui/react-icons';
import type {ReactElement, ReactNode, Ref} from 'react';

import {belowSmall} from '@/components/breakpoints';
import {AppMenuItem} from '@/components/app-links';

const useStyles = makeStyles({
  toolbar: {
    display: 'flex',
    flexWrap: 'wrap',
    alignItems: 'center',
    columnGap: tokens.spacingHorizontalS,
    rowGap: tokens.spacingVerticalM,
    [belowSmall]: {justifyContent: 'space-between'},
  },
  heading: {
    ...typographyStyles.title2,
    margin: 0,
    marginInlineEnd: 'auto',
    [belowSmall]: {...typographyStyles.title3, width: '100%'},
  },
});

interface GalleryToolbarProps {
  headingRef: Ref<HTMLHeadingElement>;
  moreButtonRef: Ref<HTMLButtonElement>;
  children: ReactNode;
}

export function GalleryToolbar({
  headingRef,
  moreButtonRef,
  children,
}: GalleryToolbarProps): ReactElement {
  const styles = useStyles();

  return (
    <div className={styles.toolbar}>
      <h1 ref={headingRef} tabIndex={-1} className={styles.heading}>
        Templates
      </h1>
      {children}
      <Menu positioning={{position: 'below', align: 'end'}}>
        <MenuTrigger disableButtonEnhancement>
          <Tooltip content="More" relationship="inaccessible">
            <Button
              ref={useMergedRefs(moreButtonRef)}
              appearance="subtle"
              aria-label="More"
              icon={<MoreHorizontalRegular />}
            />
          </Tooltip>
        </MenuTrigger>
        <MenuPopover>
          <MenuList>
            <AppMenuItem
              icon={<BinRecycleRegular />}
              to="/recycle-bin"
              preload={false}
            >
              Recycle bin
            </AppMenuItem>
          </MenuList>
        </MenuPopover>
      </Menu>
    </div>
  );
}
