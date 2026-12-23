import tempfile
import unittest
from pathlib import Path
import numpy as np
import app

class TestStudio(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr,app,'DATA',app.DATA)
        self.addCleanup(setattr,app,'OUT',app.OUT)
        app.DATA=Path(tmp.name)
        app.OUT=app.DATA/'exports'
        self.im=app.read_image(app.STATIC/'demo.png')

    def import_frame(self,i):
        self.im[0,0]=i
        return app.load(app.ingest(app.encode(self.im),'game-'+str(i))['id'])

    def test_validation(self):
        self.assertEqual(app.ingest(app.encode(self.im),'trial')['id'],'demo')
        rec=self.import_frame(1)
        self.assertTrue(app.ingest(app.encode(self.im),'other')['duplicate'])
        self.assertEqual(len(app.records()),1)
        rec['ready']=True
        with self.assertRaises(ValueError): app.update(rec)
        with self.assertRaises(ValueError): app.export()
        for b in rec['boxes']: b.update(tile='5s',ok=True)
        with self.assertRaises(ValueError): app.update(rec)

    def test_export(self):
        for i in (1,2):
            rec=self.import_frame(i)
            self.assertEqual(len(rec['boxes']),18)
            for b in rec['boxes']: b['ok']=True
            rec['ready']=True
            app.update(rec)
        self.import_frame(3)
        result=app.export()
        self.assertEqual(result['tiles'],36)
        self.assertEqual(result['validation'],['game-2'])
        p=next(app.OUT.iterdir())
        for split in ('train','val'):
            self.assertEqual(len(list((p/'classification'/split).glob('*/*.png'))),18)
            fmt=next((p/'detection'/'labels'/split).glob('*.txt')).read_text()
            self.assertEqual(len(fmt.splitlines()),18)
            for row in fmt.splitlines():
                rot,*coords=row.split()
                self.assertIn(int(rot),range(4))
                self.assertTrue(all(0<=float(v)<=1 for v in coords))
        b=rec['boxes'][-1]
        original=self.im[b['y']:b['y']+b['h'],b['x']:b['x']+b['w']]
        out=app.read_image(next((p/'classification'/'val'/'C').glob('*.png')))
        np.testing.assert_array_equal(out,np.rot90(original,1))

if __name__=='__main__':
    unittest.main()
