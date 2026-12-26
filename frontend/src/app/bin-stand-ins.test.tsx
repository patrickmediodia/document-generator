// @vitest-environment jsdom

import {cleanup, render, screen} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {NoMessage} from './bin-stand-ins';

afterEach(cleanup);

test('does not claim that the template is deleted, as it may be back', () => {
  render(<NoMessage />);

  expect(screen.queryByText(/deleted/u)).toBeNull();
  expect(screen.getByText(/Copy any answers you need/u)).toBeDefined();
});
