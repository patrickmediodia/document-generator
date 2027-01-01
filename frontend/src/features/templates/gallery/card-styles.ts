/* Layout of gallery cards and their grid. */
import {makeStyles, tokens} from '@fluentui/react-components';

import {belowSmall} from '@/components/breakpoints';

export const useCardStyles = makeStyles({
  grid: {
    listStyleType: 'none',
    margin: 0,
    padding: 0,
    display: 'grid',
    // The class's own display would otherwise show a hidden grid.
    '[hidden]': {display: 'none'},
    gap: tokens.spacingHorizontalL,
    gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 232px), 1fr))',
    [belowSmall]: {gridTemplateColumns: '1fr', gap: tokens.spacingVerticalS},
  },
  card: {
    isolation: 'isolate',
    height: '100%',
    boxSizing: 'border-box',
    padding: 0,
    display: 'grid',
    gap: 0,
    gridTemplateColumns: 'minmax(0, 1fr) auto',
    gridTemplateRows: 'auto 1fr',
    [belowSmall]: {
      gridTemplateColumns: '64px minmax(0, 1fr) auto',
      gridTemplateRows: 'auto',
    },
  },
  preview: {
    gridColumn: '1 / -1',
    height: '120px',
    display: 'grid',
    placeItems: 'center',
    backgroundColor: tokens.colorNeutralBackground3,
    color: tokens.colorBrandForeground1,
    fontSize: '48px',
    [belowSmall]: {
      gridColumn: 'auto',
      height: 'auto',
      fontSize: '32px',
    },
  },
  text: {
    minWidth: 0,
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalXS,
    paddingBlock: tokens.spacingVerticalM,
    paddingInlineStart: tokens.spacingHorizontalM,
  },
});
