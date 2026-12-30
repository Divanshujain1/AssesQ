# How we use GitHub

1. `main` always runs. Nobody pushes to it directly (turn on branch protection if your plan allows).
2. Branch name: `p2/solver-api`. One small task per branch.
3. Pull request at least once a day. Draft PRs are fine.
4. One teammate reviews (your backup if free). P1 merges.
5. Write `Closes #12` in the PR so the issue closes itself.
6. Work only in your folders; ask the owner before editing theirs.
7. Never commit keys, `.env`, real student data or answer keys. If a key leaks, replace it at once.
8. Before stopping: tick your boxes and fill your log in `docs/team/P#.md`.

```bash
git switch main && git pull
git switch -c p1/auth
# work
git add -p && git commit -m "feat(auth): add role guard"
git push -u origin p1/auth
```

## Repo layout
```
backend/app/{core,auth,db,workflow,export,llm,solver,marking,ingest,rag,rewrite,analysis,viva,sandbox}
frontend/   tests/   eval/   infra/   docs/
```
