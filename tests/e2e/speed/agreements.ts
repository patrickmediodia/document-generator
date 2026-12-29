/* Supplies five-page agreements and checks the competing file transfers. */
import {spawnSync} from 'node:child_process';

import type {APIRequestContext} from '@playwright/test';

import {run, wordPackage} from '../helpers/word-file.ts';

function agreement(name: string) {
  const pages = Array.from({length: 5}, (_, page) => {
    const clauses = Array.from({length: 4}, (_entry, item) => {
      const field = 4 * page + item;
      return `<w:p>${run(`Tenant ${field}: {{tenant${field}}}`)}</w:p><w:p>${run('Rent falls due on the first day of each month.')}</w:p>`;
    });
    return `<w:p>${run(name)}</w:p>${clauses.join('')}`;
  });
  return wordPackage(pages.join('<w:p><w:r><w:br w:type="page"/></w:r></w:p>'));
}

export async function upload(
  client: APIRequestContext,
  name: string,
): Promise<string> {
  const response = await client.post('/api/templates', {
    params: {filename: `${name}.docx`},
    headers: {
      'content-type':
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    },
    data: agreement(name),
  });
  const body: unknown = await response.json();
  if (
    response.status() !== 201 ||
    typeof body !== 'object' ||
    body === null ||
    !('id' in body) ||
    typeof body.id !== 'string'
  ) {
    throw Error(`Upload failed (${response.status()})`);
  }
  return body.id;
}

function fieldId(first: unknown) {
  if (
    typeof first !== 'object' ||
    first === null ||
    !('id' in first) ||
    typeof first.id !== 'string'
  ) {
    throw Error('Missing first field');
  }
  return first.id;
}

export async function template(
  client: APIRequestContext,
  index: string,
): Promise<Lease> {
  const id = await upload(client, `Lease${index}`);
  const path = `/api/templates/${id}`;
  const response = await client.get(path);
  const body: unknown = await response.json();
  if (
    typeof body !== 'object' ||
    body === null ||
    !('fields' in body) ||
    !Array.isArray(body.fields) ||
    body.fields.length !== 20
  ) {
    throw Error('Expected twenty fields');
  }
  return {id, path: `${path}/pdfs`, field: fieldId(body.fields[0])};
}

export interface Lease {
  id: string;
  path: string;
  field: string;
}

export async function download(
  client: APIRequestContext,
  lease: Lease,
  index: number,
): Promise<void> {
  const marker = `Sample${index}`;
  const response = await client.post(lease.path, {
    data: {answers: {[lease.field]: marker}},
    timeout: 60000,
  });
  const result = spawnSync('pdftotext', ['-', '-'], {
    input: await response.body(),
    encoding: 'utf8',
    timeout: 5000,
  });
  await response.dispose();
  if (
    !response.ok() ||
    result.status !== 0 ||
    result.stdout.split('\f').length !== 6 ||
    !result.stdout.includes(marker)
  ) {
    throw Error(`Download failed or wrong content (${response.status()})`);
  }
}
