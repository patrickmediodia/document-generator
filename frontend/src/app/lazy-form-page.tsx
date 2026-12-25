/* Loads the form's code when the first form opens, to keep the gallery small. */
import {lazy, Suspense} from 'react';
import type {ComponentProps, ReactElement} from 'react';

import {FormFrame} from '@/features/form/form-frame';
import {FormLoading, LoadFailed} from '@/features/form/form-states';
import type {FormPage} from '@/features/form/form-page';

/** Stands in for the page when its code does not arrive. */
function Unavailable(): ReactElement {
  return (
    <FormFrame>
      {/* Only a reload asks for the code again. */}
      <LoadFailed reason={undefined} onRetry={() => window.location.reload()} />
    </FormFrame>
  );
}

const Page = lazy(async () => {
  try {
    const loaded = await import('@/features/form/form-page');
    return {default: loaded.FormPage};
  } catch {
    return {default: Unavailable};
  }
});

export function LazyFormPage(
  props: ComponentProps<typeof FormPage>,
): ReactElement {
  return (
    <Suspense
      fallback={
        <FormFrame>
          <FormLoading />
        </FormFrame>
      }
    >
      <Page {...props} />
    </Suspense>
  );
}
