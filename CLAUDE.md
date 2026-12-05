<!-- claude-reflect: learned rules (saved from the band; edit freely) -->
## Learned rules
- Do not expose internal wave numbers in reports or session names; use descriptive, plain-language names for reviewer sessions.
- Never add a Co-authored-by or other co-author line to git commit messages.
- Before every commit, check whether README.md needs an update and keep it detailed and in step with the code; the pre-commit hook (bin/check) warns when code changes without a README change.
- Never commit or push secrets: .env, tokens*.json, feedback.json, cache/, .run/, the Trakt client ID or any token or API key. bin/check blocks these by file name and by scanning the staged diff.
- The repo is public on GitHub (ay-at3002/trakt-recom). Work on feature branches and open PRs into main; keep main releasable.
<!-- end claude-reflect -->
