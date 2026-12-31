/* Tells when a wait is long enough to show a loading indicator. */
import {useEffect, useState} from 'react';

/** True once a wait is long enough that the indicator will not just flash. */
export function useLongWait(delay = 1000): boolean {
  const [isLong, setIsLong] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setIsLong(true), delay);
    return () => clearTimeout(timer);
  }, [delay]);
  return isLong;
}
