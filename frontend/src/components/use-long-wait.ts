/* Tells when a wait is long enough to show placeholders. */
import {useEffect, useState} from 'react';

/** True once a wait is long enough that placeholders will not just flash. */
export function useLongWait(): boolean {
  const [isLong, setIsLong] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setIsLong(true), 1000);
    return () => clearTimeout(timer);
  }, []);
  return isLong;
}
