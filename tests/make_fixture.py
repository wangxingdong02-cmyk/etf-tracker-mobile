"""Synthetic data only. Run in a disposable project COPY, never with real DB."""
import datetime as dt
import json
import sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/"数据库"
folder.mkdir(exist_ok=True)
db=folder/"etf.db"
if db.exists():
    raise SystemExit("Refusing to overwrite existing DB")
c=sqlite3.connect(db)
c.executescript("""
CREATE TABLE shares(date TEXT, code TEXT, name TEXT, exch TEXT, shares_yi REAL, PRIMARY KEY(date,code));
CREATE TABLE kline(date TEXT,code TEXT,close REAL,vwap REAL,amount_yi REAL,PRIMARY KEY(date,code));
CREATE TABLE futures(date TEXT,product TEXT,contract TEXT,long INTEGER,long_chg INTEGER,short INTEGER,short_chg INTEGER,PRIMARY KEY(date,product,contract));
""")
mapping=json.loads((ROOT/"scripts/mapping_final.json").read_text(encoding="utf-8"))
cfg=json.loads((ROOT/"证据/站点二_config.json").read_text(encoding="utf-8"))
items={e["code"]:e for group in mapping.values() for sub in group for e in sub["etfs"]}
items.update({e["code"]:e for e in cfg["watchlist"]})
dates=[(dt.date(2023,12,29)+dt.timedelta(days=i)).isoformat() for i in range(400) if (dt.date(2023,12,29)+dt.timedelta(days=i)).weekday()<5]
for i,date in enumerate(dates):
    c.executemany("INSERT INTO shares VALUES(?,?,?,?,?)",[(date,e["code"],e["name"],e["exch"],round(1+(j%19)+i*.01+((i+j)%7)*.001,4)) for j,e in enumerate(items.values())])
    c.executemany("INSERT INTO kline VALUES(?,?,?,?,?)",[(date,e["code"],3.1+i*.001,3.05+i*.001,10) for e in cfg["watchlist"]])
    c.executemany("INSERT INTO futures VALUES(?,?,?,?,?,?,?)",[(date,p,p+"2501",100+i,1,130+i*2,2) for p in cfg["futures"]["products"]])
# A real missing historical quote with later complete days: reproduce the broken blue line.
c.execute("DELETE FROM kline WHERE code='159952' AND date=?", (dates[-15],))
c.commit()
print("SYNTHETIC FIXTURE ONLY:",len(dates),len(items))
