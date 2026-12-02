"""Reproducible before/after SELECT timings on identical synthetic databases."""
import argparse
from contextlib import closing
from datetime import datetime,timedelta
import hashlib
import json
from pathlib import Path
import platform
import random
import shutil
import sqlite3
import statistics
import sys
import tempfile
from time import perf_counter_ns
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import initialize_database,connect_database
from app.seed import seed_database
from app.repositories.maintenance import install_indexes

OLD_OVERLAP="""SELECT id FROM appointments WHERE status != 'cancelled' AND id != ?
AND (patient_id=? OR professional_id=?) AND starts_at < ? AND ends_at > ? LIMIT 1"""
QUERIES={
 'overlap_miss':(OLD_OVERLAP,(0,1001,101,'2027-01-20 15:20:00','2027-01-20 15:00:00')),
 'clinician_schedule':('SELECT id,patient_id,starts_at,status FROM appointments WHERE professional_id=? ORDER BY starts_at DESC,id DESC LIMIT 25',(101,)),
 'patient_scope_check':('SELECT p.id FROM patients p WHERE p.id=? AND EXISTS (SELECT 1 FROM appointments a WHERE a.patient_id=p.id AND a.professional_id=?)',(1001,102)),
 'date_range':('SELECT id FROM appointments WHERE starts_at>=? AND starts_at<? ORDER BY starts_at,id',('2026-06-10 00:00:00','2026-06-11 00:00:00')),
 'whole_table_aggregate':('SELECT status,COUNT(*) FROM appointments GROUP BY status ORDER BY status',()),
}


def dataset(path,count):
    initialize_database(path);seed_database(path)
    with closing(connect_database(path)) as db,db:
        db.executemany('INSERT INTO patients VALUES (?,?,?,?,?,?,?,1)',[(1000+i,f'Patient{i}','Synthetic','1990-01-01',f'DEMO-{i}',None,'2025-01-01 09:00:00') for i in range(2000)])
        db.executemany('INSERT INTO professionals VALUES (?,?,?,?,?,1)',[(100+i,f'Professional{i}','Synthetic','doctor','General Practice') for i in range(100)])
        db.executemany('INSERT INTO professional_services VALUES (?,?,1)',[(100+i,service) for i in range(100) for service in (1,2)])
        db.executemany('INSERT INTO users VALUES (?,?,?,?,?,1)',[(100+i,f'benchmark_clinician_{i}','!disabled-benchmark-account!','clinician',100+i) for i in range(100)])
        rows=[];outcomes=[]
        for i in range(count):
            start=datetime(2026,1,1,9)+timedelta(days=i//100)
            service=1+i%2;duration=20 if service==1 else 15
            status=('completed','completed','completed','booked','cancelled')[i%5]
            ident=1000+i
            rows.append((ident,1000+i%2000,100+i%100,service,start.strftime('%Y-%m-%d %H:%M:%S'),(start+timedelta(minutes=duration)).strftime('%Y-%m-%d %H:%M:%S'),status,2,'2025-12-01 09:00:00',start.strftime('%Y-%m-%d %H:%M:%S')))
            if status=='completed':
                outcomes.append((1000+i,ident,'Synthetic benchmark outcome',None,None,100+i%100,start.strftime('%Y-%m-%d %H:%M:%S'),start.strftime('%Y-%m-%d %H:%M:%S')))
        db.executemany('INSERT INTO appointments VALUES (?,?,?,?,?,?,?,?,?,?)',rows)
        db.executemany('INSERT INTO appointment_records VALUES (?,?,?,?,?,?,?,?)',outcomes)


def fingerprint(rows):
    return hashlib.sha256(json.dumps([list(row) for row in rows],sort_keys=True).encode()).hexdigest()


def run(count=40000,repeats=25):
    with tempfile.TemporaryDirectory() as folder:
        before=Path(folder)/'before.sqlite3';after=Path(folder)/'after.sqlite3'
        dataset(before,count);shutil.copyfile(before,after)
        install_indexes(after)
        result={'method':{'additional_synthetic_appointments':count,'total_appointments':count+3,'repeats':repeats,'warmups':3,'seed':7013,'python':platform.python_version(),'sqlite':sqlite3.sqlite_version,'platform':platform.system(),'cache':'warm; process/OS filesystem cache not flushed','timing':'execute plus fetchall; perf_counter_ns; alternating shuffled before/after order','scope':'single-process SELECTs; no HTTP, network, cold-cache or concurrent-load claim'},'file_bytes':{'before':before.stat().st_size,'after':after.stat().st_size},'queries':{}}
        with closing(connect_database(before)) as baseline,closing(connect_database(after)) as indexed:
            connections={'before':baseline,'after':indexed}
            for name,(sql,args) in QUERIES.items():
                plans={key:[list(row) for row in db.execute('EXPLAIN QUERY PLAN '+sql,args)] for key,db in connections.items()}
                fetched={key:db.execute(sql,args).fetchall() for key,db in connections.items()}
                hashes={key:fingerprint(rows) for key,rows in fetched.items()}
                if hashes['before']!=hashes['after']:
                    raise AssertionError(f'Result changed for {name}')
                timings={'before':[],'after':[]}
                for _ in range(3):
                    for db in connections.values():
                        db.execute(sql,args).fetchall()
                rng=random.Random(7013)
                for _ in range(repeats):
                    order=['before','after'];rng.shuffle(order)
                    for key in order:
                        start=perf_counter_ns();connections[key].execute(sql,args).fetchall()
                        timings[key].append((perf_counter_ns()-start)/1e6)
                medians={key:statistics.median(values) for key,values in timings.items()}
                result['queries'][name]={'sql':sql,'parameters':list(args),'row_count':len(fetched['before']),'result_sha256':hashes['before'],'identical_results':True,'milliseconds':timings,'median_ms':medians,'speedup':medians['before']/medians['after'],'query_plan':plans}
                print(f'Measured {name}: identical results; timings recorded.',flush=True)
            for key,db in connections.items():
                if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchall():
                    raise AssertionError(f'Integrity check failed for {key}')
        return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--rows',type=int,default=40000)
    parser.add_argument('--repeats',type=int,default=25)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if not 100<=args.rows<=200000 or not 5<=args.repeats<=200:
        parser.error('Use 100-200000 rows and 5-200 repeats')
    result=run(args.rows,args.repeats)
    if args.output:
        args.output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    for name,values in result['queries'].items():
        print(f"{name}: {values['median_ms']['before']:.4f} -> {values['median_ms']['after']:.4f} ms; {values['speedup']:.2f}x; identical={values['identical_results']}")
    print('File bytes:',result['file_bytes'])
