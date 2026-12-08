# Contributing to InnerPy

Thank you for helping! InnerPy is an independent project with its own users, so
changes are judged on whether they make InnerPy better for **everyone who uses
it**, not for one application.

## Ground rules

* **Standard library only.** No runtime dependencies, ever. Development tools are
  fine as long as the test suite still runs with plain `unittest`.
* **Python 3.8 compatible.** No `match`, no `X | Y` type unions at run time, no
  `list[str]` at run time, no `str.removeprefix`. Modules start with
  `from __future__ import annotations`.
* **Code and identifiers in English**, clean and small. Prefer clear names over
  comments, but document every public name.
* **Every public function, method and class has a docstring** with a summary,
  `Args`, `Returns`, `Raises` and, where useful, an `Example`. The API reference is
  generated from them.
* **Tests for every change**, using the offline fixtures in `tests/support.py`.
* **No network in tests.**
* Be careful with private data: never commit real cookies, tokens, visitor ids or
  personal data in fixtures.

## Branches

| Branch | Use |
| ------ | --- |
| `dev` | where all work lands. Open pull requests **against `dev`**. |
| `nightly` | validation. Maintainers promote `dev` into it. |
| `stable` | releases. Maintainers promote `nightly` into it. |

There is no `main`. Details in [docs/releases.md](docs/releases.md).

## Workflow

```bash
git clone -b dev https://github.com/InnerPy/InnerPy
cd InnerPy
git checkout -b fix/short-description

# ...change code...

python -m unittest discover -s tests -t tests       # must pass
python scripts/gen_api_docs.py                       # regenerate docs/api-reference.md and docs/models.md
git add -A && git commit -m "fix: short description"
git push -u origin fix/short-description             # then open a pull request to dev
```

## Commit messages

[Conventional Commits](https://www.conventionalcommits.org/), imperative mood:

```text
feat: add channel Live tab
fix: read comment replies from view-model responses
docs: explain custom transports
test: cover throttled formats
refactor: split renderers from walk helpers
chore: update CI matrix
```

Breaking changes: add `!` (`feat!: ...`) and explain in the body.

## Changelog

Every user-visible change adds a line under `## [Unreleased]` in
[CHANGELOG.md](CHANGELOG.md), in `Added`, `Changed`, `Fixed` or `Removed`.

## Reporting a YouTube change

When something breaks because YouTube changed, the most useful report is:

1. the call that fails (`client.search("x")`, ...) and the InnerPy version;
2. the error message;
3. a trimmed sample of the new response, with personal data removed
   (`client.call(...)` returns raw responses).

See [docs/testing.md](docs/testing.md#live-smoke-test).

## Adding a feature

Follow the checklist in [docs/architecture.md](docs/architecture.md#adding-an-endpoint).

## Code of conduct

Be kind and assume good faith. Harassment and discrimination are not tolerated.
Maintainers may remove comments and contributions that break this rule.

## License

By contributing you agree that your contribution is licensed under the
GPL-3.0-or-later, like the rest of the project.
