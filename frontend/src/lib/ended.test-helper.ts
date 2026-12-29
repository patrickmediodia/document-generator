/* Tells how a request ended, for tests of the requests themselves. */
import {failureOf} from './api-failure';
import type {Failure} from './api-failure';

export async function ended<Data>(
  request: Promise<Data>,
): Promise<{kind: 'ok'; data: Data} | Failure> {
  try {
    return {kind: 'ok', data: await request};
  } catch (error) {
    return failureOf(error);
  }
}
