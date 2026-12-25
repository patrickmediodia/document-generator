import type {ReactElement} from 'react';
import {
  Button,
  Caption1,
  Card,
  makeStyles,
  Subtitle2,
  tokens,
  Tooltip,
  useRestoreFocusTarget,
} from '@fluentui/react-components';
import {DeleteRegular, DocumentTextRegular} from '@fluentui/react-icons';

import {useCardStyles} from './card-styles';
import type {TemplateSummary} from '../template-answers';

const useStyles = makeStyles({
  name: {margin: 0, overflowWrap: 'anywhere'},
  detail: {color: tokens.colorNeutralForeground3},
  delete: {
    alignSelf: 'start',
    marginBlockStart: tokens.spacingVerticalS,
    marginInline: tokens.spacingHorizontalXS,
  },
});

function formatDate(date: string) {
  return new Intl.DateTimeFormat(undefined, {dateStyle: 'medium'}).format(
    new Date(date),
  );
}

interface TemplateCardProps {
  template: TemplateSummary;
  onDelete: (template: TemplateSummary) => void;
}

export function TemplateCard({
  template,
  onDelete,
}: TemplateCardProps): ReactElement {
  const layout = useCardStyles();
  const styles = useStyles();
  // Lets the delete dialog give focus back to the button that opened it.
  const restoreFocusTarget = useRestoreFocusTarget();
  const {name, field_count: fieldCount, uploaded_at: uploadedAt} = template;

  return (
    <Card className={layout.card} role="presentation">
      <div className={layout.preview}>
        <DocumentTextRegular />
      </div>
      <div className={layout.text}>
        <Subtitle2 as="h2" className={styles.name}>
          {name}
        </Subtitle2>
        <Caption1 className={styles.detail}>
          {fieldCount === 1 ? '1 field' : `${fieldCount} fields`}
        </Caption1>
        <Caption1 className={styles.detail}>
          Uploaded <time dateTime={uploadedAt}>{formatDate(uploadedAt)}</time>
        </Caption1>
      </div>
      <Tooltip content="Delete" relationship="inaccessible">
        <Button
          {...restoreFocusTarget}
          className={styles.delete}
          appearance="subtle"
          icon={<DeleteRegular />}
          aria-label={`Delete ${name}`}
          onClick={() => onDelete(template)}
        />
      </Tooltip>
    </Card>
  );
}
