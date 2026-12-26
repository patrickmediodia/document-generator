/* The button that chooses a Word file to upload. */
import {Button, useMergedRefs} from '@fluentui/react-components';
import {ArrowUploadRegular} from '@fluentui/react-icons';
import type {ReactElement, Ref} from 'react';

interface UploadButtonProps {
  ref: Ref<HTMLButtonElement>;
  /** The hidden file input, so that other controls can open the picker. */
  inputRef: Ref<HTMLInputElement>;
  disabled: boolean;
  /** Keeps the button focusable, but it does nothing. */
  busy: boolean;
  onOpen: () => void;
  onChoose: (files: File[]) => void;
}

export function UploadButton({
  ref,
  inputRef,
  disabled,
  busy,
  onOpen,
  onChoose,
}: UploadButtonProps): ReactElement {
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const buttonRef = useMergedRefs(ref);

  return (
    <>
      <Button
        ref={buttonRef}
        appearance="primary"
        icon={<ArrowUploadRegular />}
        disabled={disabled}
        disabledFocusable={busy}
        onClick={onOpen}
      >
        Upload
      </Button>
      <input
        ref={inputRef}
        type="file"
        hidden
        accept=".docx,.dotx"
        aria-label="Word file"
        onChange={(event) => {
          onChoose([...(event.target.files ?? [])]);
          // Lets the same file be chosen again.
          event.target.value = '';
        }}
      />
    </>
  );
}
