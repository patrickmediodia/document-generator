// @vitest-environment jsdom
// Checks that Word names survive as distinct keys in the request.
import {fireEvent, screen} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {
  library,
  renderApp,
  resetApp,
  templateId,
  text,
} from '../form.test-helper';

afterEach(resetApp);

test('keeps punctuation and property names in the answers', async () => {
  const names = ['a', 'a[0]', 'a.b', 'Mr. Smith', "it's", '__proto__'];
  const fields = names.map((name) => text(name));
  const {requests} = renderApp(
    library(fields, () => Response.error()),
    `/templates/${templateId}`,
  );
  await screen.findByRole('heading', {level: 1, name: 'Offer'});
  for (const name of names) {
    fireEvent.change(screen.getByRole('textbox', {name}), {
      target: {value: `For ${name}`},
    });
  }

  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
  await screen.findByText("Couldn't make the document.");

  const last = (await requests()).at(-1);
  const body: unknown = JSON.parse((await last?.text()) ?? 'null');
  expect(body).toStrictEqual({
    format: 'word',
    answers: Object.fromEntries(
      names.map((name) => [`name:${name}`, `For ${name}`]),
    ),
  });
});
