/* Keeps a failed preview from interrupting access to the form. */
import {Button, Spinner, makeStyles, tokens} from '@fluentui/react-components';
import {Component, useLayoutEffect, useState} from 'react';
import type {ReactElement} from 'react';

import {PdfViewer} from '@/components/pdf-viewer/pdf-viewer';
import {TransportFailure} from '@/lib/api-config';
import {isBusy} from '@/lib/api-failure';
import {previewPdf} from './preview-pdf';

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

function PreviewPages({
  templateId,
  onDismiss,
  onFailure,
}: {
  templateId: string;
  onDismiss: () => void;
  onFailure: () => void;
}) {
  const styles = useStyles();
  const [file, setFile] = useState<Awaited<ReturnType<typeof previewPdf>>>();
  const [ready, setReady] = useState(false);
  useLayoutEffect(() => {
    const controller = new AbortController();
    const {signal} = controller;
    void previewPdf(templateId, signal).then(
      (pdf) => {
        if (!signal.aborted) {
          setFile(pdf);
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
        <Spinner className={styles.waiting} label="Loading the preview…" />
      )}
      {file && (
        <div inert={!ready} className={ready ? styles.ready : styles.drawing}>
          <PdfViewer
            bytes={file.bytes}
            onReady={() => {
              void file.check().then(
                () => {
                  if (!file.signal.aborted) {
                    setReady(true);
                  }
                },
                (error: unknown) => {
                  if (file.signal.aborted) {
                    return;
                  }
                  if (error instanceof TransportFailure || isBusy(error)) {
                    onFailure();
                  } else {
                    onDismiss();
                  }
                },
              );
            }}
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
  onDismiss: () => void;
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
      <PreviewPages
        onDismiss={this.props.onDismiss}
        templateId={this.props.templateId}
        onFailure={this.fail}
      />
    );
  }

  private readonly fail = () => {
    this.setState({failed: true});
  };
}
