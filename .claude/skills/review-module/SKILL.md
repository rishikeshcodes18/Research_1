---
name: review-module
description: Review one built module with Opus against its Check, the hard rules, the code style and its design doc. Writes a review report in docs/reviews and sets the module to done or changes. Use only when the user types /review-module.
disable-model-invocation: true
model: opus
effort: medium
argument-hint: "[module-id]"
---

# Review module

Module ID: $ARGUMENTS

1. Check that you are running as an Opus model. If not, stop and say: "Reviews run on Opus. Run /model opus, then /review-module <ID>." Do not review.
2. Read docs/MILESTONES.md. The module must have status `built`. If not, stop and say its status. No ID given: take the module that is `built`.
3. Read the module's row, its design doc, the module's files and its test file. Read nothing else unless a finding needs it.
4. Run the module's test file and lint on its files, with the commands in CLAUDE.md.
5. Check, in this order:
   - The Check in docs/MILESTONES.md really passes, and the test really tests that Check.
   - No hard rule in CLAUDE.md is broken.
   - The code matches its design doc: formulas, field names, fixed reply strings.
   - The code style in CLAUDE.md holds: no comments, no docstrings, no hard-coded tunable values.
   - Bugs: edge cases, wrong types, unstable ids, missing error handling at the edges, security problems.
   - Scope: nothing changed outside this module's files.
6. Do not edit any code.
7. Write docs/reviews/<ID>.md and replace any earlier version. Use this exact format:

```
# Review <ID>
Reviewer: <your exact model id>
Date: <today>
Round: <earlier round + 1, or 1>
Verdict: PASS

## Must fix
- <file>:<line> <problem>. Fix: <fix>

## Should fix

## Nits

## Tests and lint
<commands and results>
```

   Write `Verdict: PASS` only when there is no must-fix finding and the test passes. Otherwise write `Verdict: CHANGES`. Keep the Reviewer and Verdict lines as plain text, exactly as shown. The review gate hook reads them.
8. Set the status in docs/MILESTONES.md: `done` for PASS, `changes` for CHANGES.
   For PASS, also update docs/reports/report.md in the same run, whether the review came from /build-module or by hand:
   - Add the module's results with every metric it produced. Copy numbers from real runs only. If a result replaces an older one, correct the old section and say what changed.
   - Add the issues found while building it, including failed review rounds, and how each was fixed.
   - Update the open problems, the claims, the next steps and the module range at the top. Remove problems that are now fixed.
   - A module without results or issues still gets one line that says so.
9. Report the verdict and the must-fix list. Next step for PASS: "Run /clear, then /build-module for the next module." Next step for CHANGES: "Run /clear, then /build-module <ID> to fix."
