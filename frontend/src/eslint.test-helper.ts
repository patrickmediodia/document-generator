// Runs one lint rule on a piece of code, for the lint configuration's tests.
import {ESLint} from 'eslint';

export interface Sample {
  file: string;
  code: string;
  rule: string;
  /** Where ESLint runs, when the file gets its rules from outside the page. */
  folder?: string;
}

/** Code with a mistake that the named rule must report. */
export interface Fault extends Sample {
  fault: string;
  typed?: boolean;
  message?: string;
}

// Loading the rules and the types of a project takes a while.
export const lintTimeout = 30_000;

/** Lints code as if it were the named file, which need not exist. */
export async function lint(
  {file, code, rule, folder}: Sample,
  typed = false,
): Promise<ESLint.LintResult['messages']> {
  const eslint = new ESLint({
    ...(folder !== undefined && {cwd: folder}),
    ruleFilter: ({ruleId}) => ruleId === rule,
    overrideConfig: {languageOptions: {parserOptions: {projectService: typed}}},
  });
  const results = await eslint.lintText(code, {filePath: file});
  return results.flatMap(({messages}) => messages);
}

/** The messages that the fault's rule reports for its code. */
export async function reportsFor(fault: Fault): Promise<string[]> {
  const messages = await lint(fault, fault.typed);
  return messages
    .filter(({ruleId}) => ruleId === fault.rule)
    .map(({message}) => message);
}
