"""Merge verified broadcast summaries and publisher news references."""
import json,os,re
from pathlib import Path

def apply(root,data):
    news=data['news']
    assert 1<=len(news)<=6
    for item in news:
        assert re.fullmatch('[0-9]{8,24}',item['gid'])
        assert type(item['date']) is int and len(item['title'])<=200 and not set('<>@')&set(item['title'])
    file=root/'journey.json'
    rows=json.loads(file.read_text())
    changed=False
    for r in sorted(data['runs'],key=lambda r:r['day']):
        if any(a['video']==r['video'] or a['day']==r['day'] for a in rows):continue
        assert set(r)=={'day','class','level','video','bosses','deaths'}
        assert re.fullmatch('[A-Za-z0-9_-]{11}',r['video']) and re.fullmatch('[A-Za-z ]{2,24}',r['class'])
        assert all(type(r[k]) is int for k in ('level','day','deaths'))
        assert 1<=r['level']<=100 and 0<=r['deaths']<=999 and r['day']==rows[-1]['day']+1
        assert all(re.fullmatch("[A-Za-z ,'-]{2,65}",b) for b in r['bosses'])
        rows.append(r)
        changed=True
    if changed:file.write_text(json.dumps(rows,indent=2)+'\n')
    (root/'publisher.json').write_text(json.dumps(news,indent=2)+'\n')

if __name__=='__main__':
    apply(Path('path-of-exile-2'),json.loads(os.environ['REVIEW']))
