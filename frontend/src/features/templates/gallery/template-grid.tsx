/* Lays out the cards of the templates. */
import {mergeClasses} from '@fluentui/react-components';
import type {ReactElement} from 'react';
import {useCardStyles} from './card-styles';
import {useFingerprint} from './use-fingerprint';
import {TemplateCard} from './template-card';
import type {TemplateResults} from './template-controls';
import type {TemplateSummary} from '../template-answers';
import {createDateFormatter, formatDate} from '../format-date';

interface TemplateGridProps extends TemplateResults {
  /** The templates whose cards show. */
  matches: TemplateSummary[];
}

export function TemplateGrid({
  templates,
  matches,
  ...actions
}: TemplateGridProps): ReactElement {
  const panel = useFingerprint();
  const layout = useCardStyles();
  const formatter = createDateFormatter();
  const shown = new Set(matches.map(({id}) => id));
  if (panel.selection && !shown.has(panel.selection.id)) {
    panel.setSelection(undefined);
  }

  return (
    <ul
      role="list"
      className={mergeClasses(layout.grid, shown.size === 0 && layout.none)}
    >
      {templates.map((template) => (
        <li key={template.id} hidden={!shown.has(template.id)}>
          <TemplateCard
            panel={panel}
            {...actions}
            template={template}
            isHidden={!shown.has(template.id)}
            uploadDate={formatDate(template.uploaded_at, formatter)}
            onPreview={(selected) => {
              panel.setSelection(undefined);
              actions.onPreview(selected);
            }}
          />
        </li>
      ))}
    </ul>
  );
}
