import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch
from local_live import ace_extract

class ProviderFallbackTests(unittest.TestCase):
    def test_uses_second_host_when_first_provider_missing(self):
        responses=[subprocess.CompletedProcess([],1,b'',b'PQ_PROVIDER_MISSING'),subprocess.CompletedProcess([],0,b'PQ_PROVIDER=Microsoft.Jet.OLEDB.4.0',b'')]
        with patch('local_live.access_hosts',return_value=['host64','host32']),patch('local_live.subprocess.run',side_effect=responses) as run:
            result=ace_extract(Path('test.mdb'),Path('output.json'))
            self.assertIn('Microsoft.Jet.OLEDB.4.0',result)
            self.assertEqual(run.call_args_list[1].args[0][0],'host32')
    def test_missing_provider_is_short_actionable_message(self):
        missing=subprocess.CompletedProcess([],1,b'',b'PQ_PROVIDER_MISSING')
        with patch('local_live.access_hosts',return_value=['host64','host32']),patch('local_live.subprocess.run',return_value=missing):
            with self.assertRaisesRegex(RuntimeError,'Access Runtime'):ace_extract(Path('test.mdb'),Path('output.json'))
    def test_real_database_error_is_not_reported_as_missing_driver(self):
        bad=subprocess.CompletedProcess([],1,b'',b'PQ_DATABASE_OPEN_FAILED: database locked')
        with patch('local_live.access_hosts',return_value=['host64']),patch('local_live.subprocess.run',return_value=bad):
            with self.assertRaisesRegex(RuntimeError,'อ่านไฟล์ Access ไม่สำเร็จ'):ace_extract(Path('test.mdb'),Path('output.json'))

if __name__=='__main__':unittest.main()
