---
description: Cut a new semver release — detects version, generates notes, triggers workflow, publishes
allowed-tools: Bash(git:*), Bash(gh:*), Read, Glob, Grep, Write, Task, AskUserQuestion, Skill
---

# Release

Cut the next release for this repository.

## Step 1: Find Latest Release

```bash
gh release list --limit 1
```

Extract the latest tag (e.g., `v0.2.0`). If no releases exist, treat the root commit as the starting point.

## Step 2: Review Commits Since Last Release

```bash
git log <latest-tag>..HEAD --oneline --no-merges
git diff --stat <latest-tag>..HEAD
```

If there are no new commits, inform the user and stop.

## Step 3: Determine Next Semver

Analyze the actual changes (not just commit prefixes — those may be inaccurate) to propose the next version bump.

Read the diffs and understand what changed:

```bash
git log <latest-tag>..HEAD --pretty=format:"%h %s%n%b" --no-merges
git diff <latest-tag>..HEAD -- '*.py' '*.json' '*.yml'
```

### Bump Criteria

**Major** (X.0.0) — any of:
- Public API contracts changed in incompatible ways
- Config file format changed (users must update existing configs)
- CLI arguments renamed/removed
- Existing behavior changed in ways that break current users

**Minor** (0.X.0) — any of:
- New user-facing features or capabilities added
- New commands, options, or config keys (additive, non-breaking)
- New modules or components

**Patch** (0.0.X) — only:
- Bug fixes, typo corrections
- Internal refactors with no behavior change
- CI/CD, docs, tests, dependency updates

Do NOT trust conventional commit prefixes blindly. A commit labeled `fix:` might actually add a feature. A `feat:` might be a breaking change. Read the actual code changes.

Present the proposed version, the reasoning, and a summary of what changed to the user via `AskUserQuestion`. Let them confirm or override.

## Step 4: Generate Release Notes

Invoke the `release-notes` skill with technical mode:

```
/release-notes technical --from=<latest-tag> --to=HEAD --version=<next-version>
```

This produces a file in `release-notes/`.

## Step 5: Update CHANGELOG.md

Update `CHANGELOG.md` in the repo root following the changelog agent instructions at `.claude/release/agents/changelog.md`.

Key rules:
- Only include user-facing changes: `Added`, `Changed`, `Fixed`, `Security`. Omit docs, tests, chores, CI.
- Entries start with a verb, present tense, no trailing period.
- Issue/PR refs in parentheses: `(#123)`.
- Remove empty categories.

After writing the updated CHANGELOG.md, commit and push **before** triggering the release workflow:

```bash
git add CHANGELOG.md
git commit -m "chore: update CHANGELOG for <next-version>"
git push origin master
```

The tag will be created by the workflow in the next step at this HEAD, placing the changelog commit inside the tag. This prevents it from appearing in future release note analyses.

## Step 6: Trigger Release Workflow

Run the GitHub Actions release workflow with the version:

```bash
gh workflow run release.yml -f version=<next-version>
```

Wait for the workflow to complete:

```bash
gh run list --workflow=release.yml --limit 1 --json status,conclusion,databaseId
```

Poll until finished. If it fails, show the user the logs and stop.

## Step 7: Publish Release Notes

Once the workflow succeeds and the tag exists, update the GitHub release with the generated notes:

```bash
gh release edit <next-version> --notes-file release-notes/<date>-<version>-technical.md
```

## Step 8: Confirm

Show the user:
- Release URL
- Version published
- Summary of what was included
