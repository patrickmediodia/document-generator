/* Turns the API's checked answers about templates into what the page shows. */
import type {
  NoticeCode,
  StoredTemplate,
  Template,
  TemplateName,
  TemplateSummary as ApiSummary,
} from '@/api/types.gen';

export type TemplateSummary = ApiSummary;

/** The notices about something that was taken in but may need a change. */
const toCheckCodes: ReadonlySet<string> = new Set<NoticeCode>([
  'differing_checkboxes',
  'differing_titles',
  'starts_empty',
]);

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

export function readTemplate({
  id,
  name,
  uploaded_at: uploadedAt,
  sha256,
  may_delete: mayDelete,
  uploaded_by: uploadedBy,
  fields,
  notices,
}: Template): TemplateDetails {
  return {
    summary: {
      id,
      name,
      uploaded_at: uploadedAt,
      sha256,
      may_delete: mayDelete,
      uploaded_by: uploadedBy,
      field_count: fields.length,
    },
    notices: notices.map(({code, message}) => ({
      message,
      isToCheck: toCheckCodes.has(code),
    })),
  };
}

export function readUploadedTemplate(
  answer: StoredTemplate,
  wasStored: boolean,
): UploadedTemplate {
  // Missing or null for a template in the gallery.
  const deletedAt = answer.deleted_at ?? undefined;
  const sameName = answer.same_name ?? undefined;
  return {
    ...readTemplate(answer),
    wasStored,
    ...(deletedAt !== undefined && {deletedAt}),
    ...(sameName && {sameName}),
  };
}
