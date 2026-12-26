import json
import sqlite3
import unittest
import zipfile
import hashlib
from pathlib import Path
from dictionary import key, render

class DictionaryTests(unittest.TestCase):
    def test_paradigms(self):
        asset = Path('app/src/main/assets/paradigms.db')
        with zipfile.ZipFile('app/build/outputs/apk/debug/app-debug.apk') as apk:
            self.assertEqual(hashlib.sha256(apk.read('assets/paradigms.db')).digest(),
                             hashlib.sha256(asset.read_bytes()).digest())
        db = sqlite3.connect(asset.resolve().as_uri()+'?mode=ro',uri=True)
        self.addCleanup(db.close)
        self.assertEqual(db.execute('PRAGMA integrity_check').fetchone(), ('ok',))
        def sections(title,idx=0):
            data, = db.execute('SELECT data FROM paradigms WHERE title=? AND idx=?',(title,idx)).fetchone()
            return dict(json.loads(data))
        self.assertEqual(sections('rosa')['Cases'][0][2],['Genitive','rosae','rosārum'])
        self.assertEqual(sections('rex')['Cases'][0][2][1],'rēgis')
        self.assertEqual(sections('bonus')['Feminine'][0][1][1],'bona')
        self.assertIn('Cases',sections('bonus',1))
        amo = sections('amo')
        self.assertEqual(amo['Indicative · active'][0][1],['1st','amō','amāmus'])
        self.assertIn('amātus sum',str(amo['Indicative · passive']))
        self.assertIn('amāre',str(amo['Non-finite forms']))
        self.assertIn('tulī',str(sections('fero')))
        self.assertNotIn('Indicative · passive',sections('sum'))
        self.assertIn('sunt',str(sections('sum')))

        expected = {
            'rosa':'First declension', 'bellum':'Second declension',
            'rex':'Third declension', 'manus':'Fourth declension', 'dies':'Fifth declension',
            'bonus':'First and second declension', 'amo':'First conjugation',
            'video':'Second conjugation', 'rego':'Third conjugation', 'audio':'Fourth conjugation',
            'capio':'Third (-iō variant) conjugation',
            'facio':'Third (-iō variant) conjugation, suppletive',
            'fero':'Third conjugation, suppletive', 'sum':'Irregular conjugation, suppletive',
            'loquor':'Third conjugation, deponent',
        }
        for title,name in expected.items():
            with self.subTest(title=title):
                self.assertIn((name,),db.execute('SELECT caption FROM paradigms WHERE title=?',(title,)).fetchall())

    def test_normalization(self):
        self.assertEqual(key('AMĀVĪ'), 'amavi')
        self.assertEqual(key('Cæsar'), 'caesar')

    def test_senses(self):
        self.assertEqual(render('{{lb|la|poetic}} [[love|loved]]'), ['(poetic) loved'])
        self.assertEqual(render('{{infl of|la|amō||1|s|perf|actv|indc}}'),
                         ['first-person singular perfect active indicative of amō', 'amō'])
        self.assertIsNone(render('{{rfdef|la}}'))

    def test_packaged_dictionary(self):
        asset = Path('app/src/main/assets/latin.db')
        with zipfile.ZipFile('app/build/outputs/apk/debug/app-debug.apk') as apk:
            with apk.open('assets/latin.db') as source:
                self.assertEqual(hashlib.sha256(source.read()).digest(),
                                 hashlib.sha256(asset.read_bytes()).digest())
        db = sqlite3.connect(asset.resolve().as_uri()+'?mode=ro',uri=True)
        self.addCleanup(db.close)
        self.assertEqual(db.execute('PRAGMA integrity_check').fetchone(), ('ok',))
        def lookup(word):
            return json.loads(db.execute('SELECT data FROM words WHERE k=?',(key(word),)).fetchone()[0])
        self.assertEqual(lookup('amavi')[0][2][0][1], 'amō')
        self.assertIn('to love', lookup('amō')[0][2][0][0])
        self.assertEqual({group[0] for group in lookup('amare')}, {'Verb','Adjective','Adverb'})
        self.assertIn('rose',str(lookup('rosa')))
        self.assertIn('war',str(lookup('bellum')))

if __name__ == '__main__':
    unittest.main()
