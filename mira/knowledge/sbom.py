"""Data-only inventory parsers. An SBOM declaration is not proof of installation.

Only exact package identity and version feed the existing OSV comparator. Download
observations never imply install. Unsupported version ecosystems abstain.
"""
import csv
from dataclasses import dataclass
import io
import json
import re
from urllib.parse import unquote

from mira.knowledge.vulnerability import assess_vulnerabilities
from mira.retrieval import normalize_key


PURL_ECOSYSTEMS = {'pypi': 'PyPI', 'npm': 'npm', 'cargo': 'crates.io', 'golang': 'Go',
                   'maven': 'Maven', 'deb': 'Debian', 'rpm': 'RPM', 'nuget': 'NuGet'}


def purl_identity(value):
    if not isinstance(value, str) or not value.startswith('pkg:') or len(value) > 2048:
        raise ValueError('invalid purl')
    core = value[4:].split('#', 1)[0].split('?', 1)[0]
    kind, sep, package = core.partition('/')
    if not sep or kind not in PURL_ECOSYSTEMS or not package:
        raise ValueError('unsupported purl type')
    name, at, version = package.rpartition('@')
    if not at or package.rfind('@') < package.rfind('/'):
        name, version = package, ''
    name, version = unquote(name), unquote(version)
    if not name or any(ord(c) < 32 for c in name + version):
        raise ValueError('invalid purl identity')
    return PURL_ECOSYSTEMS[kind], name, version


@dataclass(frozen=True)
class InventoryComponent:
    component_id: str
    software_id: str
    release_id: str
    name: str
    ecosystem: str
    version: str = 'UNKNOWN'
    purl: str = ''
    sha256: str = ''
    dependencies: tuple = ()
    installed_confirmed: bool = False
    identity_verified: bool = False


class SBOMImporter:
    def __init__(self, *, max_components=10000, max_bytes=16*1024*1024):
        self.max_components, self.max_bytes = max_components, max_bytes

    def parse(self, payload, *, format, ecosystem='', installed_confirmed=False,
              identity_verified=False, from_download=False, column_mapping=None):
        if type(installed_confirmed) is not bool or type(identity_verified) is not bool:
            raise ValueError('explicit verification booleans required')
        if from_download:
            installed_confirmed = False
        if isinstance(payload, bytes):
            if len(payload) > self.max_bytes:
                raise ValueError('inventory byte budget exceeded')
            payload = payload.decode('utf-8')
        if isinstance(payload, str) and len(payload.encode()) > self.max_bytes:
            raise ValueError('inventory byte budget exceeded')
        raw = []
        links = {}
        if format in {'requirements', 'requirements.txt'}:
            for line in payload.splitlines():
                line = line.split('#', 1)[0].strip()
                if not line:
                    continue
                # Refuse options, URLs, editable code and shell-like lines.
                match = re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9._-]*)(?:==([^\s;]+))?', line)
                if not match:
                    raise ValueError('only exact requirements or bare names supported')
                raw.append(dict(name=match[1], version=match[2] or '', ecosystem='PyPI'))
        elif format in {'poetry', 'uv', 'cargo', 'pyproject'}:
            import tomllib
            data = tomllib.loads(payload)
            if format == 'pyproject':
                for dependency in data.get('project', {}).get('dependencies', []):
                    match = re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9._-]*)(?:==([^\s;]+))?', dependency)
                    if not match:
                        raise ValueError('unresolved project requirement')
                    raw.append(dict(name=match[1], version=match[2] or '', ecosystem='PyPI'))
            else:
                for package in data.get('package', []):
                    raw.append(dict(name=package['name'], version=package.get('version', ''),
                                    ecosystem='crates.io' if format == 'cargo' else 'PyPI'))
        elif format == 'csv':
            mapping = column_mapping or {}
            for row in csv.DictReader(io.StringIO(payload)):
                raw.append({k: row.get(mapping.get(k, k), '') for k in ('id', 'name', 'version', 'ecosystem', 'purl', 'sha256')})
        else:
            data = json.loads(payload) if isinstance(payload, str) else payload
            if len(json.dumps(data).encode()) > self.max_bytes:
                raise ValueError('inventory byte budget exceeded')
            if format == 'cyclonedx':
                if data.get('bomFormat') != 'CycloneDX':
                    raise ValueError('not CycloneDX')
                def components(items):
                    for c in items:
                        if len(raw) >= self.max_components:
                            raise ValueError('component budget exceeded')
                        hashes = [h['content'] for h in c.get('hashes', []) if h.get('alg', '').upper() in {'SHA-256', 'SHA256'}]
                        if len(set(hashes)) > 1:
                            raise ValueError('conflicting checksums')
                        raw.append(dict(id=c.get('bom-ref', ''), name=c.get('name', ''),
                            version=c.get('version', ''), purl=c.get('purl', ''), sha256=next(iter(hashes), '')))
                        components(c.get('components', []))
                components(data.get('components', []))
                links = {d['ref']: tuple(d.get('dependsOn', [])) for d in data.get('dependencies', [])}
            elif format == 'spdx':
                if not data.get('spdxVersion', '').startswith('SPDX-'):
                    raise ValueError('not SPDX JSON')
                for p in data.get('packages', []):
                    purls = [r['referenceLocator'] for r in p.get('externalRefs', []) if r.get('referenceType') == 'purl']
                    hashes = [h['checksumValue'] for h in p.get('checksums', []) if h.get('algorithm', '').upper() in {'SHA256', 'SHA-256'}]
                    if len(set(purls)) > 1 or len(set(hashes)) > 1:
                        raise ValueError('conflicting package identity/checksum')
                    raw.append(dict(id=p['SPDXID'], name=p['name'], version=p.get('versionInfo', ''),
                                    purl=next(iter(purls), ''), sha256=next(iter(hashes), '')))
                for r in data.get('relationships', []):
                    if r.get('relationshipType') == 'DEPENDS_ON':
                        links.setdefault(r['spdxElementId'], []).append(r['relatedSpdxElement'])
            elif format == 'package-lock':
                if 'packages' in data:
                    for path, p in data['packages'].items():
                        if not path:
                            continue
                        name = p.get('name') or path.rsplit('node_modules/', 1)[-1]
                        raw.append(dict(id=path, name=name, version=p.get('version', ''), ecosystem='npm',
                                        dependencies=tuple(p.get('dependencies', {}))))
                else:
                    # npm lockfile v1 recursively describes installed dependency versions.
                    def npm_dependencies(items, parent=''):
                        for name, p in items.items():
                            if len(raw) >= self.max_components:
                                raise ValueError('component budget exceeded')
                            cid = parent+'node_modules/'+name
                            raw.append(dict(id=cid, name=name, version=p.get('version', ''), ecosystem='npm',
                                            dependencies=tuple(p.get('requires', p.get('dependencies', {})))))
                            npm_dependencies(p.get('dependencies', {}), cid+'/')
                    npm_dependencies(data.get('dependencies', {}))
            elif format == 'package.json':
                for name, version in data.get('dependencies', {}).items():
                    # Ranges are declarations, never guessed installed versions.
                    exact = bool(re.fullmatch(r'\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?', version))
                    raw.append(dict(name=name, version=version if exact else '', ecosystem='npm'))
            elif format == 'json':
                raw = data if isinstance(data, list) else data.get('components', [])
            else:
                raise ValueError('unsupported inventory format')
        if len(raw) > self.max_components:
            raise ValueError('component budget exceeded')
        result = []
        declared_ids = {i.get('id') for i in raw if i.get('id')}
        for item in raw:
            name, version = item.get('name', ''), item.get('version', '') or 'UNKNOWN'
            eco, purl = item.get('ecosystem') or ecosystem or 'UNKNOWN', item.get('purl', '')
            if purl:
                pe, pn, pv = purl_identity(purl)
                if eco not in {'UNKNOWN', pe} or version != 'UNKNOWN' and pv and version != pv:
                    raise ValueError('conflicting declared and purl identity')
                # CycloneDX name can omit a namespace; the full purl is authoritative identity data.
                if name and name not in {pn, pn.rsplit('/', 1)[-1]}:
                    raise ValueError('conflicting package name')
                eco, name, version = pe, pn, pv or version
            if not isinstance(name, str) or not name or not isinstance(version, str):
                raise ValueError('package identity required')
            if eco == 'PyPI':
                name = re.sub(r'[-_.]+', '-', name).lower()
            sid = normalize_key('software:'+eco+':'+name)
            rid = normalize_key('release:'+eco+':'+name+'@'+version)
            sha = item.get('sha256', '').lower()
            if sha and not re.fullmatch('[a-f0-9]{64}', sha):
                raise ValueError('invalid SHA256')
            cid = item.get('id') or rid
            deps = tuple(sorted(set(links.get(cid, item.get('dependencies', ())))))
            if format == 'package-lock':
                resolved = []
                for dependency in deps:
                    parent = cid
                    while True:
                        candidate = parent+'/node_modules/'+dependency if parent else 'node_modules/'+dependency
                        if candidate in declared_ids:
                            resolved.append(candidate)
                            break
                        if not parent:
                            resolved.append(normalize_key('package:npm:'+dependency))
                            break
                        parent = parent.rsplit('/node_modules/', 1)[0] if '/node_modules/' in parent else ''
                deps = tuple(sorted(set(resolved)))
            result.append(InventoryComponent(cid, sid, rid, name, eco, version, purl, sha, deps,
                                            installed_confirmed, identity_verified))
        if len({i.component_id for i in result}) != len(result):
            raise ValueError('duplicate component ID')
        return tuple(result)

    def assess(self, component, records, *, scope, now):
        return assess_vulnerabilities(component.software_id, component.version,
                ecosystem=component.ecosystem, package_name=component.name, records=records,
                scope=scope, now=now, package_identity_verified=component.identity_verified)
