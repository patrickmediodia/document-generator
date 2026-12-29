// @vitest-environment jsdom
/* Checks that "Show template" and a form that opens do not share a request. */
import {fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {later} from '@/features/templates/api-answers.test-helper';
import {
  chooseFiles,
  hasFocus,
  wordFile,
} from '@/features/templates/gallery.test-helper';
import {
  goTo,
  listResponse,
  renderApp,
  resetApp,
  templateId,
  templateResponse,
  text,
} from '@/features/form/form.test-helper';
import {templateAddress} from '@/lib/addresses';

afterEach(resetApp);

const fields = [text('Name')];

test('the form asks for itself while "Show template" waits', async () => {
  const late = later();
  let asked = 0;
  const {requests} = renderApp(async (request) => {
    if (request === 'GET /api/templates') {
      return listResponse(fields);
    }
    if (request.startsWith('POST')) {
      return templateResponse(fields);
    }
    asked += 1;
    return asked === 1 ? late.answer : templateResponse(fields);
  });
  await screen.findByRole('link', {name: 'Offer'});
  chooseFiles(wordFile('Offer copy.docx'));
  fireEvent.click(await screen.findByRole('button', {name: 'Show template'}));
  // It moves to the card a frame later, which must not happen behind the form.
  await waitFor(() =>
    expect(
      hasFocus(screen.getByRole('heading', {level: 2, name: 'Offer'})),
    ).toBe(true),
  );

  await goTo(templateAddress(templateId));

  await screen.findByRole('textbox', {name: 'Name'});
  late.send(
    Response.json({code: 'template_not_found', message: 'No.'}, {status: 404}),
  );
  expect(
    (await requests()).filter(
      ({method, path}) =>
        method === 'GET' && path === `/api/templates/${templateId}`,
    ),
  ).toHaveLength(2);
  // Still the form, though the answer about the card came last.
  expect(screen.getByRole('textbox', {name: 'Name'})).toBeDefined();
});
