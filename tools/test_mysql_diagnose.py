import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('mysql_diagnose', Path(__file__).with_name('mysql-diagnose.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class DiagnoseTests(unittest.TestCase):
    def test_failure_preserves_error_code_without_password(self):
        class AuthError(Exception):
            pass
        with patch.object(module.pymysql, 'connect', side_effect=AuthError(1045, 'Access denied secret-pass')):
            result = module.probe('localhost', 'root', 'secret-pass')
        self.assertIn('1045', result)
        self.assertNotIn('secret-pass', result)

    def test_missing_saved_password_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'settings.json').write_text('{}', encoding='utf8')
            result = module.diagnose(Path(folder))
        self.assertIn('mysql-password.dpapi', result)
        self.assertIn('NOT FOUND', result)


if __name__ == '__main__':
    unittest.main()
