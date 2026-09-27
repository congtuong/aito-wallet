@AGENTS.md

## Frontend project rules

### Git staging — never use `git add -A` or `git add .`

`git add -A` and `git add .` are **banned**. They sweep unrelated work into the same commit. Always stage explicit paths:

```bash
git add "app/(app)/notifications/page.tsx" components/members/MembersListView.tsx
```

Verify the staged set before committing:

```bash
git diff --staged --name-only
```

If too much got staged, recover with `git restore --staged <path>` (or `.` to unstage all, preserving the working tree).
