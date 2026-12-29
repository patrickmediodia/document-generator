/* Compares active templates in rows. */
import {
  Subtitle2,
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import {formatDate} from '../format-date';
import type {TemplateSummary} from '../template-answers';

export function TemplateTable({
  templates,
}: {
  templates: TemplateSummary[];
}): ReactElement {
  return (
    <Table aria-label="Templates">
      <TableHeader>
        <TableRow>
          {['Name', 'Fields', 'Uploaded', 'Fingerprint', 'Actions'].map(
            (label) => (
              <TableHeaderCell key={label}>{label}</TableHeaderCell>
            ),
          )}
        </TableRow>
      </TableHeader>
      <TableBody>
        {templates.map((template) => (
          <TableRow key={template.id}>
            <TableCell>
              <Subtitle2 as="h2">{template.name}</Subtitle2>
            </TableCell>
            <TableCell>{template.field_count}</TableCell>
            <TableCell>
              <time dateTime={template.uploaded_at}>
                {formatDate(template.uploaded_at)}
              </time>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
