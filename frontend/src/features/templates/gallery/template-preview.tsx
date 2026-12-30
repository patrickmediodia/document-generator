/* Keeps a failed preview from interrupting access to the form. */
import {Button, Spinner, makeStyles, tokens} from '@fluentui/react-components';
import {Component, useEffect, useState} from 'react';
import type {ReactElement} from 'react';

import {createPdf} from '@/api/sdk.gen';
import {PdfViewer} from '@/components/pdf-viewer/pdf-viewer';
import {documentFile} from '@/lib/document-file';

const useStyles = makeStyles({
  waiting: {gridArea: '1 / 1'},
  drawing: {gridArea: '1 / 1', visibility: 'hidden'},
  ready: {gridArea: '1 / 1'},
  failure: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    gap: tokens.spacingVerticalM,
    padding: tokens.spacingHorizontalS,
    textAlign: 'center',
  },
});

async function blankPdf(id: string, signal: AbortSignal) {
  // Strict Mode can unmount the dialog before the first request starts.
  await Promise.resolve();
  signal.throwIfAborted();
  const file = await documentFile(
    createPdf,
    {id, format: 'pdf', answers: {}},
    signal,
  );
  const bytes = new Uint8Array(await file.arrayBuffer());
  if (new TextDecoder().decode(bytes.subarray(0, 5)) !== '%PDF-') {
    throw new Error('Invalid PDF signature');
  }
  return bytes;
}

function PreviewPages({
  templateId,
  onFailure,
}: {
  templateId: string;
  onFailure: () => void;
}) {
  const styles = useStyles();
  const [bytes, setBytes] = useState<Uint8Array>();
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const {signal} = controller;
    void blankPdf(templateId, signal).then(
      (pdf) => {
        if (!signal.aborted) {
          setBytes(pdf);
        }
      },
      () => {
        if (!signal.aborted) {
          onFailure();
        }
      },
    );
    return () => controller.abort();
  }, [templateId, onFailure]);

  return (
    <>
      {!ready && (
        <Spinner className={styles.waiting} label="Making the preview…" />
      )}
      {bytes && (
        <div className={ready ? styles.ready : styles.drawing}>
          <PdfViewer
            bytes={bytes}
            onReady={() => setReady(true)}
            onFailure={onFailure}
          />
        </div>
      )}
    </>
  );
}

function PreviewFailure({onRetry}: {onRetry: () => void}) {
  const styles = useStyles();
  return (
    <div className={styles.failure}>
      <div role="alert">Preview unavailable. You can still open the form.</div>
      <Button onClick={onRetry}>Try again</Button>
    </div>
  );
}

interface Props {
  templateId: string;
  onRetry: () => void;
}

export class TemplatePreview extends Component<Props, {failed: boolean}> {
  override state = {failed: false};

  static getDerivedStateFromError(): {failed: boolean} {
    return {failed: true};
  }

  override render(): ReactElement {
    return this.state.failed ? (
      <PreviewFailure onRetry={this.props.onRetry} />
    ) : (
      <PreviewPages templateId={this.props.templateId} onFailure={this.fail} />
    );
  }

  private readonly fail = () => {
    this.setState({failed: true});
  };
}
