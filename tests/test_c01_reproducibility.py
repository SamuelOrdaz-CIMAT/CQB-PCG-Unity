"""Meaningful release regressions for geometry diversity and immutable runs."""
import argparse
import tempfile
import unittest
from pathlib import Path
from tools.c01_study import geometry_fingerprint,freeze

class C01ReproducibilityTests(unittest.TestCase):
    def test_geometry_identity_ignores_order_but_detects_changed_opening(self):
        a=dict(rooms=[dict(id=1,x=0,y=0,w=4,h=5),dict(id=2,x=5,y=0,w=4,h=5)],corridors=[],
               doors=[dict(id='a',x=4,y=2,axis='y',width=.813,height=2.1,room_ids=[1,'C:0'])])
        import copy
        b=copy.deepcopy(a);b['rooms'].reverse();b['doors'][0].update(id='other',room_ids=['C:0',1])
        self.assertEqual(geometry_fingerprint(a),geometry_fingerprint(b))
        b['doors'][0]['width']=1.1
        self.assertNotEqual(geometry_fingerprint(a),geometry_fingerprint(b))

    def test_freeze_refuses_to_overwrite_existing_results(self):
        with tempfile.TemporaryDirectory() as name:
            out=Path(name);sentinel=out/'result.json';sentinel.write_text('recorded evidence')
            with self.assertRaises(SystemExit):freeze(argparse.Namespace(output=out,seeds=30,seed_start=2000))
            self.assertEqual(sentinel.read_text(),'recorded evidence')

if __name__=='__main__':unittest.main()
