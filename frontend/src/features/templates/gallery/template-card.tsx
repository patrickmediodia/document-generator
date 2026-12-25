import type {ReactElement, Ref} from 'react';
import {
  Badge,
  Button,
  Caption1,
  Card,
  Link,
  makeStyles,
  mergeClasses,
  Subtitle2,
  tokens,
  Tooltip,
  useRestoreFocusTarget,
} from '@fluentui/react-components';
import {DeleteRegular, DocumentTextRegular} from '@fluentui/react-icons';

import {templateAddress} from '@/lib/addresses';

import {cardLinkId} from './card-link-id';
import {useCardStyles} from './card-styles';
import {formatDate} from '../format-date';
import {shortFingerprint} from '../short-fingerprint';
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
  name: {margin: 0, overflowWrap: 'anywhere'},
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
  badge: {alignSelf: 'start'},
  detail: {color: tokens.colorNeutralForeground3},
  marked: {
    outline: `${tokens.strokeWidthThick} solid ${tokens.colorBrandStroke1}`,
    outlineOffset: tokens.strokeWidthThick,
  },
  // Underlined, so that color is not all that shows it can be selected.
  hash: {
    fontFamily: tokens.fontFamilyMonospace,
    textDecorationLine: 'underline',
    ...aboveLink,
  },
  delete: {
    ...aboveLink,
    alignSelf: 'start',
    marginBlockStart: tokens.spacingVerticalS,
    marginInline: tokens.spacingHorizontalXS,
  },
});

/** What the buttons of a card do. */
export interface CardActions {
  onDelete: (template: TemplateSummary) => void;
  onShowFingerprint: (template: TemplateSummary) => void;
}

interface TemplateCardProps extends CardActions {
  template: TemplateSummary;
  /** Set on the card that a message points to, for moving focus to it. */
  markedRef: Ref<HTMLHeadingElement> | undefined;
  /** The template's form has answers that have not been downloaded. */
  isUnfinished: boolean;
}

export function TemplateCard({
  template,
  markedRef,
  isUnfinished,
  onDelete,
  onShowFingerprint,
}: TemplateCardProps): ReactElement {
  const layout = useCardStyles();
  const styles = useStyles();
  // Lets each dialog give focus back to the button that opened it.
  const restoreFocusTarget = useRestoreFocusTarget();
  const {name, field_count: fieldCount, uploaded_at: uploadedAt} = template;
  const fingerprint = shortFingerprint(template.sha256);
  const isMarked = markedRef !== undefined;

  return (
    <Card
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
        <Subtitle2
          as="h2"
          className={styles.name}
          {...(isMarked && {ref: markedRef, tabIndex: -1})}
        >
          <Link
            id={cardLinkId(template.id)}
            className={styles.link}
            href={templateAddress(template.id)}
          >
            {name}
          </Link>
        </Subtitle2>
        {isUnfinished && (
          <Badge className={styles.badge} appearance="tint" color="brand">
            Unfinished
          </Badge>
        )}
        <Caption1 className={styles.detail}>
          {fieldCount === 1 ? '1 field' : `${fieldCount} fields`}
        </Caption1>
        <Caption1 className={styles.detail}>
          Uploaded <time dateTime={uploadedAt}>{formatDate(uploadedAt)}</time>
        </Caption1>
        <Caption1 className={styles.detail}>
          Fingerprint{' '}
          <Link
            {...restoreFocusTarget}
            as="button"
            type="button"
            className={styles.hash}
            aria-label={`Fingerprint ${fingerprint} of ${name}`}
            onClick={() => onShowFingerprint(template)}
          >
            {fingerprint}
          </Link>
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
