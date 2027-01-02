/* One template's card in the gallery. */
import {memo} from 'react';
import type {ReactElement} from 'react';
import {
  buttonClassNames,
  Caption1,
  Card,
  makeStyles,
  mergeClasses,
  tokens,
} from '@fluentui/react-components';

import {belowSmall} from '@/components/breakpoints';
import {countsOncePerPress} from '@/components/repeated-presses';

import {DeleteButton, TemplateName} from './template-controls';
import type {TemplateResults} from './template-controls';
import {useCardStyles} from './card-styles';
import {Thumbnail} from './thumbnail';
import {FingerprintPanel} from './fingerprint-panel';
import type {FingerprintState} from './use-fingerprint';
import {shortFingerprint} from '../short-fingerprint';
import {Uploader} from '../uploader';
import type {TemplateSummary} from '../template-answers';

const useStyles = makeStyles({
  card: {
    ':has(button[aria-expanded="true"])': {zIndex: 1},
    '@media (min-width: 480px)': {
      ':has(canvas:not([hidden])) button[aria-expanded]': {
        [`& .${buttonClassNames.icon}`]: {
          backgroundColor: tokens.colorNeutralBackground1,
          borderRadius: tokens.borderRadiusCircular,
        },
        ':focus-visible': {backgroundColor: tokens.colorNeutralBackground1},
      },
    },
    ':hover': {
      backgroundColor: tokens.colorNeutralBackground1Hover,
      boxShadow: tokens.shadow8,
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
  info: {
    position: 'absolute',
    zIndex: 2,
    insetBlockStart: tokens.spacingVerticalS,
    insetInlineEnd: tokens.spacingHorizontalS,
    [belowSmall]: {position: 'static'},
  },
  actions: {
    display: 'flex',
    flexDirection: 'column',
    alignSelf: 'start',
    gap: tokens.spacingVerticalS,
    marginBlock: tokens.spacingVerticalS,
    marginInline: tokens.spacingHorizontalXS,
  },
  delete: {
    zIndex: 1,
  },
});

interface TemplateCardProps extends Omit<TemplateResults, 'templates'> {
  template: TemplateSummary;
  uploadDate: string;
  panel: FingerprintState;
}

function CardBody({
  template,
  uploadDate,
  marked,
  deleting,
  onDelete,
  panel,
  onPreview,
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
      {deleting.has(template.id) ? (
        <div className={layout.preview} aria-hidden />
      ) : (
        <Thumbnail
          key={template.sha256}
          className={layout.preview}
          id={template.id}
        />
      )}
      <div className={layout.text}>
        <TemplateName
          template={template}
          marked={marked}
          className={styles.link}
          onPreview={onPreview}
        />
        <Caption1 className={styles.detail}>
          {fieldCount === 1 ? '1 field' : `${fieldCount} fields`}
        </Caption1>
        <Caption1 className={styles.detail}>
          Uploaded <time dateTime={uploadedAt}>{uploadDate}</time>
        </Caption1>
        <Uploader name={template.uploaded_by} />
      </div>
      <div className={styles.actions}>
        <FingerprintPanel
          className={styles.info}
          template={template}
          panel={panel}
          label={`Fingerprint ${shortFingerprint(template.sha256)} of ${template.name}`}
        />
        <DeleteButton
          tooltipPosition="before"
          template={template}
          className={styles.delete}
          deleting={deleting}
          onDelete={onDelete}
        />
      </div>
    </Card>
  );
}

// A hidden card is not drawn anew, which keeps typing quick in a large library.
// One that holds the mark or the open fingerprint is, so that it lets go of them.
export const TemplateCard = memo<TemplateCardProps & {isHidden: boolean}>(
  CardBody,
  (last, next) =>
    next.isHidden &&
    last.template === next.template &&
    last.marked.id !== next.template.id &&
    last.panel.selection?.id !== next.template.id,
);
