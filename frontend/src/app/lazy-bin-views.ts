/* Loads what the form says about the recycle bin when it first says it. */
import type {BinViews} from '@/features/form/bin-views';

import {NoMessage, NoState} from './bin-stand-ins';
import {onDemand} from './on-demand';

export const binViews: BinViews = {
  Message: onDemand(async () => {
    const loaded = await import('@/features/form/download/recycle-bin-message');
    return loaded.RecycleBinMessage;
  }, NoMessage),
  InBin: onDemand(async () => {
    const loaded = await import('@/features/form/template-in-bin');
    return loaded.TemplateInBin;
  }, NoState),
  Purged: onDemand(async () => {
    const loaded = await import('@/features/form/template-in-bin');
    return loaded.TemplatePurged;
  }, NoState),
};
