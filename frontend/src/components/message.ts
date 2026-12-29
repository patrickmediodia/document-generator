/* Describes a message and keeps the latest one for its page. */
import {useCallback, useMemo, useState} from 'react';

type MessageLink =
  {to: '/'} | {to: '/templates/$templateId'; params: {templateId: string}};
type MessageAction<Action> = {label: string; isPrimary?: boolean} & (
  {does: Action} | {link: MessageLink}
);

export interface Message<Action = never> {
  intent: 'info' | 'success' | 'warning' | 'error';
  title: string;
  text?: string;
  lists?: {title: string; items: string[]}[];
  actions?: MessageAction<Action>[];
}

export interface LatestMessage<Value> {
  id: number;
  message: Value | undefined;
  show: (message: Value) => void;
  replace: (id: number, message: Value) => void;
  clear: (which?: (message: Value) => boolean) => void;
}

export function useLatestMessage<Value>(initial?: Value): LatestMessage<Value> {
  const [state, setState] = useState({id: 0, message: initial});
  const clear = useCallback(
    (which?: (message: Value) => boolean) =>
      setState((last) =>
        which && (last.message === undefined || !which(last.message))
          ? last
          : {id: last.id, message: undefined},
      ),
    [],
  );
  return useMemo(
    () => ({
      ...state,
      show: (message: Value) => setState(({id}) => ({id: id + 1, message})),
      replace: (id: number, message: Value) =>
        setState((last) =>
          last.id === id && last.message !== undefined
            ? {id: id + 1, message}
            : last,
        ),
      clear,
    }),
    [state, clear],
  );
}
