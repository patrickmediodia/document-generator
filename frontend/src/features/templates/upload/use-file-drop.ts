/* Takes the files that are dropped on the window. */
import {useEffect, useEffectEvent, useState} from 'react';

function carriesFiles(event: DragEvent) {
  return event.dataTransfer?.types.includes('Files') === true;
}

/**
 * Takes files dropped anywhere in the window. A dropped file never replaces the
 * page, even when files are not wanted.
 *
 * @returns Whether to invite a drop: wanted files are being dragged over.
 */
export function useFileDrop(
  wanted: boolean,
  onDrop: (files: File[]) => void,
): boolean {
  const [isOver, setIsOver] = useState(false);

  const dragOver = useEffectEvent((event: DragEvent) => {
    if (carriesFiles(event)) {
      event.preventDefault();
      if (event.dataTransfer) {
        // "none" shows the "not allowed" pointer.
        event.dataTransfer.dropEffect = wanted ? 'copy' : 'none';
      }
      setIsOver(true);
    }
  });
  const drop = useEffectEvent((event: DragEvent) => {
    setIsOver(false);
    if (carriesFiles(event)) {
      event.preventDefault();
      if (wanted) {
        onDrop([...(event.dataTransfer?.files ?? [])]);
      }
    }
  });

  useEffect(() => {
    const listeners = new AbortController();
    const options = {signal: listeners.signal};

    function dragLeave(event: DragEvent) {
      // Nothing is entered when the drag leaves the window.
      if (!event.relatedTarget) {
        setIsOver(false);
      }
    }

    window.addEventListener('dragenter', (event) => dragOver(event), options);
    window.addEventListener('dragover', (event) => dragOver(event), options);
    window.addEventListener('dragleave', dragLeave, options);
    window.addEventListener('dragend', () => setIsOver(false), options);
    window.addEventListener('drop', (event) => drop(event), options);
    return () => listeners.abort();
  }, []);

  return wanted && isOver;
}
