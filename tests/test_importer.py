import io,unittest
import openpyxl
from backend.importer import parse
from backend.domain import clean

class HeaderMappingTests(unittest.TestCase):
 def workbook(self,headers,row):
  w=openpyxl.Workbook();w.active.title='Clients';w.active.append(headers);w.active.append(row)
  out=io.BytesIO();w.save(out);return out.getvalue()
 def test_dac_description_is_encrypted_not_a_phone_ip(self):
  raw=self.workbook(['ردیف','نام و نام خانوادگی','Username','Computer Name','IP Address','Description'],[1,'Test Printer','print','Printer','172.16.20.101','Username=test\nPassword=synthetic-secret'])
  items,warnings=parse(raw)
  client=next(i for i in items if i['kind']=='clients');vault=next(i for i in items if i['kind']=='vault')
  self.assertEqual(client['data']['voip'],'');self.assertEqual(client['data']['ip'],'172.16.20.101')
  self.assertNotIn('synthetic-secret',str(client['data']))
  self.assertIn('synthetic-secret',vault['secret']['notes'])
  self.assertEqual(client['source']['row'],2);self.assertEqual(client['source']['columns']['ip'],'E')
  self.assertTrue(warnings)
  for item in items:clean(item['kind'],item['data'])
 def test_original_rooja_phone_column_remains_supported(self):
  raw=self.workbook(['ردیف','نام و نام خانوادگی','Username','Computer Name','IP Address(PC)','IP Address(VoIP)'],[1,'Test User','test','PC','172.16.20.11','172.16.100.11'])
  items,warnings=parse(raw);self.assertEqual(items[0]['data']['voip'],'172.16.100.11');self.assertFalse(warnings)
 def test_reordered_columns_and_case_spaces(self):
  raw=self.workbook(['Description','IP Address(VoIP)','نام و نام خانوادگی','  ip ADDRESS ','ComputerName','USERNAME'],['Private note','10.0.2.1','Person','10.0.1.1','PC','user'])
  items,_=parse(raw);client=next(i for i in items if i['kind']=='clients')
  self.assertEqual(client['data']['ip'],'10.0.1.1');self.assertEqual(client['data']['voip'],'10.0.2.1')
  self.assertEqual(client['source']['columns']['ip'],'D')
 def test_bad_ip_has_field_specific_error(self):
  from fastapi import HTTPException
  with self.assertRaises(HTTPException) as captured:clean('clients',{'name':'Test','ip':'not-an-ip'})
  self.assertEqual(captured.exception.field,'ip');self.assertNotIn('not-an-ip',captured.exception.detail)
 def test_generic_sheet_and_switch_names_are_not_servers(self):
  from backend.importer import parse_detailed
  w=openpyxl.Workbook();s=w.active;s.title='Sheet1';s.append(['ComputerName','IP Address']);s.append(['ACC-NEW','']);s.append(['alikhah-PC','10.0.0.2']);s.append(['DACP-SW-Core','10.0.0.3'])
  out=io.BytesIO();w.save(out)
  items=parse_detailed(out.getvalue())['items'];self.assertEqual([i['kind'] for i in items],['clients','clients','devices'])
  self.assertEqual(parse_detailed(out.getvalue(),sheet_types={'Sheet1':'servers'})['items'][0]['kind'],'servers')
