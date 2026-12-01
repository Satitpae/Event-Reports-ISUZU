import tempfile,unittest,json
from pathlib import Path
from data_store import create_store,query_store
class StoreTests(unittest.TestCase):
 def test_pages_filters_and_wave_payload(self):
  with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
   path=Path(folder)/'data.sqlite'
   rows=[{'DoubleTimeStart':i+1,'StringTimeStart':'10/03/26  10:00:00.000','Category':'Voltage dip' if i%2 else 'Voltage interruption','Phase':'V12','BEventType':1,'BEventSeq':i} for i in range(125)]
   data={'PQ Log':rows,'Event Log':[],'InstrumParams':[{'SerialNumber':1114341}],'Data Log # 1':[{'secret':'unused'}],'CH1_V1 Waveform Log 1':[{'SeriesNo':238,'RecordNo':0,'DoubleTimeStart':1,'Data':'1,2,3','EvtType':1,'EvtSeq':0}]}
   create_store(path,data,'abc')
   first=query_store(path,'pq',{});self.assertEqual(len(first['rows']),50);self.assertEqual(first['total'],125)
   self.assertEqual(query_store(path,'pq',{'page':['3']})['rows'][0]['DoubleTimeStart'],25)
   filtered=query_store(path,'pq',{'category':['Voltage dip']});self.assertEqual(filtered['total'],62);self.assertEqual(filtered['counts']['Voltage dip'],62)
   self.assertEqual(query_store(path,'pq',{'q':["' OR 1=1 --"]})['total'],0)
   meta=query_store(path,'meta',{});self.assertNotIn('Data Log # 1',meta['db']);self.assertNotIn('Data',meta['waves'][0])
   wave=query_store(path,'wave',{'log':['1'],'series':['238']});self.assertEqual(wave['V1'][0]['Data'],'1,2,3')
 def test_invalid_paging_is_bounded(self):
  with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
   path=Path(folder)/'data.sqlite';create_store(path,{'PQ Log':[]},'abc')
   result=query_store(path,'pq',{'size':['999999'],'page':['-4']});self.assertEqual(result['size'],100);self.assertEqual(result['page'],1)
if __name__=='__main__':unittest.main()
