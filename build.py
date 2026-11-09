#!/usr/bin/env python3
"""Build the paradigm_city Kodi repository.

Reads repo.json, packages every listed add-on and writes the repository
(served by GitHub Pages) into the output directory:

    docs/addons.xml                      all add-on manifests
    docs/addons.xml.md5                  checksum Kodi polls for changes
    docs/<id>/<id>-<version>.zip         add-on zip (+ .sha256 next to it)
    docs/<id>/<asset>                    icon/fanart/... shown in Kodi
    docs/repository.paradigm_city-<version>.zip and index.html
                                         install entry point for users

Add-on sources:
    "dir"  a folder in this project (the repository add-on itself)
    "git"  a branch/tag of a git checkout, packaged with `git archive`,
           so only committed files are shipped and files marked
           export-ignore in that repo's .gitattributes are left out.

Existing zips are kept (Kodi can roll back to them); a zip that already
exists for the same version is only rebuilt with --force.

Standard library only:  python build.py [--force] [--ref ADDON_ID=REF]
"""
import argparse
import hashlib
import html
import io
import json
import os
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
REPOSITORY_ID = 'repository.paradigm_city'
DIR_IGNORED_NAMES = {'.git', '__pycache__', '.DS_Store', 'Thumbs.db'}
DIR_IGNORED_SUFFIXES = ('.pyc', '.pyo')


class Source:
    """One add-on to publish: knows its addon.xml and how to read files."""

    def __init__(self, xml_bytes):
        self.xml_bytes = xml_bytes
        root = ET.fromstring(xml_bytes)
        self.id = root.get('id')
        self.version = root.get('version')
        self.assets = []
        for ext in root.findall('extension'):
            if ext.get('point') == 'xbmc.addon.metadata':
                assets = ext.find('assets')
                if assets is not None:
                    self.assets = [a.text.strip() for a in assets if a.text and a.text.strip()]

    @property
    def zip_name(self):
        return '{0}-{1}.zip'.format(self.id, self.version)

    def manifest(self):
        """addon.xml without its XML declaration, for addons.xml."""
        text = self.xml_bytes.decode('utf-8').replace('\r\n', '\n')
        if text.startswith('<?xml'):
            text = text.split('?>', 1)[1]
        return text.strip()

    def read(self, rel_path):
        raise NotImplementedError

    def write_zip(self, target):
        raise NotImplementedError


class DirSource(Source):
    def __init__(self, path):
        self.path = path
        super().__init__((path / 'addon.xml').read_bytes())

    def read(self, rel_path):
        return (self.path / rel_path).read_bytes()

    def write_zip(self, target):
        with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as zf:
            for dirpath, dirnames, filenames in os.walk(self.path):
                dirnames[:] = sorted(d for d in dirnames if d not in DIR_IGNORED_NAMES)
                for name in sorted(filenames):
                    if name in DIR_IGNORED_NAMES or name.endswith(DIR_IGNORED_SUFFIXES):
                        continue
                    full = Path(dirpath) / name
                    arcname = PurePosixPath(self.id, *full.relative_to(self.path).parts)
                    zf.write(full, str(arcname))


class GitSource(Source):
    def __init__(self, path, ref):
        self.path = path
        self.ref = ref
        super().__init__(self.read('addon.xml'))

    def _git(self, *args):
        # core.autocrlf=false: ship files exactly as committed
        cmd = ['git', '-c', 'core.autocrlf=false', '-C', str(self.path)] + list(args)
        return subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout

    def read(self, rel_path):
        return self._git('show', '{0}:{1}'.format(self.ref, rel_path))

    def write_zip(self, target):
        data = self._git('archive', '--format=zip', '--prefix={0}/'.format(self.id), self.ref)
        Path(target).write_bytes(data)

    def commit(self):
        return self._git('rev-parse', '--short', self.ref).decode().strip()


def load_sources(config, ref_overrides):
    sources = []
    for entry in config['addons']:
        path = (ROOT / entry['path']).resolve()
        if entry['type'] == 'dir':
            source = DirSource(path)
        elif entry['type'] == 'git':
            ref = entry.get('ref', 'master')
            # the add-on id is only known after reading addon.xml
            probe = GitSource(path, ref)
            if probe.id in ref_overrides:
                probe = GitSource(path, ref_overrides[probe.id])
            source = probe
            suffix = entry.get('require_version_suffix')
            if suffix and suffix not in source.version:
                sys.exit('{0} at {1} has version {2}, expected it to contain "{3}". '
                         'Bump the version on that branch before publishing.'
                         .format(source.id, source.ref, source.version, suffix))
            print('{0}: {1} @ {2}'.format(source.id, source.ref, source.commit()))
        else:
            sys.exit('Unknown source type: {0}'.format(entry['type']))
        sources.append(source)
    return sources


def sha256_of(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def publish_addon(source, out, force):
    addon_dir = out / source.id
    addon_dir.mkdir(parents=True, exist_ok=True)
    zip_path = addon_dir / source.zip_name
    if zip_path.exists() and not force:
        print('  keep   {0}'.format(zip_path.relative_to(ROOT)))
    else:
        source.write_zip(zip_path)
        with zipfile.ZipFile(zip_path) as zf:
            bad = zf.testzip()
            if bad:
                sys.exit('Corrupt entry {0} in {1}'.format(bad, zip_path))
        print('  built  {0}'.format(zip_path.relative_to(ROOT)))
    zip_path.with_name(zip_path.name + '.sha256').write_text(sha256_of(zip_path) + '\n', newline='\n')

    for asset in source.assets:
        target = addon_dir / asset
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read(asset))
    return zip_path


def write_index(out, repo_zip_name):
    name = html.escape(repo_zip_name)
    page = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>paradigm_city Repository</title>
</head>
<body>
<h1>paradigm_city Kodi Repository</h1>
<p>In Kodi: Settings &rarr; File manager &rarr; Add source, enter this page's address.
Then Add-ons &rarr; Install from zip file and pick:</p>
<p><a href="{0}">{0}</a></p>
</body>
</html>
""".format(name)
    (out / 'index.html').write_text(page, encoding='utf-8', newline='\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--force', action='store_true',
                        help='rebuild zips even if one exists for the same version')
    parser.add_argument('--ref', action='append', default=[], metavar='ADDON_ID=REF',
                        help='package a git add-on from another branch/tag')
    args = parser.parse_args()
    ref_overrides = dict(item.split('=', 1) for item in args.ref)

    config = json.loads((ROOT / 'repo.json').read_text(encoding='utf-8'))
    out = ROOT / config.get('output', 'docs')
    out.mkdir(exist_ok=True)

    sources = load_sources(config, ref_overrides)
    manifests = []
    for source in sources:
        print('{0} {1}'.format(source.id, source.version))
        zip_path = publish_addon(source, out, args.force)
        manifests.append(source.manifest())
        if source.id == REPOSITORY_ID:
            for old in out.glob(REPOSITORY_ID + '-*.zip'):
                old.unlink()
            (out / zip_path.name).write_bytes(zip_path.read_bytes())
            write_index(out, zip_path.name)

    addons_xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n'
                  + '\n\n'.join(manifests) + '\n</addons>\n').encode('utf-8')
    ET.fromstring(addons_xml)  # fail loudly on malformed output
    (out / 'addons.xml').write_bytes(addons_xml)
    (out / 'addons.xml.md5').write_text(hashlib.md5(addons_xml).hexdigest(), newline='\n')
    (out / '.nojekyll').write_text('', newline='\n')
    print('Wrote {0}'.format((out / 'addons.xml').relative_to(ROOT)))


if __name__ == '__main__':
    main()
