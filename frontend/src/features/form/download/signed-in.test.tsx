// @vitest-environment jsdom
/* Checks signed-in downloads from the form through the browser handoff. */
import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {idOf} from '@/lib/api-answers.test-helper';
import {
  library,
  renderApp,
  resetApp,
  templateId,
  text,
} from '../form.test-helper';

const person = {
  name: 'Sam',
  account_tag: 'a'.repeat(64),
  is_administrator: false,
};
const signedIn = () => Response.json({sign_in: true, person});
const ready = `ready ${idOf('output')}\n`;
const requested = 'Download requested. Check your browser’s downloads.';

afterEach(resetApp);

async function open(response: Response, session = signedIn) {
  const read = library([text('Client')]);
  const page = renderApp(
    (name, request) =>
      request.method === 'POST' ? response : read(name, request),
    `/templates/${templateId}`,
    session,
  );
  const field = await screen.findByRole('textbox', {name: 'Client'});
  fireEvent.change(field, {target: {value: 'Example'}});
  return {...page, field};
}

function stream() {
  let send!: (value: string) => void;
  let end!: () => void;
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      send = (value) => controller.enqueue(new TextEncoder().encode(value));
      end = () => controller.close();
    },
  });
  return {
    send,
    end,
    response: new Response(body, {
      headers: {'Content-Type': 'text/plain; charset=utf-8'},
    }),
  };
}

test.each(['Word file', 'PDF'])(
  'requests %s only after verification and confirms only release',
  async (format) => {
    const check = vi.fn(signedIn);
    const {send, end, response} = stream();
    const {requests, field} = await open(response, check);
    fireEvent.click(screen.getByRole('button', {name: `Download ${format}`}));
    await requests();
    const initial = check.mock.calls.length;
    send(ready.slice(0, -1));
    await requests();
    expect(check).toHaveBeenCalledTimes(initial);
    send('\n');
    await waitFor(() => expect(check).toHaveBeenCalledTimes(initial + 1), {
      timeout: 2000,
    });
    const frame = document.querySelector('iframe');
    expect(frame?.hidden).toBe(true);
    expect(frame?.tabIndex).toBe(-1);
    expect(frame?.getAttribute('sandbox')).toBe('allow-downloads');
    expect(
      frame?.getAttribute('src') === `/api/downloads/${idOf('output')}`,
    ).toBe(true);
    expect(screen.queryByText(requested)).toBeNull();
    if (format === 'PDF') {
      fireEvent.change(field, {target: {value: 'Later'}});
    }
    await act(async () => {
      send('rel');
      send('eased\n');
      end();
    });
    await screen.findByText(requested);
    if (format === 'PDF') {
      expect(
        screen.getByText(/Lines and pages.*latest changes/u),
      ).toBeDefined();
    } else {
      const leaving = new Event('beforeunload', {cancelable: true});
      window.dispatchEvent(leaving);
      expect(leaving.defaultPrevented).toBe(true);
      expect(screen.queryByText(/latest changes/u)).toBeNull();
    }
    expect((await requests()).filter((r) => r.method === 'POST')).toHaveLength(
      1,
    );
  },
);
