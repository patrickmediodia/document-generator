/* A template whose content controls already hold values. */
import type {Buffer} from 'node:buffer';

import {run, wordPackage} from './word-file';

/** A paragraph with a content control that holds these runs. */
function control(title: string, kind: string, content: string): string {
  const properties = `<w:alias w:val="${title}"/><w:tag w:val="${title}"/>${kind}`;
  return `<w:p>${run(`${title}: `)}<w:sdt><w:sdtPr>${properties}</w:sdtPr><w:sdtContent>${content}</w:sdtContent></w:sdt></w:p>`;
}

const bold = '<w:b/>';
const red = '<w:color w:val="C00000"/>';
const italic = '<w:i/>';
const plainText = '<w:text w:multiLine="1"/>';

function dated(title: string, day: string, shown: string): string {
  const kind = `<w:date w:fullDate="${day}T00:00:00Z"><w:dateFormat w:val="d MMMM yyyy"/><w:lid w:val="en-GB"/></w:date>`;
  return control(title, kind, run(shown, italic));
}

function list(element: string): string {
  const items = [
    ['Manila office', 'MNL'],
    ['Taguig office', 'TGG'],
  ] as const;
  const listed = items
    .map(
      ([shown, value]) =>
        `<w:listItem w:displayText="${shown}" w:value="${value}"/>`,
    )
    .join('');
  return `<w:${element}>${listed}</w:${element}>`;
}

/** The font that Word gives the symbol of a box. */
const symbolLook =
  '<w:rFonts w:ascii="MS Gothic" w:eastAsia="MS Gothic" w:hAnsi="MS Gothic" w:cs="MS Gothic" w:hint="eastAsia"/>';

function box(title: string, isTicked: boolean): string {
  const kind = `<w14:checkbox><w14:checked w14:val="${isTicked ? 1 : 0}"/></w14:checkbox>`;
  return control(title, kind, run(isTicked ? '☒' : '☐', symbolLook + bold));
}

/** Two lines in two looks, as one value. */
const terms = `${run('Thirty days.', bold)}<w:r><w:br/></w:r>${run('No discount.', red)}`;

const valued = [
  control('Terms', plainText, terms),
  dated('Signed', '2026-09-15', '15 September 2026'),
  dated('Founded', '1850-03-01', '1 March 1850'),
  control('Office', list('dropDownList'), run('Taguig office', red)),
  // Spelled unlike the option, which must stay so.
  control('Branch', list('comboBox'), run('manila office', bold)),
  box('Insured', true),
];

/** Every kind of starting value, and nothing that starts empty. */
export function valuedDocument(): Buffer {
  return wordPackage(valued.join(''));
}

/** The same, with fields whose places differ and a prompt. */
export function differingDocument(): Buffer {
  const prompt = `<w:showingPlcHdr/>${plainText}`;
  return wordPackage(
    [
      ...valued,
      control('Company', plainText, run('Northwind Studio')),
      control('Company', plainText, run('Contoso Trading')),
      box('Parking', true),
      box('Parking', false),
      control('Notes', prompt, run('Click or tap here to enter text.')),
    ].join(''),
  );
}
