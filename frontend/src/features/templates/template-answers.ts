/* Checks what the API answers before the page uses it. */
import type {components} from '@/api-types';

export type TemplateSummary = components['schemas']['TemplateSummary'];

/** The notice about something that was taken in but may need a change. */
const toCheckCode: components['schemas']['NoticeCode'] = 'differing_checkboxes';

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
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isCount(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0;
}

function isSha256(value: unknown): value is string {
  return typeof value === 'string' && /^[0-9a-f]{64}$/u.test(value);
}

function readIdentity(value: unknown) {
  if (!isRecord(value)) {
    return undefined;
  }
  const {id, name, uploaded_at: uploadedAt, sha256} = value;
  if (
    typeof id !== 'string' ||
    typeof name !== 'string' ||
    typeof uploadedAt !== 'string' ||
    Number.isNaN(Date.parse(uploadedAt)) ||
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
    ? {message, isToCheck: code === toCheckCode}
    : undefined;
}

/** Reads every item, or nothing if the value is not a list of good items. */
function readEach<Item>(
  value: unknown,
  readItem: (item: unknown) => Item | undefined,
): Item[] | undefined {
  if (!Array.isArray(value)) {
    return undefined;
  }
  const items = value.map(readItem).filter((item) => item !== undefined);
  return items.length === value.length ? items : undefined;
}

export async function readTemplateList(
  response: Response,
): Promise<TemplateSummary[] | undefined> {
  const body: unknown = await response.json();
  return isRecord(body) ? readEach(body.templates, readSummary) : undefined;
}

export async function readTemplate(
  response: Response,
): Promise<TemplateDetails | undefined> {
  const body: unknown = await response.json();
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

export async function readUploadedTemplate(
  response: Response,
): Promise<UploadedTemplate | undefined> {
  const details = await readTemplate(response);
  return details && {...details, wasStored: response.status === 200};
}
