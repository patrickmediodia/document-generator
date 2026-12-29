/* The answers that a fake API gives in tests. */
import {vTemplate} from '@/api/valibot.gen';

interface Summary {
  id: string;
  name: string;
  may_delete: boolean;
  uploaded_by: string | null;
  uploaded_at: string;
  sha256: string;
  field_count: number;
}

/** 64 hex characters that differ from one name to the next. */
export function hashOf(name: string): string {
  const codes = Array.from(name, (letter) => letter.charCodeAt(0).toString(16));
  return codes.join('').padEnd(64, '0').slice(0, 64);
}

/** A UUID that differs from one name to the next, also if they start alike. */
export function idOf(name: string): string {
  const hash = Array.from(name).reduce(
    (sum, letter) => (sum * 31 + letter.charCodeAt(0)) % 2 ** 48,
    0,
  );
  return `00000000-0000-4000-8000-${hash.toString(16).padStart(12, '0')}`;
}

export function summary(name: string, fieldCount = 2): Summary {
  return {
    id: idOf(name),
    name,
    may_delete: true,
    uploaded_by: null,
    uploaded_at: '2026-12-20T12:00:00Z',
    sha256: hashOf(name),
    field_count: fieldCount,
  };
}

export function listOf(...templates: Summary[]): Response {
  return Response.json({templates});
}

export function refusal(
  status: number,
  message: string,
  code = 'some_code',
): Response {
  return Response.json({code, message}, {status});
}

/** A notice about an item left out, or one with a code of its own. */
type SentNotice = string | {code: string; message: string};

function toNotice(notice: SentNotice) {
  return typeof notice === 'string'
    ? {code: 'locked_content', message: notice}
    : notice;
}

function templateBody(
  {name, uploaded_at: uploadedAt, sha256, field_count: fieldCount}: Summary,
  notices: SentNotice[],
) {
  return {
    id: idOf(name),
    name,
    may_delete: true,
    uploaded_by: null,
    uploaded_at: uploadedAt,
    sha256,
    fields: Array.from({length: fieldCount}, (_, number) => ({
      id: `name:${number}`,
      label: `Field ${number}`,
      occurrences: 1,
      type: 'text',
      start: '',
    })),
    notices: notices.map(toNotice),
  };
}

/** One template as the API sends it, with the status that it comes with. */
export function templateAnswer(
  status: 200 | 201,
  template: Summary,
  notices: SentNotice[] = [],
): Response {
  return Response.json(templateBody(template, notices), {status});
}

/** The answer to an upload of a file whose template is in the recycle bin. */
export function binnedAnswer(
  template: Summary,
  deletedAt: string,
  sameName: Summary | null = null,
): Response {
  const same = sameName && {id: sameName.id, name: sameName.name};
  const deletion = {deleted_at: deletedAt, same_name: same};
  return Response.json({...templateBody(template, []), ...deletion});
}

export function createdTemplate(
  name: string,
  fieldCount: number,
  notices: SentNotice[] = [],
): Response {
  return templateAnswer(201, summary(name, fieldCount), notices);
}

/** A request that no answer arrives for. It ends only when it is aborted. */
export async function noAnswer(): Promise<Response> {
  return new Promise(() => {
    // The server never answers.
  });
}

export function firstAnswerOnly(list: () => Response): () => Promise<Response> {
  let isAsked = false;
  return async () => {
    if (isAsked) {
      return noAnswer();
    }
    isAsked = true;
    return list();
  };
}

export async function summaryIn(answer: Response): Promise<Summary> {
  const checked = await vTemplate['~standard'].validate(
    await answer.clone().json(),
  );
  if (checked.issues) {
    throw new Error('The answer carries no template.');
  }
  const {id, name, fields, sha256, uploaded_at: uploadedAt} = checked.value;
  return {
    id,
    name,
    sha256,
    may_delete: true,
    uploaded_by: null,
    uploaded_at: uploadedAt,
    field_count: fields.length,
  };
}

interface Later {
  answer: Promise<Response>;
  send: (response: Response) => void;
}

/** An answer that arrives when the test sends it. */
export function later(): Later {
  let send: (answer: Response) => void = () => undefined;
  const answer = new Promise<Response>((resolve) => {
    send = resolve;
  });
  return {answer, send: (response: Response) => send(response)};
}

/** The answer to a restore: the template as it is in the gallery again. */
export function restoredAnswer(template: Summary): Response {
  return Response.json({...templateBody(template, []), id: template.id});
}

export function noContent(): Response {
  return new Response(null, {status: 204});
}
