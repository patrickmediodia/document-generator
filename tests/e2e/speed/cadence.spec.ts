/* Checks how many edits the capacity measurement drives and when. */
import {expect} from '@playwright/test';

import {test} from '../helpers/page-errors';

import {edits} from './cadence';

test('stagger five rounds without waiting for responses', () => {
  const times = Array.from({length: 20}, (_, editor) => edits(20, editor));
  expect(times.flat().sort((a, b) => a - b)).toEqual(
    Array.from({length: 100}, (_, i) => i * 300),
  );
  expect(times[19]).toEqual([5700, 11700, 17700, 23700, 29700]);
});

test('50 editors add one simultaneous burst after all staggered rounds', () => {
  const times = Array.from({length: 50}, (_, editor) => edits(50, editor));
  expect(times.flat().sort((a, b) => a - b)).toEqual([
    ...Array.from({length: 250}, (_, i) => 120 * i),
    ...Array.from({length: 50}, () => 36000),
  ]);
});
