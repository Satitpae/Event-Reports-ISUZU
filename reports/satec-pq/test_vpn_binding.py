import unittest
from pathlib import Path
from desktop_pq import engine_command
from local_live import validate_bind_host

class VpnTests(unittest.TestCase):
    def test_private_vpn_address_accepted(self):
        self.assertEqual(validate_bind_host('100.90.187.122'),'100.90.187.122')
        self.assertEqual(validate_bind_host('127.0.0.1'),'127.0.0.1')
    def test_unrestricted_and_invalid_addresses_rejected(self):
        for host in ['0.0.0.0','bad host','224.1.1.1','::']:
            with self.assertRaises(ValueError):validate_bind_host(host)
    def test_selected_host_forwarded_to_engine(self):
        command=engine_command(Path('test.mdb'),5100,Path('runtime'),host='100.90.187.122')
        self.assertEqual(command[command.index('--host')+1],'100.90.187.122')

if __name__=='__main__':unittest.main()
