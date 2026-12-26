/* Invites a drop while a file is dragged over the page. */
import {makeStyles, Subtitle2, tokens} from '@fluentui/react-components';
import {ArrowUploadRegular} from '@fluentui/react-icons';
import type {ReactElement} from 'react';

const useStyles = makeStyles({
  overlay: {
    position: 'fixed',
    // Below the 48 px app bar, 8 px from each edge.
    top: '56px',
    bottom: tokens.spacingVerticalS,
    insetInline: tokens.spacingHorizontalS,
    zIndex: 1,
    // Otherwise the overlay itself would take the drag.
    pointerEvents: 'none',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    rowGap: tokens.spacingVerticalS,
    backgroundColor: tokens.colorBrandBackground2,
    color: tokens.colorBrandForeground2,
    borderRadius: tokens.borderRadiusXLarge,
    border: `${tokens.strokeWidthThick} dashed ${tokens.colorBrandStroke1}`,
  },
  icon: {fontSize: '48px'},
});

export function DropOverlay(): ReactElement {
  const styles = useStyles();

  return (
    <div className={styles.overlay}>
      <ArrowUploadRegular className={styles.icon} />
      <Subtitle2>Drop a Word file to upload it</Subtitle2>
    </div>
  );
}
