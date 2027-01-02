/* Remembers how to ask the form in this tab whether it holds answers. */
let check: (() => boolean) | undefined;

/** A hidden form lets go of its check, which still answers for it. */
export function noteAnswersCheck(next: (() => boolean) | null): void {
  if (next) {
    check = next;
  }
}

/** Whether the form on screen holds answers that leaving it would lose. */
export function holdsAnswers(): boolean {
  return (
    window.location.pathname.startsWith('/templates/') && check?.() === true
  );
}

/** Whether another account's arrival cleared answers, still to be said. */
let cleared = false;

/** Called before the work of the account that had the answers goes. */
export function noteAccountChange(): void {
  cleared = holdsAnswers();
}

export function forgetCleared(): void {
  cleared = false;
}

export function wereCleared(): boolean {
  return cleared;
}
