// Generated from openapi.yaml. Do not edit.
// @ts-nocheck

export type ClientOptions = {
  baseUrl: `${string}://openapi.yaml` | (string & {});
};

/**
 * Session
 */
export type Session = {
  /**
   * Sign In
   *
   * Whether this app asks people to sign in.
   */
  sign_in: boolean;
  /**
   * Who is signed in, if anyone.
   */
  person: Person | null;
  /**
   * Sign In Chooser
   *
   * Whether people choose how to sign in. Absent means false.
   */
  sign_in_chooser?: boolean;
};

/**
 * Person
 */
export type Person = {
  /**
   * Name
   */
  name: string;
  /**
   * Is Administrator
   */
  is_administrator: boolean;
  /**
   * Account Tag
   *
   * Opaque account tag for this app. Gives no access.
   */
  account_tag: string;
};

/**
 * HealthResponse
 */
export type HealthResponse = {
  /**
   * Status
   */
  status: 'ok';
};

/**
 * ChoiceField
 */
export type ChoiceField = {
  /**
   * Id
   */
  id: string;
  /**
   * Label
   */
  label: string;
  /**
   * Occurrences
   */
  occurrences: number;
  /**
   * Type
   */
  type: 'choice';
  /**
   * Allows Other
   */
  allows_other: boolean;
  /**
   * Options
   */
  options: Array<ChoiceOption>;
  /**
   * Start
   *
   * What the template's list control shows, or empty.
   */
  start: string;
};

/**
 * CheckboxField
 */
export type CheckboxField = {
  /**
   * Id
   */
  id: string;
  /**
   * Label
   */
  label: string;
  /**
   * Occurrences
   */
  occurrences: number;
  /**
   * Type
   */
  type: 'checkbox';
  /**
   * Checked
   *
   * Whether the template has every box of this name ticked.
   */
  checked: boolean;
  /**
   * Differs
   *
   * Whether only some boxes of this name are ticked.
   */
  differs: boolean;
};

/**
 * ChoiceOption
 */
export type ChoiceOption = {
  /**
   * Label
   */
  label: string;
  /**
   * Value
   */
  value: string;
};

/**
 * DateField
 */
export type DateField = {
  /**
   * Id
   */
  id: string;
  /**
   * Label
   */
  label: string;
  /**
   * Occurrences
   */
  occurrences: number;
  /**
   * Type
   */
  type: 'date';
  /**
   * Date Format
   */
  date_format: string | null;
  /**
   * Start
   *
   * The template's date as YYYY-MM-DD, or empty.
   */
  start: string;
};

/**
 * DocumentFormat
 */
export type DocumentFormat = 'word' | 'pdf';

/**
 * DocumentRequest
 */
export type DocumentRequest = {
  format: DocumentFormat;
  /**
   * Answers
   */
  answers: {
    [key: string]: string | boolean;
  };
};

/**
 * ErrorResponse
 */
export type ErrorResponse = {
  code: ErrorCode;
  /**
   * Message
   */
  message: string;
  /**
   * The gallery's template of this name, if any.
   */
  same_name?: TemplateName | null;
};

/**
 * ErrorCode
 */
export type ErrorCode =
  | 'invalid_request'
  | 'request_not_allowed'
  | 'login_required'
  | 'not_permitted'
  | 'account_changed'
  | 'attachment_unavailable'
  | 'template_not_found'
  | 'template_in_recycle_bin'
  | 'file_too_large'
  | 'unsupported_media_type'
  | 'not_word_document'
  | 'damaged_file'
  | 'contents_too_large'
  | 'contains_macros'
  | 'unsafe_content'
  | 'no_fields'
  | 'field_conflict'
  | 'storage_unavailable'
  | 'template_file_damaged'
  | 'library_full'
  | 'disk_full'
  | 'check_failed'
  | 'server_busy'
  | 'answers_too_large'
  | 'invalid_answers'
  | 'conversion_failed'
  | 'converter_unavailable'
  | 'preview_pending'
  | 'preview_unavailable';

/**
 * Notice
 */
export type Notice = {
  code: NoticeCode;
  /**
   * Message
   */
  message: string;
};

/**
 * NoticeCode
 */
export type NoticeCode =
  | 'malformed_marker'
  | 'unsupported_control'
  | 'locked_content'
  | 'differing_checkboxes'
  | 'marker_in_equation'
  | 'starts_empty'
  | 'differing_titles'
  | 'name_left';

/**
 * Template
 */
export type Template = {
  /**
   * Id
   */
  id: string;
  /**
   * Name
   */
  name: string;
  /**
   * Uploaded At
   */
  uploaded_at: string;
  /**
   * Sha256
   */
  sha256: string;
  /**
   * Fields
   */
  fields: Array<TemplateField>;
  /**
   * Notices
   */
  notices: Array<Notice>;
  /**
   * May Delete
   *
   * May this person delete it? Always true without sign-in.
   */
  may_delete: boolean;
  /**
   * Uploaded By
   *
   * The uploader's name, if the app knows it.
   */
  uploaded_by: string | null;
};

/**
 * StoredTemplate
 */
export type StoredTemplate = {
  /**
   * Id
   */
  id: string;
  /**
   * Name
   */
  name: string;
  /**
   * Uploaded At
   */
  uploaded_at: string;
  /**
   * Sha256
   */
  sha256: string;
  /**
   * Fields
   */
  fields: Array<TemplateField>;
  /**
   * Notices
   */
  notices: Array<Notice>;
  /**
   * Deleted At
   *
   * When it went to the recycle bin, if it is there.
   */
  deleted_at?: string | null;
  /**
   * The gallery's template of this name, if any.
   */
  same_name?: TemplateName | null;
  /**
   * May Delete
   *
   * May this person delete it? Always true without sign-in.
   */
  may_delete: boolean;
  /**
   * Uploaded By
   *
   * The uploader's name, if the app knows it.
   */
  uploaded_by: string | null;
};

/**
 * TemplateName
 */
export type TemplateName = {
  /**
   * Id
   */
  id: string;
  /**
   * Name
   */
  name: string;
};

/**
 * RecycleBin
 */
export type RecycleBin = {
  /**
   * Templates
   */
  templates: Array<DeletedTemplate>;
};

/**
 * DeletedTemplate
 */
export type DeletedTemplate = {
  /**
   * Id
   */
  id: string;
  /**
   * Name
   */
  name: string;
  /**
   * Deleted At
   */
  deleted_at: string;
  /**
   * Days Left
   *
   * Days the app still has to run. 0: within a day.
   */
  days_left: number;
  /**
   * Size
   *
   * The bytes that its files take.
   */
  size: number;
  /**
   * Sha256
   */
  sha256: string;
  /**
   * May Delete
   *
   * May this person delete it? Always true without sign-in.
   */
  may_delete: boolean;
  /**
   * Uploaded By
   *
   * The uploader's name, if the app knows it.
   */
  uploaded_by: string | null;
};

/**
 * TemplateField
 */
export type TemplateField =
  | ({
      type: 'text';
    } & TextField)
  | ({
      type: 'date';
    } & DateField)
  | ({
      type: 'choice';
    } & ChoiceField)
  | ({
      type: 'checkbox';
    } & CheckboxField);

/**
 * TemplateList
 */
export type TemplateList = {
  /**
   * Templates
   */
  templates: Array<TemplateSummary>;
};

/**
 * TemplateSummary
 */
export type TemplateSummary = {
  /**
   * Id
   */
  id: string;
  /**
   * Name
   */
  name: string;
  /**
   * Uploaded At
   */
  uploaded_at: string;
  /**
   * Sha256
   */
  sha256: string;
  /**
   * Field Count
   */
  field_count: number;
  /**
   * May Delete
   *
   * May this person delete it? Always true without sign-in.
   */
  may_delete: boolean;
  /**
   * Uploaded By
   *
   * The uploader's name, if the app knows it.
   */
  uploaded_by: string | null;
};

/**
 * TextField
 */
export type TextField = {
  /**
   * Id
   */
  id: string;
  /**
   * Label
   */
  label: string;
  /**
   * Occurrences
   */
  occurrences: number;
  /**
   * Type
   */
  type: 'text';
  /**
   * Start
   *
   * The text that the template's control holds, or empty.
   */
  start: string;
};

export type HealthData = {
  body?: never;
  path?: never;
  query?: never;
  url: '/api/health';
};

export type HealthResponses = {
  /**
   * Successful Response
   */
  200: HealthResponse;
};

export type HealthResponse2 = HealthResponses[keyof HealthResponses];

export type ListTemplatesData = {
  body?: never;
  headers?: {
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
  };
  path?: never;
  query?: never;
  url: '/api/templates';
};

export type ListTemplatesErrors = {
  /**
   * Sign-in is on, and nobody is signed in or the session has ended.
   */
  401: ErrorResponse;
  /**
   * The request came from another website or host. Also returned with account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
  /**
   * The template store is unavailable.
   */
  503: ErrorResponse;
};

export type ListTemplatesError = ListTemplatesErrors[keyof ListTemplatesErrors];

export type ListTemplatesResponses = {
  /**
   * Successful Response
   */
  200: TemplateList;
};

export type ListTemplatesResponse =
  ListTemplatesResponses[keyof ListTemplatesResponses];

export type UploadTemplateData = {
  body: Blob | File;
  headers?: {
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
  };
  path?: never;
  query: {
    /**
     * Filename
     */
    filename: string;
  };
  url: '/api/templates';
};

export type UploadTemplateErrors = {
  /**
   * Sign-in is on, and nobody is signed in or the session has ended.
   */
  401: ErrorResponse;
  /**
   * The request came from another website or host. Also returned with account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
  /**
   * The file is over 10 MB.
   */
  413: ErrorResponse;
  /**
   * The content type is not a Word document type.
   */
  415: ErrorResponse;
  /**
   * The request or document was rejected.
   */
  422: ErrorResponse;
  /**
   * The template store is unavailable, too many files are being checked, or the library or its disk is full.
   */
  503: ErrorResponse;
};

export type UploadTemplateError =
  UploadTemplateErrors[keyof UploadTemplateErrors];

export type UploadTemplateResponses = {
  /**
   * The file is already stored, in the gallery or in the recycle bin
   */
  200: StoredTemplate;
  /**
   * Successful Response
   */
  201: Template;
};

export type UploadTemplateResponse =
  UploadTemplateResponses[keyof UploadTemplateResponses];

export type DeleteTemplateData = {
  body?: never;
  headers?: {
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
  };
  path: {
    /**
     * Template Id
     */
    template_id: string;
  };
  query?: never;
  url: '/api/templates/{template_id}';
};

export type DeleteTemplateErrors = {
  /**
   * Sign-in is on, and nobody is signed in or the session has ended.
   */
  401: ErrorResponse;
  /**
   * The request came from another website or host, or this person may not delete the template. Also returned with account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
  /**
   * No template has this ID.
   */
  404: ErrorResponse;
  /**
   * The request is invalid.
   */
  422: ErrorResponse;
  /**
   * The template store is unavailable.
   */
  503: ErrorResponse;
};

export type DeleteTemplateError =
  DeleteTemplateErrors[keyof DeleteTemplateErrors];

export type DeleteTemplateResponses = {
  /**
   * Successful Response
   */
  204: void;
};

export type DeleteTemplateResponse =
  DeleteTemplateResponses[keyof DeleteTemplateResponses];

export type GetTemplateData = {
  body?: never;
  headers?: {
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
  };
  path: {
    /**
     * Template Id
     */
    template_id: string;
  };
  query?: never;
  url: '/api/templates/{template_id}';
};

export type GetTemplateErrors = {
  /**
   * Sign-in is on, and nobody is signed in or the session has ended.
   */
  401: ErrorResponse;
  /**
   * The request came from another website or host. Also returned with account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
  /**
   * No template has this ID, or it is in the recycle bin.
   */
  404: ErrorResponse;
  /**
   * The request is invalid.
   */
  422: ErrorResponse;
  /**
   * The template store is unavailable.
   */
  503: ErrorResponse;
};

export type GetTemplateError = GetTemplateErrors[keyof GetTemplateErrors];

export type GetTemplateResponses = {
  /**
   * Successful Response
   */
  200: Template;
};

export type GetTemplateResponse =
  GetTemplateResponses[keyof GetTemplateResponses];

export type GetPreviewData = {
  body?: never;
  headers: {
    'X-Preview': '1';
    /**
     * Check the quoted strong ETag from this attempt without transferring
     * the file. Send once without Range or If-Range. Recheck access and
     * readiness before comparing. A check never returns file bytes.
     */
    'X-Preview-Check'?: string;
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
    /**
     * Request one byte range under RFC 9110 section 14. Use bytes=start-end,
     * bytes=start- or bytes=-count. Positions start at zero and include both
     * ends. Clip the end or suffix to the PDF length. Ignore malformed,
     * repeated, multiple or unsupported ranges and return the full PDF.
     */
    Range?: string;
    /**
     * Supply the exact strong ETag from this attempt. Ignore If-Range without
     * Range. If supplied without a single strong match, including a date or
     * weak tag, ignore Range and return the full current PDF after access checks.
     */
    'If-Range'?: string;
  };
  path: {
    /**
     * Template Id
     */
    template_id: string;
  };
  query?: never;
  url: '/api/templates/{template_id}/preview';
};

export type GetPreviewErrors = {
  /**
   * Sign-in is on, and nobody is signed in or the session has ended.
   */
  401: ErrorResponse;
  /**
   * request_not_allowed for a refused host or browser source. account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
  /**
   * No template has this ID, or it is in the recycle bin.
   */
  404: ErrorResponse;
  /**
   * preview_pending while preparation is queued or running. Otherwise preview_unavailable if this file is missing, stale, damaged or failed preparation, or if X-Preview-Check no longer matches.
   */
  409: ErrorResponse;
  /**
   * invalid_request for a valid single range starting at or beyond the PDF length or a zero suffix. Content-Range gives the full length.
   */
  416: ErrorResponse;
  /**
   * invalid_request for an invalid template ID, any query or body, a malformed or repeated X-Preview-Check, a check combined with Range or If-Range, or a missing, repeated or invalid X-Preview header.
   */
  422: ErrorResponse;
  /**
   * storage_unavailable if the store is unavailable, or server_busy. With sign-in on, server_busy applies when this person, across all their sessions, or the installation already has its configured number of stored previews, thumbnails and display checks in progress, by default 5 for a person and 20 for the installation. With sign-in on, the message says whether it is this person's own limit and nothing about other people. A display check can then get it too. With sign-in off, it applies when no transfer slot is free.
   */
  503: ErrorResponse;
};

export type GetPreviewError = GetPreviewErrors[keyof GetPreviewErrors];

export type GetPreviewResponses = {
  /**
   * The full PDF when Range is absent or ignored. Content-Length counts all bytes.
   */
  200: Blob | File;
  /**
   * X-Preview-Check matches the current file and access. No body.
   */
  204: void;
  /**
   * One satisfiable byte range. Content-Length counts only the returned bytes.
   */
  206: Blob | File;
};

export type GetPreviewResponse = GetPreviewResponses[keyof GetPreviewResponses];

export type GetThumbnailData = {
  body?: never;
  headers: {
    'X-Thumbnail': '1';
    /**
     * Check the quoted strong ETag from this attempt without transferring
     * the file. Send once without Range or If-Range. Recheck access and
     * readiness before comparing. A check never returns file bytes.
     */
    'X-Preview-Check'?: string;
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
  };
  path: {
    /**
     * Template Id
     */
    template_id: string;
  };
  query?: never;
  url: '/api/templates/{template_id}/thumbnail';
};

export type GetThumbnailErrors = {
  /**
   * Sign-in is on, and nobody is signed in or the session has ended.
   */
  401: ErrorResponse;
  /**
   * request_not_allowed for a refused host or browser source. account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
  /**
   * No template has this ID, or it is in the recycle bin.
   */
  404: ErrorResponse;
  /**
   * preview_pending while preparation is queued or running. Otherwise preview_unavailable if this file is missing, stale, damaged or failed preparation, or if X-Preview-Check no longer matches. A failed thumbnail leaves a ready PDF readable.
   */
  409: ErrorResponse;
  /**
   * invalid_request for an invalid template ID, any query or body, a malformed or repeated X-Preview-Check, a check combined with Range or If-Range, or a missing, repeated or invalid X-Thumbnail header.
   */
  422: ErrorResponse;
  /**
   * storage_unavailable if the store is unavailable, or server_busy. With sign-in on, server_busy applies when this person, across all their sessions, or the installation already has its configured number of stored previews, thumbnails and display checks in progress, by default 5 for a person and 20 for the installation. With sign-in on, the message says whether it is this person's own limit and nothing about other people. A display check can then get it too. With sign-in off, it applies when no transfer slot is free.
   */
  503: ErrorResponse;
};

export type GetThumbnailError = GetThumbnailErrors[keyof GetThumbnailErrors];

export type GetThumbnailResponses = {
  /**
   * A PNG of at most 512 by 512 pixels and 128 KiB.
   */
  200: Blob | File;
  /**
   * X-Preview-Check matches the current file and access. No body.
   */
  204: void;
};

export type GetThumbnailResponse =
  GetThumbnailResponses[keyof GetThumbnailResponses];

export type CreateDocumentData = {
  body: DocumentRequest;
  headers?: {
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
  };
  path: {
    /**
     * Template Id
     */
    template_id: string;
  };
  query?: never;
  url: '/api/templates/{template_id}/documents';
};

export type CreateDocumentErrors = {
  /**
   * Sign-in is on, and nobody is signed in or the session has ended.
   */
  401: ErrorResponse;
  /**
   * The request came from another website or host. Also returned with account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
  /**
   * No template has this ID, or it is in the recycle bin.
   */
  404: ErrorResponse;
  /**
   * The answers are too large.
   */
  413: ErrorResponse;
  /**
   * invalid_request for a missing or invalid format. The request or an answer can also be rejected. Only PDF can return conversion_failed. With sign-in on, a body that does not match the request schema (invalid_request), such as one with a missing or invalid format, takes no download place. It gets this answer even when no download place is free or no template has the ID.
   */
  422: ErrorResponse;
  /**
   * The file of the template is missing or damaged.
   */
  500: ErrorResponse;
  /**
   * The template store is unavailable, too many documents are being made, documents cannot be filled just now, or, for PDF only, no converter is connected (converter_unavailable). With sign-in on, server_busy also applies at either transfer limit, when this person, across all their sessions, or the installation already has its configured number of downloads in progress, by default 5 for a person and 20 for the installation. Both formats count, from admission through transfer. The message says which limit applies and nothing about other people.
   */
  503: ErrorResponse;
};

export type CreateDocumentError =
  CreateDocumentErrors[keyof CreateDocumentErrors];

export type CreateDocumentResponses = {
  /**
   * With sign-in off, the finished file. word returns a Word document
   * (.docx) with Content-Type
   * application/vnd.openxmlformats-officedocument.wordprocessingml.document.
   * pdf returns a PDF (.pdf) with Content-Type application/pdf.
   *
   * With sign-in on, either format returns an ASCII text/plain stream
   * and no file bytes. After generation the server immediately flushes
   * `ready <id>\n` with a fresh random lowercase UUIDv4 independent of
   * identity. Keep the POST open and navigate an iframe to
   * /api/downloads/{request_id} using that ID within 15 seconds of
   * readiness. The file claimed there has the requested format. The
   * final line is `released\n` on claim. It is `expired\n` if the 15
   * seconds pass or the session ends first and the client is still
   * connected. Each \n is one LF. Release confirms authorization
   * only. The browser can still block or cancel the save. Disconnect,
   * cancellation, logout, restart or failure ends any pending claim.
   * Never redirect, compress, buffer or cache this stream.
   */
  200: Blob | File;
};

export type CreateDocumentResponse =
  CreateDocumentResponses[keyof CreateDocumentResponses];

export type GetAttachmentData = {
  body?: never;
  headers: {
    'Sec-Fetch-Site': 'same-origin';
    'Sec-Fetch-Mode': 'navigate';
    'Sec-Fetch-Dest': 'iframe';
    /**
     * Must match the configured public origin when present.
     */
    Origin?: string;
  };
  path: {
    /**
     * Request Id
     */
    request_id: string;
  };
  query?: never;
  url: '/api/downloads/{request_id}';
};

export type GetAttachmentErrors = {
  /**
   * login_required when there is no single live session cookie.
   */
  401: ErrorResponse;
  /**
   * request_not_allowed for a refused host, origin or navigation.
   */
  403: ErrorResponse;
  /**
   * If sign-in is off or the ID is invalid, unknown, foreign, expired or used, return attachment_unavailable with the message "This download is unavailable."
   */
  404: ErrorResponse;
};

export type GetAttachmentError = GetAttachmentErrors[keyof GetAttachmentErrors];

export type GetAttachmentResponses = {
  /**
   * The claimed file in the format requested by the POST. Sending the whole file may take 5 minutes in total, and one blocked piece 60 seconds. Past either limit the response stays incomplete and the download place is freed.
   */
  200: Blob | File;
};

export type GetAttachmentResponse =
  GetAttachmentResponses[keyof GetAttachmentResponses];

export type ListRecycleBinData = {
  body?: never;
  headers?: {
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
  };
  path?: never;
  query?: never;
  url: '/api/recycle-bin';
};

export type ListRecycleBinErrors = {
  /**
   * Sign-in is on, and nobody is signed in or the session has ended.
   */
  401: ErrorResponse;
  /**
   * The request came from another website or host. Also returned with account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
  /**
   * The template store is unavailable.
   */
  503: ErrorResponse;
};

export type ListRecycleBinError =
  ListRecycleBinErrors[keyof ListRecycleBinErrors];

export type ListRecycleBinResponses = {
  /**
   * Successful Response
   */
  200: RecycleBin;
};

export type ListRecycleBinResponse =
  ListRecycleBinResponses[keyof ListRecycleBinResponses];

export type DeleteForGoodData = {
  body?: never;
  headers?: {
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
  };
  path: {
    /**
     * Template Id
     */
    template_id: string;
  };
  query?: never;
  url: '/api/recycle-bin/{template_id}';
};

export type DeleteForGoodErrors = {
  /**
   * Sign-in is on, and nobody is signed in or the session has ended.
   */
  401: ErrorResponse;
  /**
   * The request came from another website or host, or this person may not delete the template. Also returned with account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
  /**
   * The recycle bin has no template with this ID.
   */
  404: ErrorResponse;
  /**
   * The request is invalid.
   */
  422: ErrorResponse;
  /**
   * The template store is unavailable, or the disk is full.
   */
  503: ErrorResponse;
};

export type DeleteForGoodError = DeleteForGoodErrors[keyof DeleteForGoodErrors];

export type DeleteForGoodResponses = {
  /**
   * Successful Response
   */
  204: void;
};

export type DeleteForGoodResponse =
  DeleteForGoodResponses[keyof DeleteForGoodResponses];

export type RestoreTemplateData = {
  body?: never;
  headers?: {
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
  };
  path: {
    /**
     * Template Id
     */
    template_id: string;
  };
  query?: never;
  url: '/api/recycle-bin/{template_id}/restore';
};

export type RestoreTemplateErrors = {
  /**
   * Sign-in is on, and nobody is signed in or the session has ended.
   */
  401: ErrorResponse;
  /**
   * The request came from another website or host. Also returned with account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
  /**
   * No template has this ID.
   */
  404: ErrorResponse;
  /**
   * The request is invalid.
   */
  422: ErrorResponse;
  /**
   * The template store is unavailable, or the disk is full.
   */
  503: ErrorResponse;
};

export type RestoreTemplateError =
  RestoreTemplateErrors[keyof RestoreTemplateErrors];

export type RestoreTemplateResponses = {
  /**
   * Successful Response
   */
  200: Template;
};

export type RestoreTemplateResponse =
  RestoreTemplateResponses[keyof RestoreTemplateResponses];

export type GetSessionApiSessionGetData = {
  body?: never;
  path?: never;
  query?: never;
  url: '/api/session';
};

export type GetSessionApiSessionGetErrors = {
  /**
   * The request came from another host.
   */
  403: ErrorResponse;
};

export type GetSessionApiSessionGetError =
  GetSessionApiSessionGetErrors[keyof GetSessionApiSessionGetErrors];

export type GetSessionApiSessionGetResponses = {
  /**
   * Successful Response
   */
  200: Session;
};

export type GetSessionApiSessionGetResponse =
  GetSessionApiSessionGetResponses[keyof GetSessionApiSessionGetResponses];

export type StartSignInApiSessionLoginGetData = {
  body?: never;
  path?: never;
  query?: {
    /**
     * How to sign in, as chosen on the page at `/sign-in`. `microsoft` is a Microsoft account and `local` is an account made for the app. It is a preference and gives no access.
     */
    method?: 'microsoft' | 'local';
  };
  url: '/api/session/login';
};

export type StartSignInApiSessionLoginGetErrors = {
  /**
   * The request came from another host.
   */
  403: ErrorResponse;
};

export type StartSignInApiSessionLoginGetError =
  StartSignInApiSessionLoginGetErrors[keyof StartSignInApiSessionLoginGetErrors];

export type FinishSignInApiSessionCallbackGetData = {
  body?: never;
  path?: never;
  query?: never;
  url: '/api/session/callback';
};

export type FinishSignInApiSessionCallbackGetErrors = {
  /**
   * The request came from another host.
   */
  403: ErrorResponse;
};

export type FinishSignInApiSessionCallbackGetError =
  FinishSignInApiSessionCallbackGetErrors[keyof FinishSignInApiSessionCallbackGetErrors];

export type SignOutApiSessionLogoutPostData = {
  body?: never;
  headers?: {
    /**
     * Required with a live sign-in. Use the account_tag that the page opened the work with.
     */
    'X-Document-Account'?: string;
  };
  path?: never;
  query?: never;
  url: '/api/session/logout';
};

export type SignOutApiSessionLogoutPostErrors = {
  /**
   * The request came from another website or host. Also returned with account_changed when a live session needs an account header and it is missing, repeated, malformed or different.
   */
  403: ErrorResponse;
};

export type SignOutApiSessionLogoutPostError =
  SignOutApiSessionLogoutPostErrors[keyof SignOutApiSessionLogoutPostErrors];

export type SignOutApiSessionLogoutPostResponses = {
  /**
   * Successful Response
   */
  204: void;
};

export type SignOutApiSessionLogoutPostResponse =
  SignOutApiSessionLogoutPostResponses[keyof SignOutApiSessionLogoutPostResponses];

export type EndSessionsApiSessionBackchannelLogoutPostData = {
  body: {
    /**
     * Logout Token
     */
    logout_token: string;
  };
  path?: never;
  query?: never;
  url: '/api/session/backchannel-logout';
};

export type EndSessionsApiSessionBackchannelLogoutPostErrors = {
  /**
   * The token is missing, invalid or was used before.
   */
  400: ErrorResponse;
  /**
   * The request came from another host.
   */
  403: ErrorResponse;
  /**
   * The request is over 16 KB.
   */
  413: ErrorResponse;
};

export type EndSessionsApiSessionBackchannelLogoutPostError =
  EndSessionsApiSessionBackchannelLogoutPostErrors[keyof EndSessionsApiSessionBackchannelLogoutPostErrors];

export type EndSessionsApiSessionBackchannelLogoutPostResponses = {
  /**
   * The sessions have ended, or there were none.
   */
  200: unknown;
};
