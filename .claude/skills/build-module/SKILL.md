---
name: build-module
description: Build one module from docs/MILESTONES.md by its ID, or fix the findings from its Opus review. Opus hands the code to a Sonnet subagent, then reviews it. Use only when the user types /build-module.
disable-model-invocation: true
model: opus
effort: medium
argument-hint: "[module-id]"
---

# Build module

Module ID: $ARGUMENTS

1. Check that you are running as an Opus model. If not, stop and say: "The main chat runs on Opus. Run /model opus, then /build-module <ID>."
2. Read docs/MILESTONES.md and apply the review gate:
   - A module has status `built`: stop and say "<ID> waits for an Opus review. Run /clear, then /review-module <ID>."
   - Another module is `building` or `changes`: stop, name it, and say it must be finished first.
   - A module marked `done` has no docs/reviews/<ID>.md with `Verdict: PASS` and an Opus reviewer: stop and say so.
3. No ID given: pick the first `todo` module whose Needs are all `done`, and say which one.
4. Target status is `todo`: every module in its Needs must be `done`. If not, stop and name them. Target status is `changes`: the job is to fix docs/reviews/<ID>.md.
5. Do not write code yourself. Spawn one subagent with the Agent tool, subagent_type `general-purpose`, model `sonnet`. It sees none of this chat, so its prompt holds the module ID, the job (build or fix) and these instructions:
   - Set the status in docs/MILESTONES.md to `building`.
   - Read CLAUDE.md, the module's row and the design doc for this area from "Read before working". Read no other design docs.
   - Build only this module's files. For a fix, read docs/reviews/<ID>.md and fix every must-fix finding, and the should-fix findings unless the user said to skip them.
   - Follow .claude/skills/karpathy-guidelines/SKILL.md and the hard rules and code style in CLAUDE.md.
   - Write or update the module's test for its Check. Run only that test file, with the command in CLAUDE.md, until it passes. Run lint and format on the changed files only.
   - Set the status to `built`. Never set `done`. Do not spawn agents and do not start another module.
   - Report the files changed, the test result and anything the next module must know.
6. Wait for the subagent to finish. If the status is not `built`, report why and stop.
7. Review the module yourself: read .claude/skills/review-module/SKILL.md and follow steps 2 to 8.
8. Verdict CHANGES: go back to step 5 as a fix. After the second CHANGES verdict, stop, list the must-fix findings and ask the user.
9. Verdict PASS: report the files changed, the test result, the verdict and anything the next module must know. Tell the user: "Run /clear, then /build-module for the next module." Do not start another module.
