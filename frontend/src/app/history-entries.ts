/*
 * Numbers the app's own history entries, so that it can find its way back to
 * one of them.
 */

/** What the app notes about one of its own history entries. */
interface EntryNote {
  number: number;
  /** Whether the entry before this one is the gallery's. */
  followsGallery: boolean;
}

export interface HistoryEntries {
  /** Notes a new entry. One that has a note is being visited again. */
  note: (followsGallery: boolean) => void;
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
  let present = -1;
  // No entry above this one is left. A new entry takes away all after it.
  let highest = -1;

  return {
    note(followsGallery) {
      const noted = readNote();
      if (noted) {
        present = noted.number;
        highest = Math.max(highest, present);
      } else {
        present += 1;
        highest = present;
        window.history.replaceState({number: present, followsGallery}, '');
      }
    },
    present: () => present,
    followsGallery: () => readNote()?.followsGallery === true,
    write(address) {
      window.history.replaceState(window.history.state, '', address);
    },
    goTo(number) {
      const steps = number - present;
      if (steps === 0 || number > highest) {
        return false;
      }
      window.history.go(steps);
      return true;
    },
  };
}
