/* Introduces the app and sends the person to the provider in a separate tab. */
import {
  Button,
  makeStyles,
  mergeClasses,
  Subtitle1,
  Title2,
  tokens,
} from '@fluentui/react-components';
import {
  ArrowDownloadRegular,
  ArrowRightRegular,
  DocumentEditRegular,
  DocumentMultipleRegular,
} from '@fluentui/react-icons';
import {useState} from 'react';
import type {ReactElement} from 'react';
import {appName} from '@/app-name.json';
import illustration from '@/components/document.svg?no-inline';
import {focusOnMount} from '@/components/focus-on-mount';

const small = '@media (max-width: 740px)';
const useStyles = makeStyles({
  dim: {color: tokens.colorNeutralForeground2},
  icon: {fontSize: '24px', color: tokens.colorBrandForeground1},
  home: {flex: 1, backgroundColor: tokens.colorNeutralBackground1},
  hero: {backgroundColor: tokens.colorBrandBackground2},
  bounds: {
    width: 'min(1040px,calc(100% - 80px))',
    marginInline: 'auto',
    [small]: {width: 'calc(100% - 40px)'},
  },
  intro: {
    display: 'grid',
    alignItems: 'center',
    gridTemplateColumns: '1fr 44%',
    paddingBlock: '24px',
    [small]: {gridTemplateColumns: '1fr', paddingBlock: '12px 28px'},
  },
  heroArt: {
    width: '100%',
    display: 'block',
    justifySelf: 'center',
    [small]: {gridRow: 1, width: 'min(62%,220px)'},
  },
  welcome: {
    margin: 0,
    fontSize: tokens.fontSizeHero900,
    lineHeight: tokens.lineHeightHero900,
    fontWeight: tokens.fontWeightSemibold,
    [small]: {
      fontSize: tokens.fontSizeHero700,
      lineHeight: tokens.lineHeightHero700,
    },
  },
  introText: {
    maxWidth: '450px',
    fontSize: tokens.fontSizeBase500,
    lineHeight: tokens.lineHeightBase500,
    marginBlock: '16px 28px',
    [small]: {
      fontSize: tokens.fontSizeBase400,
      lineHeight: tokens.lineHeightBase400,
      marginBlock: '10px 20px',
    },
  },
  actions: {display: 'flex', flexWrap: 'wrap', gap: tokens.spacingHorizontalM},
  start: {minWidth: '128px'},
  guide: {margin: '40px 0 24px', [small]: {margin: '24px 0 16px'}},
  steps: {
    display: 'grid',
    gridTemplateColumns: 'repeat(3,1fr)',
    gap: '36px',
    marginBottom: '40px',
    [small]: {gridTemplateColumns: '1fr', gap: '16px'},
  },
  step: {
    display: 'grid',
    gridTemplateColumns: 'auto 1fr',
    alignItems: 'start',
    gap: '12px',
  },
  explanation: {margin: '6px 0 0'},
});

function SafetyTips(): ReactElement {
  return (
    <>
      <p>
        If your session ends, you lose unsaved answers. Sign in again to start
        at home.
      </p>
      <p>
        A file requested before an account change can finish downloading
        afterward. Protect your downloads folder and lock your computer when you
        leave.
      </p>
    </>
  );
}

export function Welcome({
  notice,
  onCheck,
}: {
  notice: ReactElement | undefined;
  onCheck: () => void;
}): ReactElement {
  const s = useStyles();
  const [started, setStarted] = useState(false);
  // Only a notice that the page opens with moves focus.
  const [takesFocus] = useState(notice !== undefined);
  return (
    <main className={s.home}>
      <section className={s.hero}>
        <div className={mergeClasses(s.bounds, s.intro)}>
          <div>
            <h1 className={s.welcome} tabIndex={-1}>
              {appName}
            </h1>
            <p className={mergeClasses(s.dim, s.introText)}>
              Turn a template into a Word document or PDF.
            </p>
            {notice}
            <div className={s.actions}>
              <Button
                as="a"
                onClick={() => setStarted(true)}
                {...(takesFocus && {ref: focusOnMount})}
                aria-label="Sign in (opens a new tab)"
                href="/api/session/login"
                target="_blank"
                rel="noopener"
                className={s.start}
                appearance="primary"
                size="large"
                iconPosition="after"
                icon={<ArrowRightRegular />}
              >
                Sign in
              </Button>
              {(started || notice !== undefined) && (
                <Button size="large" onClick={onCheck}>
                  Check again
                </Button>
              )}
            </div>
            {started && (
              <p role="status">
                Finish signing in in the new tab. If it didn’t open, allow new
                tabs and select Sign in again.
              </p>
            )}
            <p>
              Sharing this computer? Each person needs a separate browser
              profile, even in a private window.
            </p>
          </div>
          <img alt="" src={illustration} className={s.heroArt} />
        </div>
      </section>
      <section className={s.bounds}>
        <Title2 block as="h2" className={s.guide}>
          How it works
        </Title2>
        <div className={s.steps}>
          {(
            [
              [
                DocumentMultipleRegular,
                'Choose a template',
                'Browse the gallery or upload a Word template.',
              ],
              [
                DocumentEditRegular,
                'Fill in the form',
                'Enter your details in the fields from the template.',
              ],
              [
                ArrowDownloadRegular,
                'Download your document',
                'Choose Word to keep editing or PDF to share a finished copy.',
              ],
            ] as const
          ).map(([Icon, title, description]) => (
            <div className={s.step} key={title}>
              <Icon className={s.icon} />
              <div>
                <Subtitle1 block>{title}</Subtitle1>
                <p className={mergeClasses(s.dim, s.explanation)}>
                  {description}
                </p>
              </div>
            </div>
          ))}
        </div>
        <SafetyTips />
      </section>
    </main>
  );
}
