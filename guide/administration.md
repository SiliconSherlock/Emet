# Administration

## Publish

The site is whatever is in `docs/` on the `main` branch.

```bash
git status
```

```bash
git add -A
```

```bash
git commit
```

```bash
git push
```

GitHub Pages updates within a few minutes. Then open the site and check a page
you changed. Browsers may keep an old copy for about ten minutes; reload to be
sure.

## First-time GitHub settings

| Setting | Value |
|---|---|
| Settings → Pages → Source | Deploy from a branch: `main`, folder `/docs` |
| Settings → Pages → Enforce HTTPS | on |
| Settings → Branches → rule for `main` | require a pull request and the `check` workflow, if there is more than one maintainer |
| Settings → Code security → Private vulnerability reporting | on |
| Settings → Actions → Workflow permissions | read repository contents |
| Settings → Collaborators | only people who need to push; everyone with two-factor sign-in |

## Custom domain or renamed repository

1. Settings → Pages → Custom domain, and follow GitHub's DNS instructions.
2. In `build.py`, set `SITE_PATH` to `"/"` for a site at the top of its own
   domain, or `"/NewName/"` for a renamed repository. The not-found page uses it.
3. GitHub's setting adds a `CNAME` file to `docs/`, which the next build deletes
   and the safety check does not allow. Before using a custom domain, change
   `main()` and `check_output()` in `build.py` to write and allow that one file.
4. Rebuild, push, and check a wrong address to see the not-found page.

## Release the book

The book carries the date it was built.

1. `python3 tools/build_book.py`, then `python3 build.py`.
2. Open `book/Emet.pdf`: cover date and counts, contents page numbers, a few
   claims, the overview, the lines, the patterns and the index.
3. Commit, push, and add it to the changelog.
4. Optionally tag the version, so it can be found again:

```bash
git tag -a 2026.12 -m "Book and site, December 2026"
```

```bash
git push origin 2026.12
```

Each committed PDF adds about 14 MB to the repository's history, and GitHub
refuses files over 100 MB. Rebuild the book once per batch of changes, not after
each one.

## Receive a review

A reviewer works in their own copy with the review page
([Reviewing the content](reviewing.md)) and sends back `data/claims.json`, and
`data/review-notes.json` if they left notes, as a pull request or as files.

1. Put the files in place and read the change: `git diff data/`.
2. Run `python3 tools/fetch_texts.py` if passages were added.
3. Rebuild the book and the site, and run the tests.
4. Read the notes, act on them, and publish.

## Undo a bad publish

`git revert` makes a new commit that puts things back; the history stays intact.

```bash
git revert HEAD
```

```bash
git push
```

To take the site down at once: Settings → Pages → Unpublish site.

## Backups

Every clone is a full copy of everything published. The private `research/`
folder is **not** in the repository: back it up separately.

## Reports from the public

- **A wrong verse or reference:** check it against the texts, fix
  `data/claims.json`, rebuild and publish.
- **A security problem:** see "Reporting a problem" in [SECURITY.md](../SECURITY.md).
- **Requests to debate or explain:** outside this project, which holds verse
  citations only.

## Regular checks

| When | Check |
|---|---|
| after each publish | the changed pages; the Actions tab is green |
| monthly | open issues and pull requests |
| yearly | Python and Chrome versions, collaborators, that the PDF still opens, that `fetch_texts.py` still works |

## What it costs

GitHub Pages and Actions are free for public repositories, within GitHub's
limits. There is no server, database or account to renew, unless you add a domain.

## Privacy

The site has no cookies, analytics or accounts, and stores nothing. GitHub, as
the host, sees visitors' network addresses as any web host does. The public
history shows committers' names and email addresses: use a GitHub no-reply
address if you prefer not to publish yours.
