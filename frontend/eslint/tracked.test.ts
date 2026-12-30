// Exercise the directive check on working copies of files in a Git index.
import {execFileSync, spawnSync} from 'node:child_process';
import {mkdirSync, mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {dirname, join} from 'node:path';

import {expect, test, type TestContext} from 'vitest';

const checker = join(import.meta.dirname, '../check-inline-config.ts');

function repository(onTestFinished: TestContext['onTestFinished']): string {
  const cwd = mkdtempSync(join(tmpdir(), 'tracked-'));
  onTestFinished(() => {
    rmSync(cwd, {recursive: true, force: true});
  });
  execFileSync('git', ['init', '--quiet'], {cwd});
  return cwd;
}

function check(cwd: string) {
  return spawnSync(process.execPath, [checker], {cwd, encoding: 'utf8'});
}

test('the check sees tracked scripts even outside lint or under ignores', ({
  onTestFinished,
}) => {
  const cwd = repository(onTestFinished);
  const files = [
    'frontend/eslint/tool.js',
    'tests/e2e/sample.spec.ts',
    'frontend/src/api/types.gen.ts',
    'frontend/src/routeTree.gen.ts',
    'frontend/dist/with spaces.jsx',
    'node_modules/sample.tsx',
    '.hidden/script.mjs',
    'other/script.cjs',
    'other/module.mts',
    'other/module.cts',
  ];
  for (const file of files) {
    mkdirSync(join(cwd, dirname(file)), {recursive: true});
    writeFileSync(join(cwd, file), '// ordinary comment\n');
  }
  writeFileSync(join(cwd, 'README.md'), '/* eslint-disable */');
  writeFileSync(
    join(cwd, 'eslint.config.js'),
    `export default [{rules: {'no-var': 'error'}}];
    const sample = '/* eslint-disable */';
    const template = \`// eslint-disable-next-line\`;`,
  );
  execFileSync('git', ['add', '--force', '.'], {cwd});
  writeFileSync(join(cwd, 'untracked.ts'), '/* eslint-disable */');
  const clean = check(cwd);
  expect(clean.stderr).toBe('');
  expect(clean.status).toBe(0);

  for (const file of files) {
    writeFileSync(join(cwd, file), '\n/* eslint-disable */');
  }
  const dirty = check(cwd);
  expect(dirty.status).toBe(1);
  expect(dirty.stderr).toContain('Remove the directive');
  for (const file of files) {
    expect(dirty.stderr).toContain(`${file}:2:1`);
  }
});

test('the check fails on unreadable or invalid tracked scripts', ({
  onTestFinished,
}) => {
  const cwd = repository(onTestFinished);
  const path = join(cwd, 'script.ts');
  writeFileSync(path, 'const = ;');
  execFileSync('git', ['add', 'script.ts'], {cwd});
  const invalid = check(cwd);
  expect(invalid.stderr).toContain('script.ts:1:');
  expect(invalid.status).toBe(1);
  rmSync(path);
  const missing = check(cwd);
  expect(missing.stderr).toContain('script.ts');
  expect(missing.status).toBe(1);
});
