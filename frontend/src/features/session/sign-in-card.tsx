/* Lets a person choose how to sign in. */
import {
  Button,
  Divider,
  makeStyles,
  mergeClasses,
  shorthands,
  Subtitle1,
  tokens,
} from '@fluentui/react-components';
import type {ReactElement} from 'react';
import {appName} from '@/app-name.json';
import illustration from '@/components/document.svg?no-inline';

import mark from './mark.svg?no-inline';
import microsoft from './microsoft.svg?no-inline';

const dark = '@media (prefers-color-scheme: dark)';
const narrow = '@media (max-width: 900px)';
const useStyles = makeStyles({
  page: {
    flexGrow: 1,
    display: 'flex',
    backgroundColor: tokens.colorBrandBackground2,
    [dark]: {backgroundColor: '#13233b'},
  },
  main: {
    boxSizing: 'border-box',
    width: '100%',
    maxWidth: '1180px',
    margin: 'auto',
    display: 'grid',
    gridTemplateColumns: 'repeat(2,minmax(0,1fr))',
    alignItems: 'center',
    columnGap: '48px',
    padding: '32px 48px',
    [narrow]: {
      gridTemplateColumns: 'minmax(0,1fr)',
      padding: '24px 16px',
    },
  },
  card: {
    boxSizing: 'border-box',
    width: '100%',
    maxWidth: '448px',
    justifySelf: 'center',
    padding: '40px',
    borderRadius: '14px',
    backgroundColor: tokens.colorNeutralBackground1,
    boxShadow: tokens.shadow16,
    [narrow]: {padding: '28px 24px'},
  },
  brand: {
    margin: '0 0 28px',
    display: 'flex',
    alignItems: 'center',
    columnGap: tokens.spacingHorizontalM,
  },
  mark: {width: '36px', height: '36px', flexShrink: 0},
  action: {
    width: '100%',
    minHeight: '44px',
    fontSize: '13.333px',
    fontWeight: tokens.fontWeightRegular,
  },
  outlined: {
    backgroundColor: tokens.colorNeutralBackground1,
    ...shorthands.borderColor(tokens.colorNeutralForeground4),
    ':hover': shorthands.borderColor(tokens.colorNeutralForeground4),
    ':hover:active': shorthands.borderColor(tokens.colorNeutralForeground4),
    [dark]: {backgroundColor: tokens.colorNeutralBackground2Selected},
  },
  symbol: {width: '21px', height: '21px', marginRight: '12px'},
  or: {
    marginBlock: '18px',
    fontSize: tokens.fontSizeBase300,
    lineHeight: tokens.lineHeightBase300,
    color: tokens.colorNeutralForeground3,
    '::before': {borderTopColor: tokens.colorNeutralStroke1},
    '::after': {borderTopColor: tokens.colorNeutralStroke1},
    [dark]: {
      color: tokens.colorNeutralForeground2,
      '::before': {borderTopColor: tokens.colorNeutralStroke2},
      '::after': {borderTopColor: tokens.colorNeutralStroke2},
    },
  },
  text: {
    color: tokens.colorBrandForegroundLinkHover,
    ':hover': {color: tokens.colorBrandForegroundLinkHover},
    ':hover:active': {color: tokens.colorBrandForegroundLinkHover},
    [dark]: {
      color: tokens.colorNeutralForeground1,
      ':hover': {color: tokens.colorNeutralForeground1},
      ':hover:active': {color: tokens.colorNeutralForeground1},
    },
  },
  art: {
    width: '64.6%',
    height: 'min(62vh,520px)',
    marginInlineStart: '11.4%',
    [narrow]: {display: 'none'},
  },
});

function loginBy(method: 'microsoft' | 'local'): string {
  return `/api/session/login?method=${method}`;
}

export function SignInCard(): ReactElement {
  const styles = useStyles();
  return (
    <div className={styles.page}>
      <main className={styles.main}>
        <div className={styles.card}>
          <Subtitle1 as="h1" className={styles.brand}>
            <img alt="" src={mark} className={styles.mark} />
            {appName}
          </Subtitle1>
          <Button
            as="a"
            href={loginBy('microsoft')}
            className={mergeClasses(styles.action, styles.outlined)}
            icon={{
              className: styles.symbol,
              children: <img alt="" src={microsoft} />,
            }}
          >
            Sign in with Microsoft
          </Button>
          <Divider className={styles.or}>or</Divider>
          <Button
            as="a"
            href={loginBy('local')}
            appearance="subtle"
            className={mergeClasses(styles.action, styles.text)}
          >
            Use a {appName} account
          </Button>
        </div>
        <img alt="" src={illustration} className={styles.art} />
      </main>
    </div>
  );
}
