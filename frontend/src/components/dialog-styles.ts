/* The layout that keeps every dialog usable on a short screen. */
import {makeStyles} from '@fluentui/react-components';

export const useDialogStyles = makeStyles({
  // On a short screen the whole dialog scrolls, so a long title cannot push the
  // buttons out of reach.
  surface: {overflowY: 'auto'},
  body: {maxHeight: 'none'},
  title: {overflowWrap: 'anywhere'},
});
