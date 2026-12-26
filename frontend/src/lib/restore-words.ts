/* What the page says after a restore, wherever it was asked for. */

/** For a restored template, which comes back renamed if its name is taken. */
export function backWords(
  oldName: string,
  name: string,
): {title: string; text?: string} {
  return oldName === name
    ? {title: `"${name}" is back.`}
    : {
        title: `Your template is back as "${name}".`,
        text: `Another template is called "${oldName}" now.`,
      };
}

export function deletedForGoodWords(name: string): {
  title: string;
  text: string;
} {
  return {
    title: `"${name}" was deleted for good.`,
    text: 'If you still have the Word file, upload it again.',
  };
}
