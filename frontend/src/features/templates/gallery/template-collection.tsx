import type {ReactElement} from 'react';
import {LoadingTemplates} from './loading-templates';
import type {TemplateSummary} from '../template-answers';
import {TemplateGrid} from './template-grid';
import {EmptyLibrary, LoadFailed, NoMatches} from './template-states';
import type {TemplateList} from './use-template-list';

interface TemplateCollectionProps {
  list: TemplateList;
  /** The templates that match the search. */
  matches: TemplateSummary[];
  search: string;
  onClearSearch: () => void;
  onRetry: () => void;
  onDelete: (template: TemplateSummary) => void;
}

/** Shows the templates, or why there are none to show. */
export function TemplateCollection({
  list,
  matches,
  search,
  onClearSearch,
  onRetry,
  onDelete,
}: TemplateCollectionProps): ReactElement {
  if (list.status === 'loading') {
    return <LoadingTemplates />;
  }
  if (list.status === 'failed') {
    return <LoadFailed reason={list.reason} onRetry={onRetry} />;
  }
  if (list.templates.length === 0) {
    return <EmptyLibrary />;
  }
  if (matches.length === 0) {
    return <NoMatches search={search} onClear={onClearSearch} />;
  }
  return <TemplateGrid templates={matches} onDelete={onDelete} />;
}
