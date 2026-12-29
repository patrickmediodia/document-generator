/* Checks that the transport baseline charges every late or failed edit. */
import {expect} from '@playwright/test';

import {test} from '../helpers/page-errors';

import {receipts} from './receipts';

test('count a PDF at three seconds and charge every other pause', () => {
  const samples = [
    {elapsed: 3000, result: 'pdf'},
    {elapsed: 3001, result: 'pdf'},
    {elapsed: 0, result: 'cancelled'},
    {elapsed: 1, result: 'rejected-503'},
  ];
  expect(receipts(samples, 5)).toEqual({
    within: 1,
    missed: 4,
    missing: 1,
    errors: ['cancelled', 'rejected-503'],
  });
});
