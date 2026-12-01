import unittest
from unittest.mock import patch
from pump_hmi import build_pumps, read_pump_signals, STATIONS, build_station, outage_info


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
        self.assertTrue(all(p['state']=='offline' for p in build_pumps({1:1,2:-1}, False)))

    def test_only_installed_channels_read(self):
        with patch('pump_hmi.read_value', return_value='-1') as read:
            result = read_pump_signals('server', 1001)
        self.assertEqual(set(result), {1,2,4,5,7,8})
        self.assertEqual([call.args[-1] for call in read.call_args_list],
                         ['P1!I/O 1','P1!I/O 2','P1!I/O 4','P1!I/O 5','P1!I/O 7','P1!I/O 8'])

    def test_four_stations_and_p03_last_pump_channels(self):
        self.assertEqual([(s['id'],s['count']) for s in STATIONS], [('P01',3),('P02',5),('P03',7),('P04',1)])
        with patch('pump_hmi.read_value', return_value='-1') as read:
            signals=read_pump_signals('server',1001,'PLC_P03',7)
        self.assertEqual(len(signals),14)
        self.assertEqual(read.call_args_list[-1].args,('server',1001,'PLC_P03','P1!I/O 20'))
        self.assertFalse(set(signals)&{3,6,9,12,15,18,21})

    def test_disconnect_does_not_reuse_healthy_signals_or_water(self):
        station=build_station(STATIONS[1],{'WaterLevel_P02':44,'DataDateTime':'old'},
                              {1:1,2:1},False,False,'now')
        self.assertTrue(all(p['state']=='offline' for p in station['pumps']))
        self.assertIsNone(station['waterLevel'])
        self.assertFalse(station['waterOnline'])

    def test_water_device_and_plc_are_independent(self):
        station=build_station(STATIONS[0],{'WaterLevel_P01':26,'DataDateTime':'now'},
                              {1:-1,2:-1},False,True,'now')
        self.assertEqual(station['waterLevel'],26)
        self.assertEqual(station['pumps'][0]['state'],'offline')

    def test_outage_uses_event_start_and_clears_on_recovery(self):
        self.assertEqual(outage_info(False,'2026-12-01 15:39:51',None,'2026-12-01T16:00:00+07:00'),
                         ('2026-12-01 15:39:51','event'))
        self.assertEqual(outage_info(True,'old',{'lostSince':'old'},'now'),(None,None))

    def test_observed_outage_time_is_not_reset_each_poll(self):
        old={'plcOnline':False,'lostSince':'2026-12-01T16:00:00+07:00','lostTimeSource':'observed'}
        self.assertEqual(outage_info(False,None,old,'later'),(old['lostSince'],'observed'))
        self.assertEqual(outage_info(False,None,None,'first'),('first','observed'))


if __name__ == '__main__':
    unittest.main()
