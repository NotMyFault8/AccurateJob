# Release checklist for 0.1.0

English · [简体中文](release-checklist.zh-CN.md)

What is left to do between the finished pull request and a published version, in this order. **Each part needs a go-ahead from the owner of the project.** The report of a release says which steps were done and how.

## Before the merge

- [ ] An independent review of the last commit is done, and its findings are fixed or listed under [known limits](release-notes.md)
- [ ] `PYTHONPATH=src:tests python tests/benchmark.py` reports no false sentence in a file and at most 2% wrongly dropped jobs
- [ ] The Linux tests, the macOS tests and the macOS app build are green on that commit
- [ ] The last commit removes `docs/handoff.md`; the three checks are green once more

## Merge

- [ ] Squash and merge pull request 3; the checks on `main` are green
- [ ] If something is wrong: revert the squash commit in a new pull request. Never force-push `main`

## On a Mac of your own

- [ ] Build the app as the README says, send the zip through a browser once and open it: macOS blocks it, "Open Anyway" lets it start
- [ ] Run the sample jobs, quit with Cmd+Q during a task and start the app again: the data is still there, and no Ollama started by the app is left running
- [ ] Decide whether to try cloud writing once with your own key. Without that, "has not been tried" stays in the notes

## Texts

- [ ] Both changelogs: the date in place of "not released yet"
- [ ] Both READMEs and both download pages: take out that nothing is published yet, also "When 0.1.0 is out" and "Until then"
- [ ] `docs/release-notes.md`: take "(draft)" out of the title. For the page on GitHub turn relative links into full ones
- [ ] The version is the same in `pyproject.toml`, `src/accuratejob/__init__.py`, `uv.lock`, the changelogs and the release notes; the checks are green

## Publish

- [ ] Tag `v0.1.0` on the commit of `main` that was checked. The program compares this tag with its own version, so it has to be `v` and plain numbers
- [ ] The tag starts `.github/workflows/release.yml`: it builds the app from the tag on a Mac of GitHub, checks it with `scripts/check_app.py` and `scripts/release.py`, and leaves a draft release with the notes, the zip and `SHA256SUMS`
- [ ] Compare the checksum in `SHA256SUMS` with the one GitHub shows for the zip
- [ ] Publish the draft, marked as the latest one: drafts and pre-releases aren't shown to anyone
- [ ] Download both files again, check them as the notes say and open the app
- [ ] Put the checksum on both download pages. Only then put the page online; nothing deploys it by itself

## Afterwards

- [ ] Downloads: GitHub counts each file of the release. `gh api repos/NotMyFault8/AccurateJob/releases --jq '.[].assets[] | [.name, .download_count] | @tsv'` shows the numbers; there is no other count, and people who clone the source aren't in it
- [ ] With the next version: open 0.1.0 and see that it names the new one and that its link works
- [ ] A fault in the published version: mark the release as not recommended and publish 0.1.1. Never move a tag
- [ ] Not part of 0.1.0: the new scoring, more companies in the directory, Oracle and iCIMS sites, Windows
