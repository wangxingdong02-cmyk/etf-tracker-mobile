"""Offline regression: synthetic records only; public reconciliation values are explicit."""
import sys,sqlite3,unittest,json,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from flow_rank import calc,generate,seed,ensure,nav_pages,eligible,core_codes,EXTENDED,individual_histories,market_backfill_tasks,dates_of,nav_table,START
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
    def test_all_etf_history(self):
        # An ordinary (non-watch) ETF has shares even without NAV; a missing
        # session never becomes an artificial flow; later records recover.
        dates=['2026-12-18','2026-12-21','2026-12-22','2026-12-23','2026-12-24','2026-12-25']
        ensure(self.db)
        for d in dates:
            for c in ('510300','159915'):
                self.db.execute('INSERT INTO shares VALUES(?,?,?,?,?)',(d,c,c,'SH' if c.startswith('5') else 'SZ',100))
        for i,v in enumerate([10,11,None,12,13,14]):
            if v is not None:self.db.execute('INSERT INTO shares VALUES(?,?,?,?,?)',(dates[i],'515000','普通ETF','SH',v))
        for d in (dates[1],dates[3],dates[5]):
            self.db.execute('INSERT INTO nav_daily VALUES(?,?,?,?)',(d,'515000',2,'test'))
        obj=generate(self.db)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);index=individual_histories(self.db,folder,obj,batch_size=2)
            self.assertIn('515000',index)
            data=json.loads((folder/'history'/index['515000']['file']).read_text())['515000']
            self.assertEqual(data['shares'],[10,11,None,12,13,14])
            self.assertEqual(data['flow'],{'1':2.0,'5':2.0})
            self.assertEqual(data['average'],{})
        tasks=market_backfill_tasks(self.db,dates_of(self.db),nav_table(self.db,START),{'510300','159915'})
        self.assertEqual(tasks,[('515000','2026-12-24','2026-12-24')])
    def test_individual_pending_keeps_shares(self):
        self.add('588060',10,20)
        self.add('159915',1,1)
        ensure(self.db)
        self.db.execute("INSERT INTO nav_daily VALUES('2026-12-25','588060',2,'test')")
        obj=generate(self.db)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);index=individual_histories(self.db,folder,obj)
            data=json.loads((folder/'history'/index['588060']['file']).read_text())['588060']
            self.assertEqual(data['shares'],[10,20])
            self.assertEqual(data['pending'],[1])
            self.assertEqual(data['flow'],{})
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
