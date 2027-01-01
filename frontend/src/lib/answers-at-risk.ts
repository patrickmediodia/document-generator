/* Remembers how to ask the form in this tab whether it holds answers. */
let check: (() => boolean) | undefined;

/** A hidden form lets go of its check, which still answers for it. */
export function noteAnswersCheck(next: (() => boolean) | null): void {
  if (next) {
    check = next;
  }
}

export function holdsAnswers(): boolean {
  return check?.() === true;
}
