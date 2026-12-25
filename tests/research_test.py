"""Regression tests independent of network, real accounts and DB snapshots."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from research import ROOT, read, series, signal, total
from supplement import parse_report, merge

class Research(unittest.TestCase):
    def test_gap(self):
        rows=series('abcdef',dict(a=10,b=11,d=11,e=22,f=21),{'b':(5,4,1),'e':(1,1,1)},{'f':2})
        self.assertEqual(rows[1]['flow'],4)
        self.assertIsNone(rows[3]['delta'])
        self.assertTrue(rows[4]['jump'])
        self.assertIsNone(rows[4]['flow'])
        self.assertEqual(rows[5]['flow'],-2)
        self.assertIsNone(total([2,None,3]))
        self.assertEqual(total([0,0]),0)

    def test_history(self):
        data=[[dict(date=i,rate=0.01,amount=2) for i in range(80)] for _ in range(18)]
        for row in data:
            row[65].update(rate=1,amount=3)
        self.assertEqual(signal(data,65)['label'],'同步放量申购')
        data[0][66]['rate']=900
        self.assertEqual(signal(data,65)['rank'],100)
        data[0][65]['rate']=None
        self.assertEqual(signal(data,65)['label'],'样本不足')
        self.assertIsNone(signal(data,20)['rank'])

    def test_annual(self):
        records=read(ROOT/'scripts/disclosures.json')
        self.assertEqual(len(records),46)
        self.assertEqual(sum(v for _,v,_ in records['510300']['holders']),73513073833)
        for code,x in records.items():
            self.assertRegex(code,r'^\d{6}$')
            self.assertRegex(x['url'],r'^https://pdf.dfcfw.com/pdf/H2_AN\d+_1.pdf#page=\d+$')
            self.assertLessEqual(sum(p for _,_,p in x['holders']),100)
            for _,v,p in x['holders']:
                self.assertTrue(0<v and 0<p<=100)

    def test_merge(self):
        cache={}
        merge(cache,{'510300':{'minute':[['2026-12-24 14:55',4,20]],'nav':{'2026-12-24':4}}})
        merge(cache,{'510300':{'minute':[['2026-12-23 15:00',4,23]],'quotes':{'2026-12-23':[4,None,None]}}})
        self.assertEqual(cache['510300']['minute'][0][0],'2026-12-24 14:55')
        self.assertEqual(cache['510300']['nav']['2026-12-24'],4)
        self.assertTrue(cache['510300']['quotes'])

    def test_report(self):
        raw='510300 2026年6月30日 报告期末基金份额总额 1,000,000.00份 期末上市基金前十名持有人'
        extra='1 中央汇金投资有限责任公司 300,000.00 30.00% 2 华夏基金－中央汇金资产管理有限责任公司 200,000.00 20.00%'
        self.assertIsNone(parse_report(raw,'510310','2026-06-30',''))
        self.assertIsNone(parse_report(raw,'510300','2026-09-30',''))
        self.assertEqual(parse_report(raw+extra,'510300','2026-06-30','')['holders'],[['汇金投资',300000,30]])
if __name__=='__main__':
    unittest.main()
