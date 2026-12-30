/* One template's card in the gallery. */
import type {ReactElement} from 'react';
import {
  Caption1,
  Card,
  makeStyles,
  mergeClasses,
  tokens,
} from '@fluentui/react-components';
import {DocumentTextRegular} from '@fluentui/react-icons';

import {countsOncePerPress} from '@/components/repeated-presses';

import {
  DeleteButton,
  FingerprintButton,
  TemplateName,
} from './template-controls';
import type {TemplateResults} from './template-controls';
import {useCardStyles} from './card-styles';
import {formatDate} from '../format-date';
import {Uploader} from '../uploader';
import type {TemplateSummary} from '../template-answers';

// Above the link, whose clickable area covers the rest of the card.
const aboveLink = {position: 'relative', zIndex: 1} as const;

const useStyles = makeStyles({
  card: {
    ':hover': {
      backgroundColor: tokens.colorNeutralBackground1Hover,
      boxShadow: tokens.shadow8,
      // The link's own blue is too faint on the lighter dark background.
      '& button.fui-Link': {color: tokens.colorBrandForeground2Hover},
    },
  },
  link: {
    color: tokens.colorNeutralForeground1,
    fontSize: 'inherit',
    fontWeight: 'inherit',
    lineHeight: 'inherit',
    '::after': {
      content: '""',
      position: 'absolute',
      top: 0,
      right: 0,
      bottom: 0,
      left: 0,
      borderRadius: tokens.borderRadiusMedium,
    },
    ':hover': {
      color: tokens.colorNeutralForeground1,
      textDecorationLine: 'none',
    },
    ':active': {color: tokens.colorNeutralForeground1},
    ':focus-visible::after': {
      outlineWidth: tokens.strokeWidthThick,
      outlineStyle: 'solid',
      outlineColor: tokens.colorStrokeFocus2,
      outlineOffset: `calc(-1 * ${tokens.strokeWidthThick})`,
    },
  },
  detail: {color: tokens.colorNeutralForeground3},
  marked: {
    outline: `${tokens.strokeWidthThick} solid ${tokens.colorBrandStroke1}`,
    outlineOffset: tokens.strokeWidthThick,
  },
  hash: aboveLink,
  delete: {
    ...aboveLink,
    alignSelf: 'start',
    marginBlockStart: tokens.spacingVerticalS,
    marginInline: tokens.spacingHorizontalXS,
  },
});

interface TemplateCardProps extends Omit<TemplateResults, 'templates'> {
  template: TemplateSummary;
}

export function TemplateCard({
  template,
  marked,
  deleting,
  onDelete,
  onShowFingerprint,
}: TemplateCardProps): ReactElement {
  const layout = useCardStyles();
  const styles = useStyles();
  const {field_count: fieldCount, uploaded_at: uploadedAt} = template;
  const isMarked = template.id === marked.id;

  return (
    <Card
      {...countsOncePerPress}
      className={mergeClasses(
        layout.card,
        styles.card,
        isMarked && styles.marked,
      )}
      role="presentation"
      {...(isMarked && {'data-marked': true})}
    >
      <div className={layout.preview}>
        <DocumentTextRegular />
      </div>
      <div className={layout.text}>
        <TemplateName
          template={template}
          marked={marked}
          className={styles.link}
        />
        <Caption1 className={styles.detail}>
          {fieldCount === 1 ? '1 field' : `${fieldCount} fields`}
        </Caption1>
        <Caption1 className={styles.detail}>
          Uploaded <time dateTime={uploadedAt}>{formatDate(uploadedAt)}</time>
        </Caption1>
        <Uploader name={template.uploaded_by} />
        <Caption1 className={styles.detail}>
          Fingerprint{' '}
          <FingerprintButton
            template={template}
            className={styles.hash}
            onShowFingerprint={onShowFingerprint}
          />
        </Caption1>
      </div>
      <DeleteButton
        template={template}
        className={styles.delete}
        deleting={deleting}
        onDelete={onDelete}
      />
    </Card>
  );
}
