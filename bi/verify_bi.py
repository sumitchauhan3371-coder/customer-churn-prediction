"""Cross-check BI packages without installing desktop apps. No DAX or VizQL runtime required."""
import base64
import csv
import io
import json
import re
import sqlite3
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
PBI = ROOT/'PowerBI'
REPORT = PBI/'Switchboard.Report'
SEMANTIC = PBI/'Switchboard.SemanticModel'


def obj(p):
    return json.loads(p.read_text(encoding='utf-8'))


def rectangles(seq, width, height):
    areas=[]
    for x,y,w,h in seq:
        assert 0<=x<x+w<=width and 0<=y<y+h<=height, (x,y,w,h)
        for a,b,c,d in areas:
            assert (x+w<=a or x>=c or y+h<=b or y>=d),(x,y,w,h,a,b,c,d)
        areas.append((x,y,x+w,y+h))


class Verify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables={t['name']:t for t in obj(SEMANTIC/'model.bim')['model']['tables']}
        query=cls.tables['Scores']['partitions'][0]['source']['expression']
        pieces=re.findall('"([A-Za-z0-9+/=]+)"',query[1])
        cls.binary=base64.b64decode(''.join(pieces),validate=True)
        with ZipFile(ROOT/'Tableau/Switchboard.twbx') as z:
            assert z.testzip() is None
            cls.book=ET.fromstring(z.read('Switchboard.twb'))
            path=cls.book.find(".//connection[@class='textscan']")
            cls.csv=z.read(path.get('directory')+'/'+path.get('filename'))
        cls.rows=list(csv.DictReader(io.StringIO(cls.csv.decode('utf8'))))
        db=sqlite3.connect((ROOT.parent/'outputs/churn.sqlite').as_uri()+'?mode=ro',uri=True)
        db.row_factory=sqlite3.Row
        cls.source=db.execute('SELECT * FROM holdout ORDER BY probability DESC, customer_id').fetchall()
        db.close()

    def test_data(self):
        self.assertEqual(self.binary,self.csv)
        header=list(self.rows[0])
        self.assertEqual(header,[c['name'] for c in self.tables['Scores']['columns']])
        self.assertEqual(header,[c.get('name') for c in self.book.findall('.//relation/columns/column')])
        self.assertEqual(len(self.rows),len(self.source))
        total=sum(s['churn'] for s in self.source)
        found=0
        for i,(r,s) in enumerate(zip(self.rows,self.source),1):
            found+=s['churn']
            self.assertEqual(r['Customer'],s['customer_id'])
            self.assertEqual(int(r['Priority']),i)
            self.assertAlmostEqual(float(r['Risk']),s['probability'],places=12)
            self.assertEqual(int(r['Churn']),s['churn'])
            self.assertEqual(r['Outcome'],'Churned' if s['churn'] else 'Stayed')
            self.assertEqual(r['Band'],s['risk_band'])
            self.assertEqual(r['Plan'],'Contract' if s['plan_code']==2 else 'Pay as you go')
            self.assertEqual(r['Complaint'],'Yes' if s['complaint'] else 'No')
            self.assertAlmostEqual(float(r['Cumulative']),found/total)
            self.assertAlmostEqual(float(r['RandomShare']),i/len(self.rows))
            for label,col in [('Tenure','tenure_months'),('Calls','calls'),('Messages','sms'),
                              ('FailedCalls','failed_calls'),('DistinctNumbers','distinct_numbers'),
                              ('ChargeBand','charge_band'),('CallSeconds','call_seconds')]:
                self.assertEqual(int(r[label]),s[col])

    def test_limit_reference(self):
        expr=self.tables['Capacity']['partitions'][0]['source']['expression'][1]
        limits=list(map(int,re.findall(r'\{(\d+)\}',expr)))
        self.assertIn(100,limits)
        self.assertEqual(limits[-1],len(self.rows))
        param=self.book.find("./datasources/datasource[@name='Parameters']/column")
        self.assertEqual(int(param.get('value')),100)
        domain=param.find('range')
        self.assertEqual((int(domain.get('min')),int(domain.get('max'))),(1,len(self.rows)))
        captured=sum(s['churn'] for s in self.source)
        for n in range(1,len(self.rows)+1):
            hits=sum(int(r['Churn']) for r in self.rows[:n])
            self.assertEqual(hits,sum(r['churn'] for r in self.source[:n]))
            self.assertAlmostEqual(hits/captured,float(self.rows[n-1]['Cumulative']))
            if n in limits:
                self.assertAlmostEqual((hits/n)/(captured/len(self.rows)),
                                       float(self.rows[n-1]['Cumulative'])/float(self.rows[n-1]['RandomShare']))
        self.assertEqual(sum(int(r['Churn']) for r in self.rows[:100]),73)
        self.assertEqual(sum(int(r['Churn']) for r in self.rows[:50]),49)

    def test_power_bi(self):
        project=obj(PBI/'Switchboard.pbip')
        self.assertEqual((PBI/project['artifacts'][0]['report']['path']).resolve(),REPORT.resolve())
        model_path=obj(REPORT/'definition.pbir')['datasetReference']['byPath']['path']
        self.assertEqual((REPORT/model_path).resolve(),SEMANTIC.resolve())
        self.assertEqual(obj(SEMANTIC/'definition.pbism')['version'],'1.0')
        folder=REPORT/'definition'
        doc=obj(folder/'report.json')
        for package in doc['resourcePackages']:
            for item in package['items']:
                self.assertTrue((REPORT/'StaticResources'/package['name']/item['path']).is_file())
        fields={t:{'Measure':{x['name'] for x in info.get('measures',[])},
                   'Column':{x['name'] for x in info['columns']}} for t,info in self.tables.items()}
        for tab in self.tables.values():
            for m in tab.get('measures',[]):
                for entity,key in re.findall(r'(\w*)\[([^\]]+)\]',m['expression']):
                    self.assertIn(key,fields[entity or 'Scores']['Column' if entity else 'Measure'])
        order=obj(folder/'pages/pages.json')
        self.assertEqual(len(order['pageOrder']),2)
        self.assertIn(order['activePageName'],order['pageOrder'])
        for key in order['pageOrder']:
            pg=folder/'pages'/key
            page=obj(pg/'page.json')
            self.assertEqual(page['name'],key)
            positions=[]
            visuals=set()
            for file in pg.glob('visuals/*/visual.json'):
                v=obj(file)
                self.assertEqual(v['name'],file.parent.name)
                visuals.add(v['name'])
                positions.append(tuple(v['position'][s] for s in ['x','y','width','height']))
                for role in v['visual'].get('query',{}).get('queryState',{}).values():
                    for entry in role['projections']:
                        kind,f=next(iter(entry['field'].items()))
                        tab=f['Expression']['SourceRef']['Entity']
                        self.assertIn(f['Property'],fields[tab][kind])
            self.assertGreaterEqual(len(visuals),7)
            for link in page.get('visualInteractions',[]):
                self.assertTrue({link['source'],link['target']}<=visuals)
            rectangles(positions,page['width'],page['height'])

    def test_tableau(self):
        book=self.book
        ds=book.find("./datasources/datasource[@caption='Customer scores']")
        definitions={c.get('name') for c in ds.findall('column')}
        sheets={s.get('name') for s in book.findall('./worksheets/worksheet')}
        self.assertEqual(len(sheets),16)
        for sheet in book.findall('./worksheets/worksheet'):
            deps=sheet.find(".//datasource-dependencies[@datasource='"+ds.get('name')+"']")
            cols={c.get('name') for c in deps.findall('column')}
            self.assertTrue(cols<=definitions)
            for calc in deps.findall('column/calculation'):
                used=set(re.findall(r'\[[^\]]+\]',calc.get('formula')))
                self.assertFalse(used-cols-{'[Parameters]','[Parameter 1]'})
            attrs=set()
            for c in deps.findall('column-instance'):
                self.assertIn(c.get('column'),cols)
                attrs.add('['+ds.get('name')+'].'+c.get('name'))
            for channel in sheet.findall('.//encodings/*'):
                self.assertIn(channel.get('column'),attrs)
            for address in ('table/rows','table/cols'):
                for ref in re.findall(r'\[[^\]]+\]\.\[[^\]]+\]',sheet.findtext(address)):
                    self.assertIn(ref,attrs)
        dashboards=book.findall('./dashboards/dashboard')
        self.assertEqual(len(dashboards),2)
        for dash in dashboards:
            zones=dash.findall('./zones/zone/zone')
            rectangles([tuple(int(z.get(k)) for k in 'xywh') for z in zones],100000,100000)
            self.assertTrue({z.get('name') for z in zones if z.get('name')}<=sheets)


if __name__=='__main__':
    unittest.main(verbosity=2)
