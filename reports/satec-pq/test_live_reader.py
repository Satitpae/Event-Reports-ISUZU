import tempfile
import unittest
from pathlib import Path
from local_live import Reader

class ReaderTests(unittest.TestCase):
    def test_change_failure_retry_and_last_good_page(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            root=Path(folder);source=root/'meter.mdb';source.write_bytes(b'first')
            calls=[]
            def extract(snapshot,output):
                calls.append(snapshot.read_bytes());output.write_text('[]',encoding='utf8')
            def build(database,snapshot,output):output.write_text(snapshot.read_text(),encoding='utf8')
            reader=Reader(source,root/'runtime',extract,build,settle_seconds=0)
            self.assertTrue(reader.scan());self.assertEqual(reader.page.read_text(),'first')
            self.assertFalse(reader.scan());self.assertEqual(len(calls),1)
            old_revision=reader.status()['revision'];source.write_bytes(b'second')
            def failed(*args):raise RuntimeError('database busy')
            reader.extract=failed
            with self.assertLogs(level='ERROR'):self.assertFalse(reader.scan())
            self.assertEqual(reader.page.read_text(),'first')
            self.assertEqual(reader.status()['revision'],old_revision)
            self.assertEqual(reader.status()['state'],'error')
            reader.extract=extract
            self.assertTrue(reader.scan());self.assertEqual(reader.page.read_text(),'second')

    def test_source_changes_during_read_is_not_published(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            root=Path(folder);source=root/'meter.mdb';source.write_bytes(b'first')
            def extract(snapshot,output):
                output.write_text('[]');source.write_bytes(b'changed while reading')
            def build(*args):self.fail('must not build an unstable snapshot')
            reader=Reader(source,root/'runtime',extract,build,settle_seconds=0)
            with self.assertLogs(level='ERROR'):self.assertFalse(reader.scan())
            self.assertFalse(reader.page.exists())
            self.assertEqual(reader.status()['state'],'error')

    def test_updated_renderer_rebuilds_unchanged_database(self):
        import json
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            root=Path(folder);source=root/'meter.mdb';source.write_bytes(b'unchanged')
            def extract(snapshot,output):output.write_text('[]')
            def build(database,snapshot,output):output.write_text('new page')
            reader=Reader(source,root/'runtime',extract,build,settle_seconds=0)
            self.assertTrue(reader.scan())
            saved=json.loads((reader.runtime/'state.json').read_text(encoding='utf8'));saved['renderer_revision']='old version'
            (reader.runtime/'state.json').write_text(json.dumps(saved),encoding='utf8')
            replacement=Reader(source,root/'runtime',extract,build,settle_seconds=0)
            self.assertTrue(replacement.scan())

if __name__=='__main__':unittest.main()
