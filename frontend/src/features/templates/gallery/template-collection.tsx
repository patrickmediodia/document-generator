/* The templates, or why none are shown. */
import type {ReactElement} from 'react';
import {LoadingTemplates} from './loading-templates';
import type {TemplateSummary} from '../template-answers';
import type {CardActions} from './template-card';
import {TemplateGrid} from './template-grid';
import {TemplateTable} from './template-table';
import type {View} from '../gallery-context';
import type {MarkedCard} from './template-grid';
import {EmptyLibrary, LoadFailed, NoMatches} from './template-states';
import type {ListState} from '../use-server-list';

interface TemplateCollectionProps extends CardActions {
  view: View;
  list: ListState<TemplateSummary>;
  /** The templates that match the search. */
  matches: TemplateSummary[];
  search: string;
  onClearSearch: () => void;
  marked: MarkedCard;
  onRetry: () => void;
}

/** Shows the templates, or why there are none to show. */
export function TemplateCollection({
  view,
  list,
  matches,
  search,
  onClearSearch,
  onRetry,
  ...cards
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
  if (view === 'Table') {
    return <TemplateTable templates={matches} />;
  }
  return <TemplateGrid {...cards} templates={matches} />;
}
