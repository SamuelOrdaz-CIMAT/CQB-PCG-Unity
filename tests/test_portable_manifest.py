"""Unity caches must not change the recorded identity of delivered source."""
from pathlib import Path
import tempfile
import unittest
from utils.run_manifest import _source_fingerprint

class PortableManifestTests(unittest.TestCase):
    def test_unity_generated_folders_do_not_enter_source_fingerprint(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);assets=root/'unity/CQBFlow/Assets';assets.mkdir(parents=True)
            (assets/'Keep.cs').write_text('// delivered code',encoding='utf8')
            baseline=_source_fingerprint(root)
            for folder in ['Library','TEMP','Obj','Logs','Build','Builds','UserSettings','DesktopEvidence']:
                p=assets.parent/folder;p.mkdir();(p/'Ignore.cs').write_text('// generated cache',encoding='utf8')
            self.assertEqual(_source_fingerprint(root),baseline)
            self.assertEqual([r['path'] for r in baseline['files']],['unity/CQBFlow/Assets/Keep.cs'])

if __name__=='__main__':unittest.main()
