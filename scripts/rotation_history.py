"""Keep observed UTC checks only. --backfill reads the rotation history from Git."""
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

base = Path('assets/data')
dest = base / 'rotation-history.json'
today = dt.datetime.now(dt.timezone.utc).date()
cut = str(today - dt.timedelta(days=29))
rotation_day = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=8)).date()
loot_cut = str(rotation_day - dt.timedelta(days=89))
names = ('division-2-status.json', 'escalation-target-loot.json')
history = json.loads(dest.read_text(encoding='utf8')) if dest.exists() else {'checks': {}, 'loot': {}}

def add(name, data):
    if name == names[0]:
        stamp = data.get('last_checked', '')
        if not stamp.endswith(' UTC') or stamp[:10] < cut or data.get('error'):
            return
        flags = {'operational':'o','maintenance':'m','outage':'x','problems':'p'}
        codes = ''.join(flags.get((data.get('platforms') or {}).get(k), '?') for k in ('pc','playstation','xbox'))
        if codes != '???' and data.get('status') in flags:
            history['checks'][stamp[:16]] = codes
    else:
        date = data.get('date','')
        if not date or date < loot_cut or date > str(rotation_day) or data.get('status') != 'ok':
            return
        pairs = [[m['mission'],m['loot']] for m in data.get('missions',[]) if m.get('mission') and m.get('loot') and m['loot'] != 'Pending']
        if pairs:
            history['loot'][date] = pairs

if '--backfill' in sys.argv:
    for name in names[1:] if "--loot-only" in sys.argv else names:
        log = subprocess.check_output(['git','log',('--since=92 days ago' if name == names[1] else '--since=32 days ago'),'--format=','--no-abbrev','--raw','--',(base/name).as_posix()],text=True)
        ids = [line.split()[3] for line in reversed(log.splitlines()) if line.startswith(':100') and line.split()[3].strip('0')]
        proc = subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        for oid in ids:
            proc.stdin.write((oid+'\n').encode())
            proc.stdin.flush()
            size = int(proc.stdout.readline().split()[2])
            add(name,json.loads(proc.stdout.read(size)))
            proc.stdout.read(1)
        proc.stdin.close()
        assert proc.wait() == 0
for name in names:
    add(name,json.loads((base/name).read_text(encoding='utf8')))
for group, items in history.items():
    history[group] = {k:v for k,v in sorted(items.items()) if (loot_cut if group == "loot" else cut) <= k[:10] <= str(rotation_day if group == "loot" else today)}
    print(group,len(history[group]))
dest.write_bytes((json.dumps(history,ensure_ascii=False,sort_keys=True,indent=1)+'\n').encode())
