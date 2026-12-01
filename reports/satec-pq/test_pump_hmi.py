import unittest
from unittest.mock import patch
from pump_hmi import build_pumps, read_pump_signals


class PumpHmiTests(unittest.TestCase):
    def test_exact_mapping_and_polarity(self):
        pumps = build_pumps({1: -1, 2: -1, 4: 1, 5: -1, 7: -1, 8: 1}, True)
        self.assertEqual([p['state'] for p in pumps], ['standby', 'running', 'overload'])
        self.assertEqual([(p['runChannel'], p['overloadChannel']) for p in pumps], [(1,2),(4,5),(7,8)])
        self.assertTrue(all(p['discharge'] is None for p in pumps))

    def test_overload_priority_and_uncertain_inputs(self):
        self.assertEqual(build_pumps({1: 1, 2: 1}, True)[0]['state'], 'overload')
        for signals in ({1: 1}, {1: -1, 2: 0}, {1: 'bad', 2: -1}, {}):
            self.assertEqual(build_pumps(signals, True)[0]['state'], 'unknown')
        self.assertTrue(all(p['state']=='unknown' for p in build_pumps({1:1,2:-1}, False)))

    def test_only_installed_channels_read(self):
        with patch('pump_hmi.read_value', return_value='-1') as read:
            result = read_pump_signals('server', 1001)
        self.assertEqual(set(result), {1,2,4,5,7,8})
        self.assertEqual([call.args[-1] for call in read.call_args_list],
                         ['P1!I/O 1','P1!I/O 2','P1!I/O 4','P1!I/O 5','P1!I/O 7','P1!I/O 8'])


if __name__ == '__main__':
    unittest.main()
