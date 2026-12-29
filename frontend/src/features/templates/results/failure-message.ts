/* What to say when a template could not be moved to or from the bin. */
import {isolated} from '@/lib/isolate-name';
import type {Failure} from '@/lib/api-failure';
import type {TemplateName} from '@/api/types.gen';

import type {ActionFailed} from './result-message';

const words = {
  delete: {verb: 'delete', done: 'deleted'},
  restore: {verb: 'restore', done: 'restored'},
} as const;

export function failureMessage(
  action: ActionFailed['action'],
  template: TemplateName,
  result: Failure,
): ActionFailed {
  const {verb, done} = words[action];
  const failed = {kind: 'actionFailed', action, template} as const;
  // Without an answer, it may have happened all the same.
  return result.kind === 'refused'
    ? {
        ...failed,
        title: `Couldn't ${verb} "${isolated(template.name)}".`,
        reason: result.message,
      }
    : {
        ...failed,
        title: `Couldn't confirm that "${isolated(template.name)}" was ${done}.`,
        reason: "The app didn't respond. Try again.",
      };
}
