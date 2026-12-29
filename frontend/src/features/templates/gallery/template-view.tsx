/* Chooses how to display the current template results. */
import {makeStyles, ToggleButton, tokens} from '@fluentui/react-components';
import {GridRegular, TableRegular} from '@fluentui/react-icons';
import type {ReactElement} from 'react';

import {useGallerySession} from '../gallery-context';

const useStyles = makeStyles({
  group: {
    display: 'flex',
    gap: tokens.spacingHorizontalXXS,
    backgroundColor: tokens.colorNeutralBackground3,
    borderRadius: tokens.borderRadiusMedium,
  },
});

export function TemplateView(): ReactElement {
  const {view, setView} = useGallerySession();
  const styles = useStyles();
  return (
    <div role="group" aria-label="Template view" className={styles.group}>
      {(['Gallery', 'Table'] as const).map((name) => (
        <ToggleButton
          key={name}
          size="small"
          appearance={name === view ? 'primary' : 'subtle'}
          checked={name === view}
          icon={name === 'Gallery' ? <GridRegular /> : <TableRegular />}
          onClick={() => setView(name)}
        >
          {name}
        </ToggleButton>
      ))}
    </div>
  );
}
