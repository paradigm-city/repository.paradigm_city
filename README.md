# repository.paradigm_city

Kodi add-on repository for add-ons modified by paradigm_city. It currently
publishes:

| Add-on | Source |
| --- | --- |
| `repository.paradigm_city` | [repository.paradigm_city/](repository.paradigm_city/) in this project |
| `plugin.video.youtube` (paradigm_city mod) | the `paradigm-city/plugin.video.youtube` fork, branch set in [repo.json](repo.json) |

The repository is served by GitHub Pages from the `docs/` folder:
<https://paradigm-city.github.io/repository.paradigm_city/>

## Install in Kodi

1. Settings → File manager → Add source → `https://paradigm-city.github.io/repository.paradigm_city/`
2. Add-ons → Install from zip file → pick that source → `repository.paradigm_city-<version>.zip`
3. Add-ons → Install from repository → paradigm_city Repository → Video add-ons → YouTube

The mod keeps the add-on id `plugin.video.youtube`, so settings, sign-in and
`plugin://plugin.video.youtube/...` links from skins and other add-ons keep
working. Its versions carry a `+paradigm.N` suffix (like upstream's
`+unofficial.N` builds). Install it from this repository so Kodi records the
repository as the add-on's origin and takes updates from here.

## Publish a new version

1. In the plugin repo, on the release branch: bump `version` in `addon.xml`
   (e.g. `7.4.4+paradigm.2`), add a `changelog.txt` entry, commit.
   Only committed files are shipped; files marked `export-ignore` in its
   `.gitattributes` (tests, docs, CI config) are left out.
2. Here: `python build.py`
   - another branch or tag for one run: `python build.py --ref plugin.video.youtube=v7.4.4+paradigm.2`
   - rebuild a zip of an unchanged version: `python build.py --force`
3. Commit and push `docs/`. Kodi picks the update up on its next repository check.

The build refuses to publish a plugin version without `+paradigm.` in it, so a
plain upstream version is never pushed out by accident.

To release a new version of the repository add-on itself, bump its version in
[repository.paradigm_city/addon.xml](repository.paradigm_city/addon.xml).

## First-time GitHub setup

```sh
gh repo create paradigm-city/repository.paradigm_city --public --source . --push
```

Then: repository Settings → Pages → Deploy from a branch → `main`, folder `/docs`.
