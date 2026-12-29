/* Records what the page announces, as a screen reader would hear it. */
import type {Page} from '@playwright/test';

/** Call before the page loads. Gives the messages, in order, as they come. */
export async function recordAnnouncements(
  page: Page,
  onMessage?: (message: string, priority: string) => void,
): Promise<string[]> {
  const said: string[] = [];
  await page.exposeFunction(
    'recordAnnouncement',
    (message: string, priority: string) => {
      onMessage?.(message, priority);
      said.push(message);
    },
  );
  await page.addInitScript(() => {
    Object.assign(document, {
      ariaNotify: (message: string, {priority}: {priority: string}) => {
        const record: unknown = Reflect.get(window, 'recordAnnouncement');
        if (typeof record === 'function') {
          Reflect.apply(record, window, [message, priority]);
        }
      },
    });
  });
  return said;
}
