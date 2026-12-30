/* Checks interruptions to the entrance of a template layout. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {addTemplates, test} from '../helpers/library';
import {holdStill} from '../helpers/motion';
import {chooseView} from '../helpers/toolbar';

async function open(page: Page) {
  await page.goto('/');
  await page.getByRole('searchbox').fill('Offer');
  await holdStill(page);
}

async function entrances(page: Page) {
  return page
    .getByRole('list')
    .or(page.getByRole('table'))
    .evaluate((results) =>
      results.getAnimations().map((animation) => ({
        duration: animation.effect?.getTiming().duration,
        opacity: getComputedStyle(results).opacity,
        transform: getComputedStyle(results).transform,
      })),
    );
}

const entrance = [
  {duration: 200, opacity: '0.65', transform: 'matrix(1, 0, 0, 1, 0, 4)'},
];

test('enters only the incoming results until search or focus interrupts', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer', 'Offer B', 'Contract');
  await open(page);
  expect(await entrances(page)).toStrictEqual([]);
  await chooseView(page, 'Table');
  await expect(page.getByRole('button', {name: 'View, Table'})).toBeFocused();
  expect(await entrances(page)).toStrictEqual(entrance);
  await chooseView(page, 'Gallery');
  expect(await entrances(page)).toStrictEqual(entrance);
  await page.getByRole('searchbox').fill('Offer B');
  expect(await entrances(page)).toStrictEqual([]);
  await chooseView(page, 'Gallery');
  expect(await entrances(page)).toStrictEqual([]);
  await chooseView(page, 'Table');
  await page.getByRole('link', {name: 'Offer B'}).focus();
  expect(await entrances(page)).toStrictEqual([]);
});

test('stops the entrance when reduced motion is requested', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  await open(page);
  await chooseView(page, 'Table');
  expect(await entrances(page)).toStrictEqual(entrance);
  await page.emulateMedia({reducedMotion: 'reduce'});
  await expect.poll(async () => entrances(page)).toStrictEqual([]);
  await chooseView(page, 'Gallery');
  expect(await entrances(page)).toStrictEqual([]);
});

test('removes the departing card on a switch and lets Undo interrupt', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer', 'Offer B');
  await open(page);
  await page.getByRole('button', {name: 'Delete Offer B'}).press('Enter');
  const undo = page.getByRole('button', {name: 'Undo'});
  await expect(undo).toBeVisible();
  await expect(page.getByText('2 fields')).toHaveCount(2);
  await chooseView(page, 'Table');
  await expect(page.getByText('2 fields')).toHaveCount(0);
  expect(await entrances(page)).toStrictEqual(entrance);
  await undo.press('Enter');
  await expect(page.getByRole('link', {name: 'Offer B'})).toBeFocused();
  expect(await entrances(page)).toStrictEqual([]);
});
