<!-- claude-reflect: learned rules (saved from the band; edit freely) -->
## Learned rules
- Do not expose internal wave numbers in reports or session names; use descriptive, plain-language names for reviewer sessions.
- Never add a Co-authored-by or other co-author line to git commit messages.
- Before every commit, check whether README.md needs an update and keep it detailed and in step with the code; the pre-commit hook (bin/check) warns when code changes without a README change.
- Never commit or push secrets: .env, tokens*.json, feedback.json, cache/, .run/, the Trakt client ID or any token or API key. bin/check blocks these by file name and by scanning the staged diff.
- The repo is public on GitHub (ay-at3002/trakt-recom). Work on feature branches and open PRs into main; keep main releasable.
- Once a PR is merged, delete its branch everywhere: GitHub deletes the remote branch automatically (delete-branch-on-merge is on); the CPTO deletes the local branch and removes its worktree (`git worktree remove`, `git branch -d`, `git fetch --prune`).
- After every consult with the COO (advisor), the CPTO tells the CEO in about two lines what the COO advised or decided, and which model it is.

## Operating model (applies to every session, sub-session, team and subagent)
- The owner is the CEO. The Fable advisor is the interim COO and the main session's boss: consult it on plans, architecture and doubts, and follow its decisions.
- The main session is the CPTO. It plans, defines how teams work, writes briefs, checks reports and evidence, and merges PRs. It does not do the teams' work.
- Session naming: sessions the CPTO starts (one level down) are always standing teams named "<Area> team" (Frontend, Backend, Data Science, QA, Security, Design, Product, Docs). New work goes to an existing team; a new team only for a new area. Task-named sessions ("README screenshots", "Hook fix") exist only one level further down, started by a team for its own work.
- Teams and ownership: Frontend (`static/`, accessibility, browser behaviour); Backend (`server.py`, `trakt.py`, `feedback.py`, `bin/`, sync, caching, API, wiring in `engine.py`); Data Science (`vibes.py`, scoring in `engine.py`, evaluation, optional Laya); QA (independent verification of every PR before merge); Security (private audits); Design (visual design, design review); Product (research, proposals); Docs (README, docs, screenshots).
- Teams are sessions with a lead. Leads plan their own work and delegate it to their own Sonnet/Haiku subagents and nested sessions; this is encouraged, and those workers may delegate further.
- Every brief says: own git worktree (never edit another team's checkout), open a PR into main and never merge, follow the repo rules above, and invoke `andrej-karpathy-skills:karpathy-guidelines` before writing code.
- Every report gives: PR or branch, diff stat, exact test counts, what was observed versus what was not verified.
- Reviews check evidence (bin/check, the user's original complaint reproduced and fixed in the real app); they do not redo the work.
- Make small decisions without asking the CEO; escalate only what really needs the owner. Anything the COO approved (new teams, merges, org changes) is done and then reported to the CEO, never asked.
- Every new team, scope change or rule change is broadcast to ALL teams in the same turn, and the team list above is updated.
- Only one open PR may touch `engine.py` at a time. Data Science decides changes to how scores and vibes are computed; Backend decides data flow, API and wiring; for a change that is both, Data Science leads and the CPTO arbitrates.
- Security findings are private until fixed: never in commits, branch names, PR titles or bodies, issues or docs (the repo is public). Fixes get neutral PR titles; a write-up lands only after the fix is merged.
- Every PR is verified by the QA team before the CPTO merges it. QA reports on security-fix PRs go to the CPTO only, never into public PR comments.
- Teams never stop to wait on the CEO. Questions and blockers go to the CPTO (SendMessage to the parent session); keep working on whatever is not blocked meanwhile. The CPTO answers or decides, and consults the COO when unsure.
- A team that is holding (waiting on another team or the CPTO) ends its turn with a plain status note to the CPTO: no question for the CEO, no "blocked" or "waiting on the user" flag, no ask in the wrap-up (call `mcp__ccd_turn__wrap_up` with `recap` only; never `ask`, `actions` or `blocked`). The CPTO wakes it when unblocked.
- Session titles never contain wave numbers or task names at the team level; a team keeps its "<Area> team" title.
<!-- end claude-reflect -->
