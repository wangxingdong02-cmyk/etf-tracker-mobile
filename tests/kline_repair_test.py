"""Offline regression of historic quote repair. No network or real database writes."""
import sqlite3
import sys
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import collect
import supplement

DAYS=['2026-12-02','2026-12-03','2026-12-04','2026-12-07','2026-12-08','2026-12-09','2026-12-10']
CODE='159952'
OTHER='510300'
c=sqlite3.connect(':memory:')
c.executescript('''
CREATE TABLE shares(date TEXT, code TEXT, shares_yi REAL, PRIMARY KEY(date,code));
CREATE TABLE kline(date TEXT, code TEXT, close REAL, vwap REAL, amount_yi REAL, PRIMARY KEY(date,code));
''')
for code in (CODE,OTHER):
    c.executemany('INSERT INTO shares VALUES(?,?,?)',[(d,code,100) for d in DAYS])
    c.executemany('INSERT INTO kline VALUES(?,?,?,?,?)',
                  [(d,code,3.0,3.01,1.0) for d in DAYS])
c.execute('DELETE FROM kline WHERE code=? AND date IN (?,?)',(CODE,DAYS[1],DAYS[5]))
c.execute('UPDATE kline SET close=NULL WHERE code=? AND date=?',(CODE,DAYS[2]))
c.commit()
watch=[{'code':CODE},{'code':OTHER}]
def hist(sess,code,end):
    assert code==CODE and end==date.fromisoformat(DAYS[-1])
    return [(DAYS[1],code,2.9,2.91,1.0),
            (DAYS[0],code,99,99,99), # existing valid price must not be overwritten
            (DAYS[2],code,float('nan'),None,None)] 
with patch.object(collect,'WATCH',watch), patch.object(collect,'beijing_target_date',return_value=date.fromisoformat(DAYS[-1])), patch.object(collect,'fetch_kline_batch',side_effect=AssertionError('historical gap wrongly sent to snapshot')), patch.object(collect,'fetch_kline',side_effect=hist), patch.object(supplement,'history',return_value={DAYS[2]:[2.95,None,None],DAYS[5]:[2.98,None,None]}):
    assert collect.collect_kline(c,object())
    # All historical gaps gone even though target day was present the whole time.
    assert c.execute('SELECT count(*) FROM kline WHERE close>0').fetchone()[0]==2*len(DAYS)
    assert c.execute('SELECT close,vwap FROM kline WHERE date=? AND code=?',(DAYS[0],CODE)).fetchone()==(3.0,3.01)
    assert c.execute('SELECT close,vwap FROM kline WHERE date=? AND code=?',(DAYS[2],CODE)).fetchone()==(2.95,None)
    assert c.execute('SELECT count(*) FROM kline_repair_source').fetchone()[0]==3
print('Historic gap, null price, valid rows unchanged, dated backup close: PASS')
with patch.object(collect,'WATCH',watch), patch.object(collect,'fetch_kline_batch',side_effect=AssertionError('must not call batch')), patch.object(collect,'fetch_kline',return_value=[]), patch.object(supplement,'history',return_value={}):
    c.execute('DELETE FROM kline WHERE date=? AND code=?',(DAYS[2],CODE))
    assert collect.collect_kline(c,object(),historical_only=True)
    assert not c.execute('SELECT 1 FROM kline WHERE date=? AND code=?',(DAYS[2],CODE)).fetchone()
    c.execute('DELETE FROM kline WHERE date=? AND code=?',(DAYS[-1],CODE))
    assert not collect.collect_kline(c,object(),historical_only=True)
print('Unrecoverable historical gap remains explicit, missing latest rejected: PASS')
