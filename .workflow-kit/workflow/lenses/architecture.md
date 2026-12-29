# Architecture and maintainability

Is the change needlessly complex, tightly coupled, against project conventions
or hard to evolve safely?

- Trace the boundaries between domain rules, persistence, infrastructure and
  presentation. Check who owns shared rules, state, dependencies and failures.
- Apply the [engineering principles](../implementation.md#engineering-principles).
  Look for repeated knowledge, unused abstractions and hidden dependencies.
- Compare simpler designs with the requirements, callers and error handling.
- For each new rule that is only written down, ask whether a check could
  [enforce it](../implementation.md#enforce-rules).

For each finding, give the boundary, dependency or duplicated rule and what it
costs this change. For a simpler design, show how it keeps the required
behavior, and its trade-offs.

## One job per file

This covers code, including tests and scripts. It does not cover generated or
vendored files, configuration or documentation.

1. List each file that is new or gains a function, method or class. Leave out
   files that were only moved or renamed.
2. In your handoff or report, give each file's job in one sentence. Say what the
   file is for, not what it contains. If no file is listed, say so.
3. Check every changed code file, listed or not, for several jobs.

A file has several jobs if it has parts that change for different reasons and
would each make sense in a file of their own. Reading uploads and drawing the
results page are two jobs. These are one job:

- A long file about one subject, such as the tests of one feature
- An entry point that only connects other parts

It is blocking if the change creates a file with several jobs or adds a job to
an existing file. Tell from the diff whether each job is new or was already
there.

For a job added to an existing file, the finding must name:

- both jobs, the existing one and the added one
- why each would change
- the lines of the added part
- where that part would go

For a new file with several jobs, the finding must name:

- each job
- why each would change
- the lines of each part that would move out of the file
- where each of those parts would go

The finding is advisory if:

- you cannot name everything that its list asks for
- the file already had those jobs. Suggest a follow-up instead of splitting it
  in this change
- the file must stay whole for a stated technical reason, such as a script that
  is shipped alone

If you cannot tell whether a job is new, do not make the finding advisory for
that reason. Say what you could not check.

## Comments in code

This covers the same files as [one job per file](#one-job-per-file), except for
the comments that the
[coding conventions](../implementation.md#coding-conventions) leave out.

For each comment that the change adds, ask which code change would make it
unnecessary. That code change must keep behavior, fit the approved scope and
leave the code at least as simple. If the code already says the same, the change
is to delete the comment.

- If there is such a change, the finding is blocking. Name the comment and the
  change.
- If you cannot name one, the finding is not blocking.
- For a comment that was already there, even if it moved, the finding is
  advisory.
