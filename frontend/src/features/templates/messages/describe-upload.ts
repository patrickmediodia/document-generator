/* Describes an upload and the choices it leaves. */
import {deletedForGoodWords} from '@/lib/template-words';
import {isolated} from '@/lib/isolate-name';
import type {Failure} from '@/lib/api-failure';
import type {TemplateName} from '@/api/types.gen';

import {formatDate} from '../format-date';
import {shortFingerprint} from '../short-fingerprint';
import type {Notice, UploadedTemplate} from '../template-answers';
import type {Upload} from '../templates-api';
import type {GalleryMessage} from './gallery-message';

function listsOf(notices: Notice[]) {
  const check: string[] = [];
  const left: string[] = [];
  for (const {message, isToCheck} of notices) {
    (isToCheck ? check : left).push(message);
  }
  return [
    {title: 'Please check:', items: check},
    {title: 'These items were left as they are:', items: left},
  ].filter(({items}) => items.length > 0);
}

function uploadedTitle(name: string, count: number) {
  const items = count === 1 ? 'item' : 'items';
  const extra = count > 0 ? `, with ${count} ${items} to check` : '';
  return `${name} uploaded${extra}.`;
}

function stored(
  upload: Upload,
  {summary, notices, wasStored, deletedAt, sameName}: UploadedTemplate,
  afterNoAnswer: boolean,
): GalleryMessage {
  const {name: raw, id, field_count: count} = summary;
  const name = isolated(raw);
  const file = isolated(upload.file.name);
  const fields = `${count} ${count === 1 ? 'field' : 'fields'} found.`;
  const base = {about: 'upload', lists: listsOf(notices)} as const;
  const info = notices.length > 0 ? 'warning' : 'info';
  const success = notices.length > 0 ? 'warning' : 'success';
  if (deletedAt !== undefined) {
    const deleted = `It is called "${name}" and was deleted on ${formatDate(deletedAt)}.`;
    const restore = {kind: 'restore', template: summary} as const;
    return sameName
      ? {
          ...base,
          binnedId: id,
          card: sameName.id,
          intent: 'warning',
          title: 'This file is in the recycle bin.',
          text: `Nothing was added. ${deleted} Another template is called "${isolated(sameName.name)}" now, and may have replaced it.`,
          actions: [
            {
              label: 'Show current',
              does: {kind: 'show', template: sameName, upload},
            },
            {label: 'Restore old', does: restore},
          ],
        }
      : {
          ...base,
          binnedId: id,
          intent: info,
          title: 'This template is in the recycle bin.',
          text: `${deleted} Your file "${file}" is exactly the same, so nothing was added.`,
          actions: [{label: 'Restore', does: restore}],
        };
  }
  if (!wasStored) {
    return {
      ...base,
      intent: success,
      title: uploadedTitle(name, notices.length),
      text: fields,
    };
  }
  return afterNoAnswer
    ? {
        ...base,
        card: id,
        intent: success,
        title: 'Your file is in the library.',
        text: `It is called "${name}". ${fields}`,
      }
    : {
        ...base,
        card: id,
        intent: info,
        title: 'This template is already here.',
        text: `It is called "${name}" and was uploaded on ${formatDate(summary.uploaded_at)}. Your file "${file}" has the same fingerprint, ${shortFingerprint(summary.sha256)}, so nothing was added.`,
        actions: [
          {
            label: 'Show template',
            does: {kind: 'show', template: summary, upload},
          },
        ],
      };
}

export function missingTemplate(
  {id, name}: TemplateName,
  upload: Upload,
  inBin: boolean,
): GalleryMessage {
  const base = {about: 'upload', intent: 'info'} as const;
  return inBin
    ? {
        ...base,
        binnedId: id,
        title: `"${isolated(name)}" has just been moved to the recycle bin.`,
      }
    : {
        ...base,
        title: deletedForGoodWords(name).title,
        text: 'You can upload your file again.',
        actions: [
          {
            label: 'Upload again',
            does: {kind: 'upload', upload, unanswered: false},
          },
        ],
      };
}

export function refusedFile(
  what: string,
  text: string,
  label = 'Choose another file',
): GalleryMessage {
  return {
    about: 'upload',
    intent: 'error',
    title: `Couldn't upload ${what}.`,
    text,
    actions: [{label, does: {kind: 'choose'}}],
  };
}

const fileStatuses = new Set([413, 415, 422]);
export function describeUpload(
  upload: Upload,
  result:
    | {kind: 'ok'; data: UploadedTemplate}
    | Exclude<Failure, {kind: 'cancelled'}>,
  afterNoAnswer: boolean,
): GalleryMessage {
  if (result.kind === 'ok') {
    return stored(upload, result.data, afterNoAnswer);
  }
  const name = isolated(upload.file.name);
  const refused = result.kind === 'refused';
  if (refused && fileStatuses.has(result.status)) {
    return refusedFile(name, result.message);
  }
  return {
    about: 'upload',
    intent: 'error',
    title: refused
      ? `Couldn't upload ${name}.`
      : `Couldn't confirm the upload of ${name}.`,
    text: refused
      ? result.message
      : 'The template may have been saved. You can try again: the same file is never stored twice.',
    actions: [
      {
        label: 'Try again',
        does: {kind: 'upload', upload, unanswered: !refused || afterNoAnswer},
      },
    ],
  };
}
