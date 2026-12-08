# Releases and branches

InnerPy has three long-lived branches and **no `main`**: `stable` is the default
branch.

```text
dev        active development
 │
 ▼   pull request, CI green
nightly    testing and validation (unstable builds)
 │
 ▼   pull request, validated, version finalised, tag
stable     stable releases (the project's main branch)
```

| Branch | Receives | Version string | Who should use it |
| ------ | -------- | -------------- | ----------------- |
| `dev` | every change, first | `X.Y.Z.devN` | contributors |
| `nightly` | what passed CI on `dev` | `X.Y.Z.devN` | testers, early adopters |
| `stable` | what was validated on `nightly` | `X.Y.Z` | everyone |

The first release on `stable` is **1.0.0**.

## Day to day

1. Work happens on `dev`, through pull requests from topic branches (`fix/...`,
   `feat/...`, `docs/...`). CI must pass.
2. Each change adds a line under `## [Unreleased]` in `CHANGELOG.md`.
3. To get changes validated, open a pull request **`dev` → `nightly`**. Merge it when
   CI is green. Nightly then soaks: maintainers run the
   [live smoke test](testing.md#live-smoke-test) and use it in real applications.
4. Problems found on `nightly` are fixed on `dev` and promoted again. Nothing is
   committed directly to `nightly` or `stable`.

## Making a release

1. On `dev`, set `__version__` in `src/innerpy/_version.py` to the final number,
   for example `"1.1.0"`, and move the `[Unreleased]` entries in `CHANGELOG.md` under
   a new `## [1.1.0]` heading.
2. Promote `dev` → `nightly`, validate.
3. Open a pull request **`nightly` → `stable`**. Merge it with a merge commit.
4. Tag the merge commit `v1.1.0` on `stable` and publish a GitHub release using the
   changelog section as notes.
5. Back on `dev`, bump `__version__` to the next development number
   (`"1.2.0.dev0"`), and open a new `[Unreleased]` section.

## Version numbers

[Semantic Versioning](https://semver.org/):

* **MAJOR** (`2.0.0`): a breaking change to the public API (anything in
  `innerpy.__all__`).
* **MINOR** (`1.1.0`): new features, backwards compatible.
* **PATCH** (`1.0.1`): bug fixes, including fixes for changes made by YouTube.

Because YouTube changes without notice, *patch releases are expected to be
frequent*. A hotfix is made on `dev`, promoted through `nightly` as fast as CI and a
smoke test allow, and released.

Pre-release markers follow [PEP 440](https://peps.python.org/pep-0440/):
`1.1.0.dev3` sorts before `1.1.0`.

## Recommended GitHub settings

* Default branch: `stable`.
* Branch protection on `stable` and `nightly`: require pull requests, require the CI
  checks to pass, block force pushes and deletions.
* `stable` additionally: require linear history *off* (merge commits), restrict
  who can merge to maintainers.
* Allow tags matching `v*` to be created by maintainers only.

## Creating the branches

For a brand new repository (this is also how the first release is set up):

```bash
git init -b dev
git add . && git commit -m "feat: initial InnerPy 1.0.0"
git branch nightly
git branch stable
git remote add origin git@github.com:InnerPy/InnerPy.git
git push -u origin dev nightly stable
git tag v1.0.0 stable && git push origin v1.0.0
# then, in GitHub: Settings > Branches > default branch: stable
```
