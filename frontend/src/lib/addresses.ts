/* The addresses of the pages, which all come after the "#". */

export const galleryAddress = '#/';

export const recycleBinAddress = '#/recycle-bin';

export function templateAddress(id: string): string {
  return `#/templates/${encodeURIComponent(id)}`;
}

/** The ID in a template's address, if the address is one. */
export function templateIdIn(address: string): string | undefined {
  return /^#\/templates\/(?<id>[^/]+)$/u.exec(address)?.groups?.id;
}

/** Whether the text can be a template's ID at all. */
export function isTemplateId(id: string): boolean {
  return /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/iu.test(id);
}
