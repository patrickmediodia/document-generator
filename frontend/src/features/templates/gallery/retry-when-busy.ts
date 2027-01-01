/* Tries a read again, after growing random waits, while the server is busy. */
import {isBusy} from '@/lib/api-failure';

const maxRetries = 3;
const firstWaitMs = 500;

async function pause(timeMs: number, signal: AbortSignal) {
  signal.throwIfAborted();
  let timer: ReturnType<typeof setTimeout> | undefined;
  await new Promise((resolve) => {
    timer = setTimeout(resolve, timeMs);
    signal.addEventListener('abort', resolve, {once: true});
  });
  clearTimeout(timer);
  signal.throwIfAborted();
}

export async function retryWhenBusy<Data>(
  read: () => Promise<Data>,
  signal: AbortSignal,
  retry = 0,
): Promise<Data> {
  try {
    return await read();
  } catch (error) {
    if (retry === maxRetries || !isBusy(error)) {
      throw error;
    }
  }
  // Random, so that tabs refused together don't return together.
  await pause(firstWaitMs * 2 ** retry * (1 + Math.random()), signal);
  return retryWhenBusy(read, signal, retry + 1);
}
