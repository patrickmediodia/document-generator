/* Gives each active template the same form link, fingerprint and delete action. */
import {
  Button,
  Link,
  makeStyles,
  mergeClasses,
  Subtitle2,
  tokens,
  Tooltip,
} from '@fluentui/react-components';
import {DeleteRegular} from '@fluentui/react-icons';
import type {ReactElement, RefObject} from 'react';

import {AppLink} from '@/components/app-links';

import {formLink} from '@/components/form-link';
import {cardLinkId} from './card-link-id';
import {shortFingerprint} from '../short-fingerprint';
import type {TemplateSummary} from '../template-answers';

export interface TemplateResults {
  templates: TemplateSummary[];
  marked: {
    id: string | undefined;
    ref: RefObject<HTMLHeadingElement | null>;
  };
  onPreview: (template: TemplateSummary) => void;
  deleting: ReadonlySet<string>;
  onDelete: (template: TemplateSummary) => void;
  onShowFingerprint: (template: TemplateSummary, button: HTMLElement) => void;
}

const useStyles = makeStyles({
  name: {margin: 0, overflowWrap: 'anywhere'},
  hash: {
    fontFamily: tokens.fontFamilyMonospace,
    textDecorationLine: 'underline',
  },
});

interface Control {
  template: TemplateSummary;
  className?: string;
}

export function TemplateName({
  template,
  marked,
  className,
  onPreview,
}: Control &
  Pick<TemplateResults, 'marked'> &
  Partial<Pick<TemplateResults, 'onPreview'>>): ReactElement {
  const styles = useStyles();
  return (
    <Subtitle2
      as="h2"
      className={styles.name}
      {...(template.id === marked.id && {ref: marked.ref, tabIndex: -1})}
    >
      <AppLink
        id={cardLinkId(template.id)}
        className={className}
        {...formLink(template.id)}
        aria-haspopup={onPreview ? 'dialog' : undefined}
        onClick={(event) => {
          if (
            onPreview &&
            event.button === 0 &&
            !event.metaKey &&
            !event.ctrlKey &&
            !event.altKey &&
            !event.shiftKey
          ) {
            event.preventDefault();
            onPreview(template);
          }
        }}
      >
        {template.name}
      </AppLink>
    </Subtitle2>
  );
}

export function FingerprintButton({
  template,
  className,
  onShowFingerprint,
}: Control & Pick<TemplateResults, 'onShowFingerprint'>): ReactElement {
  const styles = useStyles();
  const fingerprint = shortFingerprint(template.sha256);
  return (
    <Link
      as="button"
      type="button"
      className={mergeClasses(styles.hash, className)}
      aria-label={`Fingerprint ${fingerprint} of ${template.name}`}
      onClick={(event) => onShowFingerprint(template, event.currentTarget)}
    >
      {fingerprint}
    </Link>
  );
}

export function DeleteButton({
  template,
  className,
  tooltipPosition = 'above',
  deleting,
  onDelete,
}: Control &
  Pick<TemplateResults, 'deleting' | 'onDelete'> & {
    tooltipPosition?: 'before' | 'above';
  }): ReactElement | null {
  if (!template.may_delete) {
    return null;
  }
  return (
    <Tooltip
      content="Delete"
      relationship="inaccessible"
      positioning={tooltipPosition}
    >
      <Button
        className={className}
        appearance="subtle"
        icon={<DeleteRegular />}
        aria-label={`Delete ${template.name}`}
        disabledFocusable={deleting.has(template.id)}
        onClick={() => onDelete(template)}
      />
    </Tooltip>
  );
}
