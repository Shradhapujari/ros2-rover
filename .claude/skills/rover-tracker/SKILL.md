---
name: rover-tracker
description: Use at the start and end of every session in ros2-rover, and whenever a task starts, finishes or gets blocked. Keeps docs/NOW.md (one live board of doing / next / blocked / done) in sync so nobody loses track. Planning-with-files pattern on top of the repo's existing STATUS.md and handoff.md.
---

# Rover tracker

Plans live in files, not in chat. `docs/NOW.md` is the single live board.

## Files

| File | What | Who updates |
|---|---|---|
| `docs/NOW.md` | Live board: Doing / Next / Blocked / Done (last 7 days) | Every session, as work moves |
| `docs/handoff.md` | Per-session log (team rule, CLAUDE.md section 2.10) | Session end |
| `docs/STATUS.md` | Weekly summary (lead, before sync) | Lead, weekly |

Don't duplicate: NOW.md holds one line per item and links the issue, branch or handoff entry for detail.

## Rules (ADHD-friendly)

- **Doing: max 1 item per person.** Starting something else means moving the current item to Next or Blocked first.
- **Next: max 3 per person**, in order. Everything else stays in GitHub issues.
- Each line: `- [initials] what — #issue / branch — next physical step`. The next step must be doable in under 30 minutes.
- Blocked items name who or what unblocks them.
- Done keeps 7 days, then gets deleted (handoff.md has the history).
- Never invent issue numbers, results or dates. Unknown → `TODO(SP)`.

## When

1. **Session start:** run `scripts/sync-fork.sh` (if present) and mention any branch it lists as behind; then read `docs/NOW.md`, tell the human their Doing item and its next step in two lines max. The script pushes to the human's fork, so run it only after they say yes for this session.
2. **Task moves** (starts, finishes, blocks): edit NOW.md right away, not at the end.
3. **Session end:** NOW.md matches reality, then write the handoff.md entry as usual.
4. Before a 3+ step task: write the steps under the Doing item as a checklist and tick them as you go.
5. Coding task with 5+ tool calls, if you have the `planning-with-files` skill installed (personal and optional, not in this repo): use it too. Its `task_plan.md` / `findings.md` / `progress.md` (or `.planning/`) are the session's scratch memory and are git-ignored. When the task finishes, carry the outcome to NOW.md and handoff.md; the scratch files are not the record. Its `allowed-tools` line lets Bash run without asking once it is invoked, so a motor command still waits for SP to confirm the rover is clear and powered correctly.
