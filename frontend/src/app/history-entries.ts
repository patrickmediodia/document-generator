/*
 * Numbers the app's own history entries, so that it can find its way back to
 * one of them.
 */
import {templateIdIn} from '@/lib/addresses';

/** What the app notes about one of its own history entries. */
interface EntryNote {
  number: number;
  /** Whether the entry before this one is the gallery's. */
  followsGallery: boolean;
}

export interface HistoryEntries {
  /**
   * Notes the present entry. To be called for every `popstate`, which comes
   * with each new entry and each visit of an older one. True if the address
   * has changed.
   */
  note: () => boolean;
  /** The number of the present entry. */
  present: () => number;
  /** Whether the entry before the present one is the gallery's. */
  followsGallery: () => boolean;
  /** Puts an address into the present entry. */
  write: (address: string) => void;
  /** Starts going to another entry. False if there is no way to it. */
  goTo: (number: number) => boolean;
}

function readNote(): EntryNote | undefined {
  const note: unknown = window.history.state;
  return typeof note === 'object' &&
    note !== null &&
    'number' in note &&
    typeof note.number === 'number' &&
    'followsGallery' in note &&
    typeof note.followsGallery === 'boolean'
    ? {number: note.number, followsGallery: note.followsGallery}
    : undefined;
}

export function createHistoryEntries(): HistoryEntries {
  let present: EntryNote | undefined;
  // No entry above this one is left. A new entry takes away all after it.
  let highest = -1;
  let {hash: address} = window.location;
  let {length} = window.history;

  /** The note for an entry that has none yet. */
  function noteFor(previousAddress: string): EntryNote {
    if (present === undefined) {
      return {number: 0, followsGallery: false};
    }
    // Firefox empties the entry's state when its address is loaded again.
    const isSameEntry =
      address === previousAddress && window.history.length <= length;
    if (isSameEntry) {
      return present;
    }
    const followsGallery = templateIdIn(previousAddress) === undefined;
    return {number: present.number + 1, followsGallery};
  }

  return {
    note() {
      const previousAddress = address;
      ({hash: address} = window.location);
      const noted = readNote();
      const next = noted ?? noteFor(previousAddress);
      if (!noted) {
        window.history.replaceState(next, '');
        if (next !== present) {
          highest = next.number;
        }
      }
      present = next;
      highest = Math.max(highest, next.number);
      ({length} = window.history);
      return address !== previousAddress;
    },
    present: () => present?.number ?? 0,
    followsGallery: () => readNote()?.followsGallery === true,
    write(next) {
      window.history.replaceState(window.history.state, '', next);
      ({hash: address} = window.location);
    },
    goTo(number) {
      const steps = number - (present?.number ?? 0);
      if (steps === 0 || number > highest) {
        return false;
      }
      window.history.go(steps);
      return true;
    },
  };
}
