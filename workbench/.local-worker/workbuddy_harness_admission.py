"""Read-only Harness admission evidence; never starts a session or reads auth."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import struct
import sys

import workbuddy_executor as wb


FILES = ('main/daemon-bootstrap.js', 'main/server.js', 'main/contract4.js')
MAX_INDEX = 64 * 1024 * 1024
MAX_SOURCE = 16 * 1024 * 1024


def ordinary_path(path):
    path = Path(os.path.abspath(path))
    for component in (path, *path.parents):
        attributes = component.lstat()
        if stat.S_ISLNK(attributes.st_mode) or getattr(attributes, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Public source path contains a symlink or reparse point')
    return path


def read_public_source(archive, name):
    """Read an allowlisted product file, including ASAR unpacked entries."""
    if name not in FILES:
        raise ValueError('Source is outside the reviewed public-file allowlist')
    archive = ordinary_path(archive)
    with archive.open('rb') as stream:
        header = stream.read(16)
        if len(header) != 16:
            raise ValueError('Invalid ASAR header')
        outer_size, header_size, payload_size, index_size = struct.unpack('<4I', header)
        if (outer_size != 4 or not 0 < index_size <= MAX_INDEX or header_size % 4 or
                payload_size != header_size - 4 or
                not index_size + 8 <= header_size <= index_size + 11):
            raise ValueError('Invalid ASAR index size')
        data = json.loads(stream.read(index_size))
        if not isinstance(data, dict):
            raise ValueError('Invalid ASAR index structure')
        entries = data.get('files')
        for part in PurePosixPath(name).parts:
            if not isinstance(entries, dict) or not isinstance(entries.get(part), dict):
                raise ValueError('Invalid ASAR index node')
            entry = entries[part]
            if 'link' in entry:
                raise ValueError('ASAR public source links are not allowed')
            entries = entry.get('files', {})
        size = entry.get('size')
        if type(size) is not int or not 0 < size <= MAX_SOURCE:
            raise ValueError('Invalid public source size')
        if entry.get('unpacked'):
            base = ordinary_path(archive.with_name(archive.name + '.unpacked'))
            source = ordinary_path(base.joinpath(*PurePosixPath(name).parts))
            if source.stat().st_size != size:
                raise ValueError('Unpacked source changed size')
            data = source.read_bytes()
        else:
            value = entry.get('offset')
            if not isinstance(value, str) or not value.isascii() or not value.isdecimal():
                raise ValueError('Invalid public source offset')
            offset = int(value)
            start = 8 + header_size + offset
            if offset < 0 or start + size > archive.stat().st_size:
                raise ValueError('Public source exceeds ASAR bounds')
            stream.seek(start)
            data = stream.read(size)
        if len(data) != size:
            raise ValueError('Truncated public source')
        return data.decode('utf-8')


def assess(info, sources):
    """Static facts cannot confer extension grants or prove runtime readiness."""
    result = {
        'version': 1, 'product_version': info['version'], 'ready': False,
        'state': 'blocked', 'code': 'harness_contract_unverified',
        'model_called': False, 'task_dispatched': False, 'session_created': False,
        'auth_read': False, 'configuration_changed': False,
        'runtime_capabilities': {
            key: 'unverified' for key in ('official_extension_loading', 'session_permissions',
                'model_catalog', 'owned_session_lifecycle', 'project_tool_guard', 'cleanup')
        },
        'evidence': [],
    }
    if info['version'] != '5.12.3':
        result['code'] = 'harness_version_unreviewed'
        return result
    for name in FILES:
        source = sources[name]
        result['evidence'].append({'file': name,
            'sha256': hashlib.sha256(source.encode('utf-8')).hexdigest()})
    bootstrap, server, contract = (sources[name] for name in FILES)
    markers = {
        'production_signature_gate': all(text in bootstrap for text in (
            'requireSignature:!j', 'verifyBeforeActivate:', 'EXTENSION_SIGNATURE_REQUIRED',
            'verification?.status===`verified`')),
        'host_owned_harness': all(text in server for text in (
            'WORKBUDDY_ENABLE_LOCAL_HARNESS_SESSION_TRANSPORT',
            'local sessions use the daemon Harness; CLI prewarm pool is not started',
            'connectLocalHarness', 'HarnessExternalAuthority')),
        'session_channel_names_present': all(text in contract for text in (
            'session:create', 'session:setModel', 'session:destroy', 'session:cancel')),
    }
    result['static_facts'] = markers
    if all(markers.values()):
        result['code'] = 'official_harness_admission_required'
    result['next_step'] = (
        'Verify an officially supported loading/signing channel and host-granted owned-session '
        'capabilities. Static channel names are not permission. Do not enable unsigned switches, '
        'copy credentials, submit a prompt, or mark the executor ready.')
    return result


def probe(home):
    info = wb.installation(home)
    if info['version'] != '5.12.3':
        return assess(info, {})
    archive = Path(info['home']) / 'resources/app.asar'
    return assess(info, {name: read_public_source(archive, name) for name in FILES})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', help='Explicit WorkBuddy installation; defaults to workbench config')
    args = parser.parse_args()
    try:
        home = args.home
        if home is None:
            import workbuddy_worker
            home = workbuddy_worker.configuration()['home']
        result = probe(home)
    except (OSError, ValueError, KeyError, TypeError, struct.error) as error:
        result = {'ready': False, 'state': 'blocked', 'code': 'harness_probe_failed',
                  'error': str(error), 'model_called': False, 'task_dispatched': False}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2  # Admission is unproven; never a successful runtime check.


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
