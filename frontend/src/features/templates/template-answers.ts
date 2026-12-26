/* Checks what the API answers before the page uses it. */
import type {components} from '@/api-types';
import {isCount, isRecord, readEach} from '@/lib/read-json';
import {readTemplateName} from '@/lib/template-name';
import type {TemplateName} from '@/lib/template-name';

export type TemplateSummary = components['schemas']['TemplateSummary'];

/** The notices about something that was taken in but may need a change. */
const toCheckCodes: ReadonlySet<string> = new Set<
  components['schemas']['NoticeCode']
>(['differing_checkboxes', 'differing_titles', 'starts_empty']);

export interface Notice {
  /** In the API's own words. */
  message: string;
  /** To check, where every other notice is about something left out. */
  isToCheck: boolean;
}

/** What the page reads of one template. */
export interface TemplateDetails {
  summary: TemplateSummary;
  notices: Notice[];
}

export interface UploadedTemplate extends TemplateDetails {
  /** The file was in the library before this upload. */
  wasStored: boolean;
  /** When its template was moved to the recycle bin, if it is there. */
  deletedAt?: string;
  /** The gallery's template with the name of that one. */
  sameName?: TemplateName;
}

function isSha256(value: unknown): value is string {
  return typeof value === 'string' && /^[0-9a-f]{64}$/u.test(value);
}

function isTime(value: unknown): value is string {
  return typeof value === 'string' && !Number.isNaN(Date.parse(value));
}

function readIdentity(value: unknown) {
  if (!isRecord(value)) {
    return undefined;
  }
  const {id, name, uploaded_at: uploadedAt, sha256} = value;
  if (
    typeof id !== 'string' ||
    typeof name !== 'string' ||
    !isTime(uploadedAt) ||
    !isSha256(sha256)
  ) {
    return undefined;
  }
  return {id, name, uploaded_at: uploadedAt, sha256};
}

function readSummary(value: unknown): TemplateSummary | undefined {
  const identity = readIdentity(value);
  if (!identity || !isRecord(value) || !isCount(value.field_count)) {
    return undefined;
  }
  return {...identity, field_count: value.field_count};
}

function readNotice(value: unknown): Notice | undefined {
  if (!isRecord(value)) {
    return undefined;
  }
  const {code, message} = value;
  return typeof code === 'string' && typeof message === 'string'
    ? {message, isToCheck: toCheckCodes.has(code)}
    : undefined;
}

export async function readTemplateList(
  response: Response,
): Promise<TemplateSummary[] | undefined> {
  const body: unknown = await response.json();
  return isRecord(body) ? readEach(body.templates, readSummary) : undefined;
}

function readDetails(body: unknown): TemplateDetails | undefined {
  const identity = readIdentity(body);
  if (!identity || !isRecord(body) || !Array.isArray(body.fields)) {
    return undefined;
  }
  const notices = readEach(body.notices, readNotice);
  if (!notices) {
    return undefined;
  }
  return {
    summary: {...identity, field_count: body.fields.length},
    notices,
  };
}

export async function readTemplate(
  response: Response,
): Promise<TemplateDetails | undefined> {
  return readDetails(await response.json());
}

export async function readUploadedTemplate(
  response: Response,
): Promise<UploadedTemplate | undefined> {
  const body: unknown = await response.json();
  const details = readDetails(body);
  if (!details || !isRecord(body)) {
    return undefined;
  }
  // Missing or null for a template in the gallery.
  const deletedAt = body.deleted_at ?? undefined;
  if (deletedAt !== undefined && !isTime(deletedAt)) {
    return undefined;
  }
  const sameName = readTemplateName(body.same_name);
  return {
    ...details,
    wasStored: response.status === 200,
    ...(deletedAt !== undefined && {deletedAt}),
    ...(sameName && {sameName}),
  };
}
