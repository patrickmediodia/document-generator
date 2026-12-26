/*
 * What the form shows about the recycle bin. Few visits need it, so app/ loads
 * it on demand and hands it to the form here.
 */
import {createContext, use} from 'react';
import type {ComponentProps, ComponentType} from 'react';

import type {RecycleBinMessage} from './download/recycle-bin-message';
import type {TemplateInBin} from './template-in-bin';
import type {BinOutcome} from './use-restore-template';

export interface BinViews {
  Message: ComponentType<ComponentProps<typeof RecycleBinMessage>>;
  InBin: ComponentType<ComponentProps<typeof TemplateInBin>>;
  Purged: ComponentType<object>;
}

export const BinViewsContext = createContext<BinViews | undefined>(undefined);

export function useBinViews(): BinViews {
  const views = use(BinViewsContext);
  if (!views) {
    throw new Error('The form needs a BinViewsContext around it.');
  }
  return views;
}

export function isBinOutcome(outcome: {kind: string}): outcome is BinOutcome {
  const kinds = ['binned', 'restored', 'purged', 'restoreFailed'];
  return kinds.includes(outcome.kind);
}
