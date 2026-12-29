/* One template's card in the gallery. */
import type {ReactElement, Ref} from 'react';
import {
  Button,
  Caption1,
  Card,
  Link,
  makeStyles,
  mergeClasses,
  Subtitle2,
  tokens,
  Tooltip,
} from '@fluentui/react-components';
import {DeleteRegular, DocumentTextRegular} from '@fluentui/react-icons';

import {countsOncePerPress} from '@/components/repeated-presses';
import {AppLink} from '@/components/app-links';

import {cardLinkId} from './card-link-id';
import {useCardStyles} from './card-styles';
import {formatDate} from '../format-date';
import {Uploader} from '../uploader';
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
  /** The templates that are on their way to the recycle bin. */
  deleting: ReadonlySet<string>;
  onDelete: (template: TemplateSummary) => void;
  /** The button is where focus returns to once the fingerprint is closed. */
  onShowFingerprint: (template: TemplateSummary, button: HTMLElement) => void;
}

interface TemplateCardProps extends CardActions {
  template: TemplateSummary;
  /** Set on the card that a message points to, for moving focus to it. */
  markedRef: Ref<HTMLHeadingElement> | undefined;
}

export function TemplateCard({
  template,
  markedRef,
  deleting,
  onDelete,
  onShowFingerprint,
}: TemplateCardProps): ReactElement {
  const layout = useCardStyles();
  const styles = useStyles();
  const {name, field_count: fieldCount, uploaded_at: uploadedAt} = template;
  const fingerprint = shortFingerprint(template.sha256);
  const isMarked = markedRef !== undefined;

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
        <Subtitle2
          as="h2"
          className={styles.name}
          {...(isMarked && {ref: markedRef, tabIndex: -1})}
        >
          <AppLink
            id={cardLinkId(template.id)}
            className={styles.link}
            to="/templates/$templateId"
            params={{templateId: template.id}}
            state={{fromGallery: true}}
            resetScroll={false}
          >
            {name}
          </AppLink>
        </Subtitle2>
        <Caption1 className={styles.detail}>
          {fieldCount === 1 ? '1 field' : `${fieldCount} fields`}
        </Caption1>
        <Caption1 className={styles.detail}>
          Uploaded <time dateTime={uploadedAt}>{formatDate(uploadedAt)}</time>
        </Caption1>
        <Uploader name={template.uploaded_by} />
        <Caption1 className={styles.detail}>
          Fingerprint{' '}
          <Link
            as="button"
            type="button"
            className={styles.hash}
            aria-label={`Fingerprint ${fingerprint} of ${name}`}
            onClick={(event) =>
              onShowFingerprint(template, event.currentTarget)
            }
          >
            {fingerprint}
          </Link>
        </Caption1>
      </div>
      {template.may_delete && (
        <Tooltip content="Delete" relationship="inaccessible">
          <Button
            className={styles.delete}
            appearance="subtle"
            icon={<DeleteRegular />}
            aria-label={`Delete ${name}`}
            disabledFocusable={deleting.has(template.id)}
            onClick={() => onDelete(template)}
          />
        </Tooltip>
      )}
    </Card>
  );
}
