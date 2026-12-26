/* What every message bar's text needs. */
import {makeStyles} from '@fluentui/react-components';

export const useMessageStyles = makeStyles({
  // A long name has no space to wrap at, and would push the buttons away.
  body: {overflowWrap: 'anywhere'},
});
