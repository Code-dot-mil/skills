# Import and deploy an Operator release

Use a clean checkout of this repository, Python 3.12+, and GitHub CLI authenticated
with `gh auth login`. The importer prepares a local Git diff for review.

1. **Publish the SkLC release.** In SkLC, follow the
   [release guide](https://github.com/Code-dot-mil/SkLC/blob/main/CI.md#releases)
   to push the verified candidate's version tag, check the draft created by CI,
   and publish that draft. Confirm the published release has its Operator ZIP.
2. **Import that exact tag.** From a fresh checkout of `skills`, create a branch
   off `main` and run the importer. Set `tag` to the exact published release tag.

   ```sh
   tag=vX.Y.Z
   git switch -c "operator-$tag"
   python3 scripts/import-operator-release.py "$tag"
   git status --short
   git diff --stat
   ```

   The importer checks the ZIP against GitHub's SHA-256 digest before replacing
   the installed kit. It preserves the sponsor README, ignore rules, Pages
   workflow, live `skills/`, and matching `evidence/`. If the RC banner patch
   conflicts, update `scripts/sponsor-rc.patch` against the new kit's layout,
   commit that change on the branch, and rerun the importer.
3. **Review and merge.** Commit the import, open a pull request, and wait for the
   **Operator site** build. If you also want to promote a bundled skill, copy
   the complete skill and its matching report pair from `upstream/` into the
   live catalog for review.
4. **Deploy and verify.** In [Actions → Operator site](https://github.com/Code-dot-mil/skills/actions/workflows/pages.yml),
   choose **Run workflow** on `main`. Open the deployment URL, check the version
   in the footer and the RC banner, and try a skill ZIP and both report downloads.
   To roll back, revert the import on `main` and rerun the deployment.

A failed download, checksum check, archive check, or RC patch leaves the checkout
untouched. If a local filesystem error interrupts replacement, discard the
partial import in that disposable checkout and retry from the same clean branch.
