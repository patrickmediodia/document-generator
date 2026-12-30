// Check tracked scripts for inline ESLint directives.
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';

import {Linter} from 'eslint';
import tseslint from 'typescript-eslint';

const linter = new Linter();
const config = {
  files: ['**/*.*'],
  languageOptions: {parser: tseslint.parser},
  linterOptions: {noInlineConfig: true},
};

const paths = execFileSync('git', ['ls-files', '-z'], {encoding: 'utf8'});
for (const path of paths.split('\0')) {
  const extension = /\.(?:[cm]?[jt]s|[jt]sx)$/iu.exec(path);
  if (!extension) {
    continue;
  }
  // A virtual name avoids ESLint's default ignores, including node_modules.
  const options = {
    filename: `tracked${extension[0].toLowerCase()}`,
    physicalFilename: path,
  };
  const messages = linter.verify(readFileSync(path, 'utf8'), config, options);
  for (const {line, column, message} of messages) {
    console.error(`${path}:${line}:${column}: ${message}`);
    process.exitCode = 1;
  }
}
if (process.exitCode === 1) {
  console.error('Remove the directive and fix the fault.');
}
