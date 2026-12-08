"""Admission stays closed until official runtime capabilities are demonstrated."""
import json
from pathlib import Path
import stat
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import workbuddy_harness_admission as admission


class HarnessAdmissionTests(unittest.TestCase):
    def sources(self):
        return dict(zip(admission.FILES, (
            'requireSignature:!j verifyBeforeActivate: EXTENSION_SIGNATURE_REQUIRED '
            'verification?.status===`verified`',
            'WORKBUDDY_ENABLE_LOCAL_HARNESS_SESSION_TRANSPORT connectLocalHarness '
            'HarnessExternalAuthority '
            'local sessions use the daemon Harness; CLI prewarm pool is not started',
            'session:create session:setModel session:destroy session:cancel')))

    def test_public_contract_never_confers_runtime_permission(self):
        result = admission.assess({'version': '5.12.3'}, self.sources())
        self.assertEqual(result['code'], 'official_harness_admission_required')
        self.assertFalse(result['ready'])
        self.assertFalse(result['model_called'])
        self.assertFalse(result['session_created'])
        self.assertEqual(set(result['runtime_capabilities'].values()), {'unverified'})

    def test_changed_contract_is_unverified_instead_of_implicitly_supported(self):
        for name in admission.FILES:
            sources = self.sources()
            sources[name] = 'new contract'
            result = admission.assess({'version': '5.12.3'}, sources)
            self.assertEqual(result['code'], 'harness_contract_unverified')
            self.assertFalse(result['ready'])

    def test_other_versions_do_not_inherit_harness_contract(self):
        for version in ('5.9.3', '5.12.4'):
            result = admission.assess({'version': version}, {})
            self.assertEqual(result['code'], 'harness_version_unreviewed')
            self.assertFalse(result['ready'])

    def archive(self, folder, entry, payload=b'public source'):
        index = json.dumps({'files': {'main': {'files': {'server.js': entry}}}}).encode()
        path = folder / 'app.asar'
        header_size = (8 + len(index) + 3) // 4 * 4
        path.write_bytes(struct.pack('<4I', 4, header_size, header_size - 4, len(index)) +
                         index + b'\0' * (header_size - 8 - len(index)) + payload)
        return path

    def test_packed_public_source_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.archive(Path(directory), {'size': 13, 'offset': '0'})
            self.assertEqual(admission.read_public_source(path, 'main/server.js'), 'public source')
            with self.assertRaisesRegex(ValueError, 'allowlist'):
                admission.read_public_source(path, '../auth.json')

    def test_unpacked_source_uses_declared_public_path(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            path = self.archive(folder, {'size': 13, 'unpacked': True}, b'')
            source = folder / 'app.asar.unpacked/main/server.js'
            source.parent.mkdir(parents=True)
            source.write_bytes(b'public source')
            self.assertEqual(admission.read_public_source(path, 'main/server.js'), 'public source')
            source.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'changed size'):
                admission.read_public_source(path, 'main/server.js')

    def test_invalid_archive_offsets_and_sizes_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            for entry in ({'size': 13, 'offset': '-1'}, {'size': 13, 'offset': '99999'},
                          {'size': admission.MAX_SOURCE + 1, 'offset': '0'}):
                path = self.archive(Path(directory), entry)
                with self.assertRaises(ValueError):
                    admission.read_public_source(path, 'main/server.js')

    def test_unpacked_root_and_parent_reparse_points_are_rejected_before_read(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            path = self.archive(folder, {'size': 13, 'unpacked': True}, b'')
            source = folder / 'app.asar.unpacked/main/server.js'
            source.parent.mkdir(parents=True)
            source.write_bytes(b'public source')
            lstat = Path.lstat
            for target in (source.parent.parent, source.parent):
                def attributes(p):
                    if p == target:
                        return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
                    return lstat(p)
                with patch.object(Path, 'lstat', attributes), \
                        patch.object(Path, 'read_bytes', side_effect=AssertionError('must not read')):
                    with self.assertRaisesRegex(ValueError, 'reparse point'):
                        admission.read_public_source(path, 'main/server.js')

    def test_malformed_index_nodes_and_outer_header_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for node in ([], {'files': []}, {'files': {'main': []}}):
                index = json.dumps(node).encode()
                header_size = (8 + len(index) + 3) // 4 * 4
                path = folder / 'app.asar'
                path.write_bytes(struct.pack('<4I', 4, header_size, header_size - 4, len(index)) +
                                 index + b'\0' * (header_size - 8 - len(index)))
                with self.assertRaisesRegex(ValueError, 'ASAR index'):
                    admission.read_public_source(path, 'main/server.js')
            path = self.archive(folder, {'size': 13, 'offset': '0'})
            before = path.read_bytes()
            for offset in (0, 8):
                changed = bytearray(before)
                struct.pack_into('<I', changed, offset, 0)
                path.write_bytes(changed)
                with self.assertRaisesRegex(ValueError, 'ASAR index'):
                    admission.read_public_source(path, 'main/server.js')

    def test_changed_fingerprint_never_claims_runtime_capabilities(self):
        before = admission.assess({'version': '5.12.3'}, self.sources())
        after = admission.assess({'version': '5.12.3'},
                                 {name: text + '\n// update' for name, text in self.sources().items()})
        self.assertNotEqual(before['evidence'], after['evidence'])
        self.assertEqual(after['runtime_capabilities'], before['runtime_capabilities'])
        self.assertFalse(after['ready'])

    def test_probe_uses_product_validation_and_only_allowlisted_sources(self):
        info = {'home': '/product', 'version': '5.12.3'}
        sources = self.sources()
        with patch.object(admission.wb, 'installation', return_value=info) as installation, \
                patch.object(admission, 'read_public_source', side_effect=lambda _, n: sources[n]) as read:
            result = admission.probe('/explicit-product')
        installation.assert_called_once_with('/explicit-product')
        self.assertEqual([call.args[1] for call in read.call_args_list], list(admission.FILES))
        self.assertEqual(len(result['evidence']), 3)


if __name__ == '__main__':
    unittest.main()
