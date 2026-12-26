"""Offline regression: synthetic records only; public reconciliation values are explicit."""
import sys,sqlite3,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from flow_rank import calc,generate,seed,ensure,nav_pages,eligible,core_codes,EXTENDED
from unittest.mock import patch

class Flow(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.executescript('CREATE TABLE shares(date TEXT,code TEXT,name TEXT,exch TEXT,shares_yi REAL,PRIMARY KEY(date,code));CREATE TABLE kline(date TEXT,code TEXT,close REAL,vwap REAL,amount_yi REAL,PRIMARY KEY(date,code));')
    def add(self,c,p,v,name=None):
        for d,x in [('2026-12-24',p),('2026-12-25',v)]:
            if x is not None:self.db.execute('INSERT INTO shares VALUES(?,?,?,?,?)',(d,c,name or c,'SH' if c.startswith('5') else 'SZ',x))
    def test_reconciliation(self):
        # Synthetic reconstruction of share changes verified on user's published page.
        for c,prev,delta,_ in [('510330',233.9485,18.279,75.88),('159915',636.8745,14.69,32.39),('510300',678.0289,3.438,13.68),('560010',73.3262,4.32,10.71),('159952',180.2798,2.193,2.94),('159977',72.9787,1.92,2.20),('588060',114.07,102,79.95)]:
            self.add(c,prev,prev+delta)
        seed(self.db);r=generate(self.db)
        by={x['code']:x for x in r['rows']}
        for c,v in {'510330':75.88,'159915':32.39,'510300':13.68,'560010':10.71,'159952':2.94,'159977':2.20,'588060':79.95}.items():
            self.assertEqual(round(by[c]['flow'],2),v)
        self.assertFalse(by['588060']['pending'])
        self.assertEqual(len(core_codes()),18)
        self.assertEqual(len(EXTENDED),2)
        self.assertIsNone(r['history'][-1]['core'][0][0])
    def test_missing_pending(self):
        self.add('588060',114.07,220)
        self.add('159530',10,10)
        self.add('562500',None,7)
        self.add('515000',20,21)
        self.add('516000',20,21)
        self.add('517000',20,21)
        ensure(self.db)
        self.db.execute("INSERT INTO nav_daily VALUES('2026-12-24','515000',2,'old')")
        self.db.execute("INSERT INTO nav_daily VALUES('2026-12-25','588060',.8,'test')")
        self.db.execute("INSERT INTO kline VALUES('2026-12-25','515000',2.1,2.2,1)")
        obj=generate(self.db);r={x['code']:x for x in obj['rows']}
        self.assertTrue(r['588060']['pending'])
        self.assertIsNotNone(r['588060']['flow'])
        self.assertEqual(r['159530']['flow'],0)
        self.assertIsNone(r['562500']['flow'])
        self.assertIsNone(r['515000']['flow'])
        self.assertEqual(r['515000']['average'],2.2)
        self.assertIn('516000',r)
        self.assertIn('517000',r)
        self.assertFalse(eligible('159001','货币ETF'))
        self.assertFalse(eligible('501001','LOF'))
    def test_no_gap_fill(self):
        r=calc('588060','2026-12-26',216.07,None,.8,1)
        self.assertIsNone(r['delta']);self.assertIsNone(r['flow'])
    def test_dated_source(self):
        class R:
            def json(self):return {'Data':{'LSJZList':[{'FSRQ':'2026-12-24','DWJZ':'1.22'},{'FSRQ':'2026-12-25','DWJZ':'2.1','FCODE':'510311'},{'FSRQ':'2026-12-25','DWJZ':'2.2','FCODE':'510330'}]}}
        with patch('supplement.get',return_value=R()):
            self.assertEqual(nav_pages('510330','2026-12-25','2026-12-25'),{'2026-12-25':2.2})
    def tearDown(self):self.db.close()
if __name__=='__main__':unittest.main()
