/* Makes a component whose code is loaded when it is first shown. */
import {lazy, Suspense} from 'react';
import type {ComponentType, ReactElement} from 'react';

export function onDemand<Props extends object>(
  load: () => Promise<ComponentType<Props>>,
  /** Stands in when the code does not arrive. */
  unavailable: () => ReactElement,
): ComponentType<Props> {
  const View = lazy<ComponentType<Props>>(async () => {
    try {
      return {default: await load()};
    } catch {
      return {default: unavailable};
    }
  });
  return function Loaded(props: Props) {
    return (
      <Suspense>
        <View {...props} />
      </Suspense>
    );
  };
}
