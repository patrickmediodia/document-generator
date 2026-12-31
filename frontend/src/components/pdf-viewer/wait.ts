// Releases a reader's wait even when a shared import or PDF.js task never settles.
const cancelledTask = new Error('Cancelled');

export async function whileActive<T>(
  task: Promise<T>,
  signal: AbortSignal,
): Promise<T> {
  const listener = new AbortController();
  const cancelled = new Promise<never>((_, reject) => {
    if (signal.aborted) {
      reject(cancelledTask);
      return;
    }
    // An error created during abort can retain the reader through its stack.
    signal.addEventListener('abort', () => reject(cancelledTask), {
      signal: listener.signal,
    });
  });
  try {
    return await Promise.race([task, cancelled]);
  } finally {
    listener.abort();
  }
}
