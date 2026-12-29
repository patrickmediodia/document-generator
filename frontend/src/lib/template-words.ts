/* What the page says after a restore, wherever it was asked for. */
import {isolated} from '@/lib/isolate-name';

/** For a restored template, which comes back renamed if its name is taken. */
export function backWords(
  oldName: string,
  name: string,
): {title: string; text?: string} {
  return oldName === name
    ? {title: `"${isolated(name)}" is back.`}
    : {
        title: `Your template is back as "${isolated(name)}".`,
        text: `Another template is called "${isolated(oldName)}" now.`,
      };
}

export function deletedForGoodWords(name: string): {
  title: string;
  text: string;
} {
  return {
    title: `"${isolated(name)}" was deleted for good.`,
    text: 'If you still have the Word file, upload it again.',
  };
}

export function changeFailed(
  action: 'delete' | 'restore',
  name: string,
  reason: string | undefined,
): {title: string; text: string} {
  const quoted = `"${isolated(name)}"`;
  return reason === undefined
    ? {
        title: `Couldn't confirm that ${quoted} was ${action === 'delete' ? 'deleted' : 'restored'}.`,
        text: "The app didn't respond.",
      }
    : {title: `Couldn't ${action} ${quoted}.`, text: reason};
}
