/* Remembers how to ask the form in this tab whether it holds answers. */
let lastCheck: (() => boolean) | undefined;

export function keepLastAnswersCheck(next: (() => boolean) | null): void {
  if (next) {
    lastCheck = next;
  }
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
