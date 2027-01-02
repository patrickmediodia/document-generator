/* Supplies the first page that browser tests show on a card. */
import {Buffer} from 'node:buffer';

export const paper: Buffer = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAMAAAAECAIAAADETxJQAAAACXBIWXMAAArcAAAK3AEL85p7AAAAFUlEQVR4nGP4z8AAQQz//5+BIGwsAOYcHBh2+ZIrAAAAAElFTkSuQmCC',
  'base64',
);

export const picture: {
  body: Buffer;
  contentType: string;
  headers: Record<string, string>;
} = {
  body: paper,
  contentType: 'image/png',
  headers: {etag: '"first"', 'content-length': String(paper.length)},
};
