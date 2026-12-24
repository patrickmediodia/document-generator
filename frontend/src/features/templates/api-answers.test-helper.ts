/* The answers that a fake API gives in tests. */
interface Summary {
  id: string;
  name: string;
  uploaded_at: string;
  field_count: number;
}

export function summary(name: string, fieldCount = 2): Summary {
  return {
    id: `id of ${name}`,
    name,
    uploaded_at: '2026-12-20T12:00:00Z',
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

export function createdTemplate(
  name: string,
  fieldCount: number,
  notices: string[] = [],
): Response {
  const {id, uploaded_at: uploadedAt} = summary(name);
  return Response.json(
    {
      id,
      name,
      uploaded_at: uploadedAt,
      fields: Array.from({length: fieldCount}, () => ({})),
      notices: notices.map((message) => ({message})),
    },
    {status: 201},
  );
}

/** A request that no answer arrives for. It ends when it is aborted. */
export async function noAnswer(init: RequestInit): Promise<Response> {
  return new Promise((_resolve, reject) => {
    init.signal?.addEventListener('abort', () =>
      reject(new DOMException('Aborted', 'AbortError')),
    );
  });
}
