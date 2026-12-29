/* What the address of a deleted template shows. */
import {Button, makeStyles, tokens} from '@fluentui/react-components';
import {DocumentDismissRegular} from '@fluentui/react-icons';
import {useState} from 'react';
import type {ReactElement} from 'react';

import {isolated} from '@/lib/isolate-name';
import {CenteredState} from '@/components/centered-state';
import {countsOncePerPress} from '@/components/repeated-presses';
import {AppButton} from '@/components/app-links';
import type {TemplateName} from '@/api/types.gen';

import {StateFrame} from './form-states';
import {useRestoreTemplate} from './use-restore-template';
import type {BinOutcome} from './use-restore-template';

const useStyles = makeStyles({
  actions: {
    display: 'flex',
    flexWrap: 'wrap',
    justifyContent: 'center',
    gap: tokens.spacingHorizontalS,
  },
});

function BackToTemplates({isMain}: {isMain: boolean}) {
  return (
    <AppButton appearance={isMain ? 'primary' : 'secondary'} to="/">
      Back to templates
    </AppButton>
  );
}

export function TemplatePurged(): ReactElement {
  return (
    <StateFrame title="This template was deleted for good">
      <CenteredState
        role="alert"
        icon={<DocumentDismissRegular />}
        action={<BackToTemplates isMain />}
      >
        If you still have the Word file, upload it again.
      </CenteredState>
    </StateFrame>
  );
}

interface ChoicesProps {
  sameName: TemplateName | undefined;
  isRestoring: boolean;
  onRestore: () => void;
}

/** The template that has the name now is offered first. */
function Choices({sameName, isRestoring, onRestore}: ChoicesProps) {
  const styles = useStyles();
  const restoreButton = (
    <Button
      appearance={sameName ? 'secondary' : 'primary'}
      disabledFocusable={isRestoring}
      onClick={onRestore}
    >
      {sameName ? 'Restore old' : 'Restore template'}
    </Button>
  );

  return (
    <div className={styles.actions} {...countsOncePerPress}>
      {sameName ? (
        <>
          <AppButton
            appearance="primary"
            to="/templates/$templateId"
            params={{templateId: sameName.id}}
          >
            Open current
          </AppButton>
          {restoreButton}
        </>
      ) : (
        <>
          {restoreButton}
          <BackToTemplates isMain={false} />
        </>
      )}
    </div>
  );
}

/** Why the template cannot be filled, and why a restore did not work. */
function explain(
  sameName: TemplateName | undefined,
  outcome: BinOutcome | undefined,
) {
  const why = sameName
    ? `Another template is called "${isolated(sameName.name)}" now, and may have replaced this one.`
    : 'Restore it to use it.';
  if (outcome?.kind !== 'restoreFailed') {
    return why;
  }
  return outcome.reason === undefined
    ? `${why} Couldn't confirm that it was restored. The app didn't respond.`
    : `${why} Couldn't restore it. ${outcome.reason}`;
}

interface TemplateInBinProps {
  templateId: string;
  /** The template in the gallery that has the name of this one. */
  sameName: TemplateName | undefined;
  onRestored: (outcome: BinOutcome) => void;
}

export function TemplateInBin({
  templateId,
  sameName,
  onRestored,
}: TemplateInBinProps): ReactElement {
  const [outcome, setOutcome] = useState<BinOutcome>();
  const {isRestoring, restore} = useRestoreTemplate(templateId, (next) => {
    if (next.kind === 'restored') {
      onRestored(next);
    } else {
      setOutcome(next);
    }
  });
  if (outcome?.kind === 'purged') {
    return <TemplatePurged />;
  }

  return (
    <StateFrame title="This template is in the recycle bin">
      <CenteredState
        role="alert"
        icon={<DocumentDismissRegular />}
        action={
          <Choices
            sameName={sameName}
            isRestoring={isRestoring}
            onRestore={() => restore(sameName?.name)}
          />
        }
      >
        {explain(sameName, outcome)}
      </CenteredState>
    </StateFrame>
  );
}
