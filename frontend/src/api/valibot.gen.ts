// Generated from openapi.yaml. Do not edit.
// @ts-nocheck

import * as v from 'valibot';

/**
 * Person
 */
export const vPerson = v.object({
  name: v.string(),
  is_administrator: v.boolean(),
  account_tag: v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
});

/**
 * Session
 */
export const vSession = v.object({
  sign_in: v.boolean(),
  person: v.nullable(vPerson),
});

/**
 * HealthResponse
 */
export const vHealthResponse = v.object({
  status: v.literal('ok'),
});

/**
 * CheckboxField
 */
export const vCheckboxField = v.object({
  id: v.string(),
  label: v.string(),
  occurrences: v.pipe(v.number(), v.integer(), v.minValue(0)),
  type: v.literal('checkbox'),
  checked: v.boolean(),
  differs: v.boolean(),
});

/**
 * ChoiceOption
 */
export const vChoiceOption = v.object({
  label: v.string(),
  value: v.string(),
});

/**
 * ChoiceField
 */
export const vChoiceField = v.object({
  id: v.string(),
  label: v.string(),
  occurrences: v.pipe(v.number(), v.integer(), v.minValue(0)),
  type: v.literal('choice'),
  allows_other: v.boolean(),
  options: v.array(vChoiceOption),
  start: v.string(),
});

/**
 * DateField
 */
export const vDateField = v.object({
  id: v.string(),
  label: v.string(),
  occurrences: v.pipe(v.number(), v.integer(), v.minValue(0)),
  type: v.literal('date'),
  date_format: v.nullable(v.string()),
  start: v.string(),
});

/**
 * EmptyAnswers
 */
export const vEmptyAnswers = v.strictObject({});

/**
 * PreviewRequest
 */
export const vPreviewRequest = v.strictObject({
  answers: vEmptyAnswers,
});

/**
 * DocumentRequest
 */
export const vDocumentRequest = v.object({
  answers: v.object({}),
});

/**
 * ErrorCode
 */
export const vErrorCode = v.string();

/**
 * NoticeCode
 */
export const vNoticeCode = v.string();

/**
 * Notice
 */
export const vNotice = v.object({
  code: vNoticeCode,
  message: v.string(),
});

/**
 * TemplateName
 */
export const vTemplateName = v.object({
  id: v.pipe(v.string(), v.uuid()),
  name: v.string(),
});

/**
 * ErrorResponse
 */
export const vErrorResponse = v.object({
  code: vErrorCode,
  message: v.string(),
  same_name: v.nullish(vTemplateName),
});

/**
 * DeletedTemplate
 */
export const vDeletedTemplate = v.object({
  id: v.pipe(v.string(), v.uuid()),
  name: v.string(),
  deleted_at: v.pipe(
    v.string(),
    v.isoTimestamp(),
    v.check((value) => Number.isFinite(Date.parse(value))),
  ),
  days_left: v.pipe(v.number(), v.integer(), v.minValue(0)),
  size: v.pipe(v.number(), v.integer(), v.minValue(0)),
  sha256: v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  may_delete: v.boolean(),
  uploaded_by: v.nullable(v.string()),
});

/**
 * RecycleBin
 */
export const vRecycleBin = v.object({
  templates: v.array(vDeletedTemplate),
});

/**
 * TemplateSummary
 */
export const vTemplateSummary = v.object({
  id: v.pipe(v.string(), v.uuid()),
  name: v.string(),
  uploaded_at: v.pipe(
    v.string(),
    v.isoTimestamp(),
    v.check((value) => Number.isFinite(Date.parse(value))),
  ),
  sha256: v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  field_count: v.pipe(v.number(), v.integer(), v.minValue(0)),
  may_delete: v.boolean(),
  uploaded_by: v.nullable(v.string()),
});

/**
 * TemplateList
 */
export const vTemplateList = v.object({
  templates: v.array(vTemplateSummary),
});

/**
 * TextField
 */
export const vTextField = v.object({
  id: v.string(),
  label: v.string(),
  occurrences: v.pipe(v.number(), v.integer(), v.minValue(0)),
  type: v.literal('text'),
  start: v.string(),
});

/**
 * TemplateField
 */
export const vTemplateField = v.variant('type', [
  vTextField,
  vDateField,
  vChoiceField,
  vCheckboxField,
]);

/**
 * Template
 */
export const vTemplate = v.object({
  id: v.pipe(v.string(), v.uuid()),
  name: v.string(),
  uploaded_at: v.pipe(
    v.string(),
    v.isoTimestamp(),
    v.check((value) => Number.isFinite(Date.parse(value))),
  ),
  sha256: v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  fields: v.array(vTemplateField),
  notices: v.array(vNotice),
  may_delete: v.boolean(),
  uploaded_by: v.nullable(v.string()),
});

/**
 * StoredTemplate
 */
export const vStoredTemplate = v.object({
  id: v.pipe(v.string(), v.uuid()),
  name: v.string(),
  uploaded_at: v.pipe(
    v.string(),
    v.isoTimestamp(),
    v.check((value) => Number.isFinite(Date.parse(value))),
  ),
  sha256: v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  fields: v.array(vTemplateField),
  notices: v.array(vNotice),
  deleted_at: v.nullish(
    v.pipe(
      v.string(),
      v.isoTimestamp(),
      v.check((value) => Number.isFinite(Date.parse(value))),
    ),
  ),
  same_name: v.nullish(vTemplateName),
  may_delete: v.boolean(),
  uploaded_by: v.nullable(v.string()),
});

/**
 * Successful Response
 */
export const vHealthResponse2 = vHealthResponse;

export const vListTemplatesHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

/**
 * Successful Response
 */
export const vListTemplatesResponse = vTemplateList;

export const vUploadTemplateBody = v.string();

export const vUploadTemplateHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

export const vUploadTemplateQuery = v.object({
  filename: v.pipe(v.string(), v.minLength(1), v.maxLength(255)),
});

export const vUploadTemplateResponse = v.union([vStoredTemplate, vTemplate]);

export const vDeleteTemplateHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

export const vDeleteTemplatePath = v.object({
  template_id: v.pipe(v.string(), v.uuid()),
});

/**
 * Successful Response
 */
export const vDeleteTemplateResponse = v.void();

export const vGetTemplateHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

export const vGetTemplatePath = v.object({
  template_id: v.pipe(v.string(), v.uuid()),
});

/**
 * Successful Response
 */
export const vGetTemplateResponse = vTemplate;

export const vCreateDocumentBody = vDocumentRequest;

export const vCreateDocumentHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

export const vCreateDocumentPath = v.object({
  template_id: v.pipe(v.string(), v.uuid()),
});

/**
 * With sign-in off, the finished file. With sign-in on, an ASCII text/plain stream only. After generation the server immediately flushes `ready <id>\n` with a fresh random lowercase UUIDv4 independent of identity. Keep the POST open and navigate an iframe to /api/downloads/{request_id} using that ID within 15 seconds of readiness. The final line is `released\n` on claim or `expired\n` on expiry if still connected. Each \n is one LF. Release confirms authorization only. The browser can still block or cancel the save. Disconnect, cancellation, logout, restart or failure ends any pending claim. Never redirect, compress, buffer or cache this stream.
 */
export const vCreateDocumentResponse = v.string();

export const vCreatePdfBody = vDocumentRequest;

export const vCreatePdfHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

export const vCreatePdfPath = v.object({
  template_id: v.pipe(v.string(), v.uuid()),
});

/**
 * With sign-in off, the finished file. With sign-in on, an ASCII text/plain stream only. After generation the server immediately flushes `ready <id>\n` with a fresh random lowercase UUIDv4 independent of identity. Keep the POST open and navigate an iframe to /api/downloads/{request_id} using that ID within 15 seconds of readiness. The final line is `released\n` on claim or `expired\n` on expiry if still connected. Each \n is one LF. Release confirms authorization only. The browser can still block or cancel the save. Disconnect, cancellation, logout, restart or failure ends any pending claim. Never redirect, compress, buffer or cache this stream.
 */
export const vCreatePdfResponse = v.string();

export const vPreviewTemplateBody = vPreviewRequest;

export const vPreviewTemplateHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

export const vPreviewTemplatePath = v.object({
  template_id: v.pipe(v.string(), v.uuid()),
});

/**
 * The blank template for in-memory viewing.
 */
export const vPreviewTemplateResponse = v.string();

export const vGetAttachmentHeaders = v.object({
  'Sec-Fetch-Site': v.literal('same-origin'),
  'Sec-Fetch-Mode': v.literal('navigate'),
  'Sec-Fetch-Dest': v.literal('iframe'),
  Origin: v.optional(v.string()),
});

export const vGetAttachmentPath = v.object({
  request_id: v.pipe(v.string(), v.uuid()),
});

/**
 * The claimed file in the format requested by the POST.
 */
export const vGetAttachmentResponse = v.string();

export const vListRecycleBinHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

/**
 * Successful Response
 */
export const vListRecycleBinResponse = vRecycleBin;

export const vDeleteForGoodHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

export const vDeleteForGoodPath = v.object({
  template_id: v.pipe(v.string(), v.uuid()),
});

/**
 * Successful Response
 */
export const vDeleteForGoodResponse = v.void();

export const vRestoreTemplateHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

export const vRestoreTemplatePath = v.object({
  template_id: v.pipe(v.string(), v.uuid()),
});

/**
 * Successful Response
 */
export const vRestoreTemplateResponse = vTemplate;

/**
 * Successful Response
 */
export const vGetSessionApiSessionGetResponse = vSession;

export const vSignOutApiSessionLogoutPostHeaders = v.object({
  'X-Document-Account': v.optional(
    v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/)),
  ),
});

/**
 * Successful Response
 */
export const vSignOutApiSessionLogoutPostResponse = v.void();

export const vEndSessionsApiSessionBackchannelLogoutPostBody = v.object({
  logout_token: v.string(),
});
