/* Builds Word files in code, so that none is committed. */
import {Buffer} from 'node:buffer';
import {crc32, inflateRawSync} from 'node:zlib';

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

/** Makes a .docx whose document holds this body. */
export function wordPackage(body: string): Buffer {
  return zip({
    '[Content_Types].xml': `<Types xmlns="${office}/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="${mainType}"/></Types>`,
    '_rels/.rels': `<Relationships xmlns="${office}/package/2006/relationships"><Relationship Id="r0" Type="${office}/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>`,
    'word/document.xml': `<w:document xmlns:w="${office}/wordprocessingml/2006/main" xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml"><w:body>${body}</w:body></w:document>`,
  });
}

/** A run of text, with its formatting if it has any. */
export function run(text: string, formatting = ''): string {
  const properties = formatting === '' ? '' : `<w:rPr>${formatting}</w:rPr>`;
  return `<w:r>${properties}<w:t xml:space="preserve">${text}</w:t></w:r>`;
}

/** A paragraph with some text and then a content control. */
function control(title: string, kind: string): string {
  // A check box that holds more than its symbol is no field.
  const shown = kind.includes('<w14:checkbox') ? '☐' : '____';
  return `<w:p>${run(`${title}: `)}<w:sdt><w:sdtPr><w:alias w:val="${title}"/><w:tag w:val="${title}"/>${kind}</w:sdtPr><w:sdtContent>${run(shown)}</w:sdtContent></w:sdt></w:p>`;
}

/** Marks what a control shows as Word's prompt, which is not a value. */
const prompt = '<w:showingPlcHdr/>';

function list(element: string, options: readonly string[]): string {
  const items = options
    .map(
      (option) => `<w:listItem w:displayText="${option}" w:value="${option}"/>`,
    )
    .join('');
  return `${prompt}<w:${element}>${items}</w:${element}>`;
}

/** The fields of a form to fill in, by kind. Each name is its label. */
export interface FormFields {
  text?: readonly string[];
  date?: readonly string[];
  dropdown?: Readonly<Record<string, readonly string[]>>;
  combobox?: Readonly<Record<string, readonly string[]>>;
  checkbox?: readonly string[];
  /** Checkboxes that the document has ticked. */
  ticked?: readonly string[];
}

/** Makes a .docx whose fields come in the order of the kinds above. */
export function formDocument({
  text = [],
  date = [],
  dropdown = {},
  combobox = {},
  checkbox = [],
  ticked = [],
}: FormFields): Buffer {
  const dateKind = `${prompt}<w:date><w:dateFormat w:val="d MMMM yyyy"/></w:date>`;
  return wordPackage(
    [
      ...text.map((name) => `<w:p>${run(`${name}: {{${name}}}`)}</w:p>`),
      ...date.map((name) => control(name, dateKind)),
      ...Object.entries(dropdown).map(([name, options]) =>
        control(name, list('dropDownList', options)),
      ),
      ...Object.entries(combobox).map(([name, options]) =>
        control(name, list('comboBox', options)),
      ),
      ...checkbox.map((name) => control(name, '<w14:checkbox/>')),
      ...ticked.map((name) =>
        control(
          name,
          '<w14:checkbox><w14:checked w14:val="1"/></w14:checkbox>',
        ),
      ),
    ].join(''),
  );
}

/** The content of one entry of a zip archive. */
function entryOf(archive: Buffer, path: string): Buffer {
  const end = archive.lastIndexOf('PK\u0005\u0006');
  let at = archive.readUInt32LE(end + 16);
  for (let count = archive.readUInt16LE(end + 10); count > 0; count -= 1) {
    const nameLength = archive.readUInt16LE(at + 28);
    const name = archive.subarray(at + 46, at + 46 + nameLength).toString();
    if (name === path) {
      const local = archive.readUInt32LE(at + 42);
      const start =
        local +
        30 +
        archive.readUInt16LE(local + 26) +
        archive.readUInt16LE(local + 28);
      const data = archive.subarray(
        start,
        start + archive.readUInt32LE(at + 20),
      );
      return archive.readUInt16LE(at + 10) === 0 ? data : inflateRawSync(data);
    }
    at +=
      46 +
      nameLength +
      archive.readUInt16LE(at + 30) +
      archive.readUInt16LE(at + 32);
  }
  throw new Error(`No ${path} in the archive.`);
}

/** What stands in the body of a Word file's document. */
export function bodyOf(file: Buffer): string {
  const xml = entryOf(file, 'word/document.xml').toString();
  return /<w:body>(?<body>.*)<\/w:body>/su.exec(xml)?.groups?.body ?? '';
}

/** The text that a Word file shows, one line for each paragraph. */
export function textOf(file: Buffer): string {
  const xml = entryOf(file, 'word/document.xml').toString();
  return [...xml.matchAll(/<w:p[ >].*?<\/w:p>/gsu)]
    .map(([paragraph]) =>
      [...paragraph.matchAll(/<w:t(?: [^>]*)?>(?<text>[^<]*)<\/w:t>/gu)]
        .map((match) => match.groups?.text ?? '')
        .join(''),
    )
    .join('\n');
}

/**
 * Makes a .docx with one paragraph for each line. Write {{name}} for a field;
 * unmatched braces make the API report a notice.
 */
export function wordDocument(...lines: string[]): Buffer {
  const paragraphs = lines
    .map((line) => `<w:p><w:r><w:t>${line}</w:t></w:r></w:p>`)
    .join('');
  return wordPackage(paragraphs);
}
