/* A state that can also be read before the page is drawn with it. */
import {useCallback, useRef, useState} from 'react';

export function useCurrentState<Value>(
  initial: Value,
): [Value, (next: (current: Value) => Value) => void, () => Value] {
  const [value, setValue] = useState(initial);
  const currentRef = useRef(initial);
  const change = useCallback((next: (current: Value) => Value) => {
    currentRef.current = next(currentRef.current);
    setValue(currentRef.current);
  }, []);
  const read = useCallback(() => currentRef.current, []);
  return [value, change, read];
}
