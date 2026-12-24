---
name: milestone
description: Close a milestone when every module in it has a PASS review by Opus. Runs the full test suite, records the results in docs/CHANGELOG.md and tags the commit. Use only when the user types /milestone.
disable-model-invocation: true
argument-hint: "[milestone, for example M1]"
---

# Milestone

Milestone: $ARGUMENTS

1. Read docs/MILESTONES.md and find the milestone. No argument given: take the lowest milestone that has no git tag yet (`git tag --list "m*"`).
2. Every module in it must be `done`, with docs/reviews/<ID>.md showing `Verdict: PASS` and an Opus reviewer. List the modules that fail and stop.
3. Check every "Done when" item. List the failures and stop.
4. Run the full test suite and any eval command from CLAUDE.md. Save eval output under eval/results/<tag> when the project has an eval.
5. Append to docs/CHANGELOG.md: the tag, the date, the modules, the test result, eval numbers and known limits.
6. Run `git add -A`, commit with the message `milestone <tag>`, then `git tag -a <tag> -m "<one-line summary>"`. The tag format is `m<k>-<percent>`, for example `m1-30`. Do not push unless the user asks.
7. Ask the user before changing the "Current milestone" line in CLAUDE.md. Change it only after a yes.
8. Report the tag, the test and eval results, the known limits, and the first module of the next milestone.
