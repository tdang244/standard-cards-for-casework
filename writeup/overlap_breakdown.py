import json,sys,re
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data_pipeline' / 'pipeline' / 'scoring'))
from score_vs_gold import *
from score_vs_gold import DATA_PIPELINE,load_notes,read_jsonl,derive,load_missed,parse_card
notes_all=load_notes()
cases={}
for c in read_jsonl(DATA_PIPELINE/'test'/'test_cases.jsonl'):
    lab=json.loads((DATA_PIPELINE/'test'/'gold'/f"{c['case_id']}.json").read_text()); notes=notes_all[c['client']]
    idxs=[n['note_idx'] for n in c['notes']]; mc=load_missed('test',c['client'])
    cases[c['case_id']]=(derive(lab,idxs,notes,c['case_id'],sorted(mc) if mc is not None else None),{i:" ".join(notes[i].split()) for i in idxs})
gold={r['case_id']:r['card'] for r in read_jsonl(DATA_PIPELINE/'test'/'test.jsonl')}
runs={'dpo':'../../Qwen3-8B/lora_dpo/results_test/eval-3600230/tuned','v2':'../../Qwen3-8B/lora_v2/results_test/eval-3600232/tuned','untuned':'../../Qwen3-8B/lora_dpo/results_test/eval-3600230/base_v2','untuned_tuned_prompt':'../../Qwen3-8B/lora_dpo/results_test/eval-3600230/base_same_prompt','extract_capped':'../../Qwen3-8B/lora_extract/results_test/eval-3611805/extract_cards','extract_full':'../../Qwen3-8B/lora_extract/results_test/eval-3611805/extract_cards_style1'}
def kind(text,lp):
    if lp['type']=='crisis_response': return 'crisis'
    if re.search(r'whether (this|it) was|same (item|as)|from Note \d+$',text,re.I): return 'same item?'
    return 'outcome/status'
def lines(card,case,notes):
    p=parse_card(card or '',notes); open_l=[l for l in case['loops'] if l['state']!='closed']
    out=[]
    for c in p['cant_tell']:
        t=c['raw'].lstrip('- ')
        if c['note'] is None or is_tries_line(t): continue
        out.append((c['text'],match_loop(c['text'],c['note'],open_l)))
    q=match_loop(p['to_talk_about'] or '',None,open_l)
    seen_notes={s['note'] for s in p['seen'] if not s.get('unparsed')}
    return out,q,seen_notes,p
stats={k:Counter() for k in runs}; ex=[]
for name,run in runs.items():
    preds={str(r['case_id']):r for r in read_jsonl(Path(run)/'predictions.jsonl')}
    for cid,(case,notes) in cases.items():
        g,_,_,_=lines(gold[cid],case,notes); m,q,seen_notes,p=lines(preds[cid].get('final_card') or preds[cid]['card'],case,notes)
        mids={lp['loop_id'] for _,lp in m if lp}
        gids={lp['loop_id'] for _,lp in g if lp}
        st=stats[name]
        for t,lp in g:
            if lp is None: continue
            k=kind(t,lp); st[k+' n']+=1
            if lp['loop_id'] in mids: st[k+' hit']+=1
            elif q and q['loop_id']==lp['loop_id']: st[k+' in question']+=1
        st['model cant lines']+=len(m); st['model grounded']+=sum(lp is not None for _,lp in m)
        st['model open items not on key card']+=len(mids-gids)
        st['key open items']+=len(gids)
        n_open=len([l for l in case['loops'] if l['state']!='closed']); st['open items in labels']+=n_open
st_out=json.dumps({k:dict(v) for k,v in stats.items()},indent=1); print(st_out)
import random; random.seed(1)
bykind={}
for cid,(case,notes) in cases.items():
    g,_,_,_=lines(gold[cid],case,notes)
    for t,lp in g:
        if lp: bykind.setdefault(kind(t,lp),[]).append(t)
for k,v in bykind.items():
    print('##',k,len(v))
    for t in random.sample(v,min(4,len(v))): print('  ',t[:200])
