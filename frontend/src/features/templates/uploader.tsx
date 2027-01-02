/* Identifies the original uploader in a shared library. */
import {Caption1, makeStyles, tokens} from '@fluentui/react-components';
import {use} from 'react';
import type {ReactElement} from 'react';

import {SignedInContext} from './signed-in';

const useStyles = makeStyles({
  detail: {color: tokens.colorNeutralForeground3, overflowWrap: 'anywhere'},
});

export function Uploader({name}: {name: string | null}): ReactElement | null {
  const styles = useStyles();
  if (!use(SignedInContext)) {
    return null;
  }
  return (
    <Caption1 className={styles.detail}>
      {name === null ? (
        'Uploader unknown'
      ) : (
        <>
          Uploaded by <bdi>{name}</bdi>
        </>
      )}
    </Caption1>
  );
}
