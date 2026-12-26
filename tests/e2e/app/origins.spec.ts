import {expect} from '@playwright/test';

import {test} from '../helpers/library';

test('lets no other local origin read the API', async ({request}) => {
  const response = await request.get('/api/templates', {
    headers: {origin: 'http://localhost:9999'},
  });

  expect(response.status()).toBe(200);
  expect(response.headers()).not.toHaveProperty('access-control-allow-origin');
});
