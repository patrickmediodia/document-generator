/* Tells whether this tab's answers are at risk, or were lost to another account. */
let lastCheck: (() => boolean) | undefined;

export function keepLastAnswersCheck(next: (() => boolean) | null): void {
  if (next) {
    lastCheck = next;
  }
}

export function forgetAnswers(): void {
  lastCheck = undefined;
}

export function holdsAnswers(): boolean {
  return (
    window.location.pathname.startsWith('/templates/') && lastCheck?.() === true
  );
}

let cleared = false;

export function noteAccountChange(): void {
  cleared = holdsAnswers();
}

export function forgetCleared(): void {
  cleared = false;
}

export function wereCleared(): boolean {
  return cleared;
}
