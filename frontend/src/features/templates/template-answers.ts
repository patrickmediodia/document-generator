/* Checks what the API answers before the page uses it. */
import type {components} from '@/api-types';

export type TemplateSummary = components['schemas']['TemplateSummary'];

export interface UploadedTemplate {
  summary: TemplateSummary;
  /** What the API left as it was, in its own words. */
  notices: string[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isCount(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0;
}

function readIdentity(value: unknown) {
  if (!isRecord(value)) {
    return undefined;
  }
  const {id, name, uploaded_at: uploadedAt} = value;
  if (
    typeof id !== 'string' ||
    typeof name !== 'string' ||
    typeof uploadedAt !== 'string' ||
    Number.isNaN(Date.parse(uploadedAt))
  ) {
    return undefined;
  }
  return {id, name, uploaded_at: uploadedAt};
}

function readSummary(value: unknown): TemplateSummary | undefined {
  const identity = readIdentity(value);
  if (!identity || !isRecord(value) || !isCount(value.field_count)) {
    return undefined;
  }
  return {...identity, field_count: value.field_count};
}

function readNotice(value: unknown): string | undefined {
  return isRecord(value) && typeof value.message === 'string'
    ? value.message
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

export async function readUploadedTemplate(
  response: Response,
): Promise<UploadedTemplate | undefined> {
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
