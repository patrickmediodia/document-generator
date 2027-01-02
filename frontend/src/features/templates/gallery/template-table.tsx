/* Compares active templates in rows, stacking labeled cells on narrow screens. */
import {
  makeStyles,
  mergeClasses,
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
  tokens,
} from '@fluentui/react-components';
import {DocumentRegular} from '@fluentui/react-icons';
import {use} from 'react';
import type {ReactElement} from 'react';

import {countsOncePerPress} from '@/components/repeated-presses';

import {SignedInContext} from '../signed-in';
import {columns, narrow} from './table-layout';
import {formatDate} from '../format-date';
import {
  DeleteButton,
  FingerprintButton,
  TemplateName,
} from './template-controls';
import type {TemplateResults} from './template-controls';

const screenReaderOnlyHeaders = {
  position: 'absolute',
  clipPath: 'inset(50%)',
  width: 'max-content',
  height: '1px',
  overflow: 'hidden',
} as const;

const useStyles = makeStyles({
  table: {
    '& th': {fontWeight: tokens.fontWeightSemibold, height: '44px'},
    '& td': {paddingBlock: tokens.spacingVerticalSNudge},
    [narrow]: {
      display: 'block',
      '& thead': screenReaderOnlyHeaders,
      '& thead tr': {display: 'grid'},
      '& th': {width: 'auto'},
      '& tbody': {display: 'block'},
      '& td': {
        display: 'block',
        height: 'auto',
        paddingBlock: tokens.spacingVerticalXXS,
      },
    },
  },
  fields: {width: columns.fields},
  date: {width: columns.date},
  uploader: {width: columns.uploader},
  hash: {width: columns.hash},
  actions: {
    width: columns.actions,
    [narrow]: {gridColumn: '2', gridRow: '1 / span 5', width: 'auto'},
  },
  row: {
    [narrow]: {
      display: 'grid',
      gridTemplateColumns: 'minmax(0, 1fr) auto',
      paddingBlock: tokens.spacingVerticalS,
    },
  },
  marked: {
    outline: `${tokens.strokeWidthThick} solid ${tokens.colorBrandStroke1}`,
  },
  name: {display: 'flex', alignItems: 'center', gap: tokens.spacingHorizontalS},
  link: {
    fontSize: tokens.fontSizeBase300,
    color: tokens.colorNeutralForeground1,
    fontWeight: tokens.fontWeightSemibold,
    overflowWrap: 'anywhere',
  },
  icon: {fontSize: '20px', color: tokens.colorBrandForeground1, flexShrink: 0},
  label: {
    display: 'none',
    [narrow]: {
      display: 'inline-block',
      minWidth: '90px',
      color: tokens.colorNeutralForeground3,
    },
  },
});

export function TemplateTable({
  templates,
  marked,
  deleting,
  onDelete,
  onShowFingerprint,
}: TemplateResults): ReactElement {
  const styles = useStyles();
  const signedIn = use(SignedInContext);
  return (
    <Table aria-label="Templates" className={styles.table}>
      <TableHeader>
        <TableRow>
          <TableHeaderCell>Name</TableHeaderCell>
          <TableHeaderCell className={styles.fields}>Fields</TableHeaderCell>
          <TableHeaderCell className={styles.date}>Uploaded</TableHeaderCell>
          {signedIn && (
            <TableHeaderCell className={styles.uploader}>
              Uploaded by
            </TableHeaderCell>
          )}
          <TableHeaderCell className={styles.hash}>Fingerprint</TableHeaderCell>
          <TableHeaderCell className={styles.actions}>Actions</TableHeaderCell>
        </TableRow>
      </TableHeader>
      <TableBody>
        {templates.map((template) => (
          <TableRow
            key={template.id}
            {...countsOncePerPress}
            className={mergeClasses(
              styles.row,
              template.id === marked.id && styles.marked,
            )}
          >
            <TableCell>
              <div className={styles.name}>
                <DocumentRegular className={styles.icon} />
                <TemplateName
                  template={template}
                  className={styles.link}
                  marked={marked}
                />
              </div>
            </TableCell>
            <TableCell>
              <span className={styles.label} aria-hidden>
                Fields
              </span>
              {template.field_count}
            </TableCell>
            <TableCell>
              <span className={styles.label} aria-hidden>
                Uploaded
              </span>
              <time dateTime={template.uploaded_at}>
                {formatDate(template.uploaded_at)}
              </time>
            </TableCell>
            {signedIn && (
              <TableCell>
                <span className={styles.label} aria-hidden>
                  Uploaded by
                </span>
                <bdi>{template.uploaded_by ?? 'Unknown'}</bdi>
              </TableCell>
            )}
            <TableCell>
              <span className={styles.label} aria-hidden>
                Fingerprint
              </span>
              <FingerprintButton
                template={template}
                onShowFingerprint={onShowFingerprint}
              />
            </TableCell>
            <TableCell className={styles.actions}>
              <DeleteButton
                template={template}
                deleting={deleting}
                onDelete={onDelete}
              />
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
