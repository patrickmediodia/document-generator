/* Distinguishes a final deletion refusal from failures that allow retry. */
import type {Failure} from '@/lib/api-failure';

export function denialReason(failure: Failure): string | undefined {
  return failure.kind === 'refused' &&
    failure.status === 403 &&
    failure.code === 'not_permitted'
    ? failure.message
    : undefined;
}
