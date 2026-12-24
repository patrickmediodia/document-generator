/* Builds Word files in code, so that none is committed. */
import {Buffer} from 'node:buffer';
import {crc32} from 'node:zlib';

const office = 'http://schemas.openxmlformats.org';
const mainType =
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml';

/** The fields that both kinds of zip header share. */
function entryDetails(name: Buffer, data: Buffer): Buffer {
  const details = Buffer.alloc(22);
  details.writeUInt16LE(20, 0);
  details.writeUInt32LE(crc32(data), 10);
  details.writeUInt32LE(data.length, 14);
  details.writeUInt32LE(data.length, 18);
  const nameLength = Buffer.alloc(2);
  nameLength.writeUInt16LE(name.length);
  return Buffer.concat([details, nameLength]);
}

/** The entry as it comes before the listing, followed by its content. */
function localEntry(name: Buffer, data: Buffer, details: Buffer): Buffer {
  const signature = Buffer.from('PK\u0003\u0004');
  return Buffer.concat([signature, details, Buffer.alloc(2), name, data]);
}

/** The entry's line in the listing at the end of the archive. */
function listing(name: Buffer, details: Buffer, offset: number): Buffer {
  const record = Buffer.alloc(46);
  record.write('PK\u0001\u0002');
  record.writeUInt16LE(20, 4);
  details.copy(record, 6);
  record.writeUInt32LE(offset, 42);
  return Buffer.concat([record, name]);
}

function ending(count: number, listed: number, offset: number): Buffer {
  const record = Buffer.alloc(22);
  record.write('PK\u0005\u0006');
  record.writeUInt16LE(count, 8);
  record.writeUInt16LE(count, 10);
  record.writeUInt32LE(listed, 12);
  record.writeUInt32LE(offset, 16);
  return record;
}

/** Zips the files without compressing them. */
function zip(files: Record<string, string>): Buffer {
  const entries: Buffer[] = [];
  const listings: Buffer[] = [];
  let offset = 0;
  for (const [path, content] of Object.entries(files)) {
    const name = Buffer.from(path);
    const data = Buffer.from(content);
    const details = entryDetails(name, data);
    const entry = localEntry(name, data, details);
    entries.push(entry);
    listings.push(listing(name, details, offset));
    offset += entry.length;
  }
  const listed = Buffer.concat(listings);
  const end = ending(entries.length, listed.length, offset);
  return Buffer.concat([...entries, listed, end]);
}

/**
 * Makes a .docx with one paragraph for each line. Write {{name}} for a field;
 * unmatched braces make the API report a notice.
 */
export function wordDocument(...lines: string[]): Buffer {
  const paragraphs = lines
    .map((line) => `<w:p><w:r><w:t>${line}</w:t></w:r></w:p>`)
    .join('');
  return zip({
    '[Content_Types].xml': `<Types xmlns="${office}/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="${mainType}"/></Types>`,
    '_rels/.rels': `<Relationships xmlns="${office}/package/2006/relationships"><Relationship Id="r0" Type="${office}/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>`,
    'word/document.xml': `<w:document xmlns:w="${office}/wordprocessingml/2006/main"><w:body>${paragraphs}</w:body></w:document>`,
  });
}
