#!/usr/bin/env python3
"""检查实验三的屏障性质、锁外判断和模拟时钟。"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shlex
import subprocess
import time

HERE = Path(__file__).resolve().parent
RENDEZVOUS = re.compile(r'^Thread (\d+) rendezvous$', re.M)
CRITICAL = re.compile(r'^Thread (\d+) critical point$', re.M)
LAST = re.compile(r'^Thread (\d+) is the last$', re.M)
SUMMARY = re.compile(r'^\[barrier\] arrivals=(\d+) passed=(\d+) last=(\d+)$', re.M)
TRACE = re.compile(r'^\[trace\] thread=(\d+) tick=(\d+)$', re.M)
TICKS = re.compile(r'^Ticks: total (\d+), idle (\d+), system (\d+), user (\d+)$', re.M)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runner', default='')
    parser.add_argument('--logs', type=Path, default=HERE/'test-logs')
    args = parser.parse_args()
    args.logs.mkdir(parents=True, exist_ok=True)
    runner = shlex.split(args.runner)
    results = {}

    def execute(label, flags, status=0):
        start = time.monotonic()
        proc = subprocess.run(runner + [str(HERE/'nachos')] + flags, cwd=HERE,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, timeout=30)
        elapsed = time.monotonic()-start
        (args.logs/(label+'.txt')).write_text(proc.stdout)
        assert proc.returncode == status, (label, proc.returncode, proc.stdout[-1500:])
        return proc.stdout, elapsed

    def barrier_run(label, flags, n=10, fixed=True):
        text, elapsed = execute(label, flags)
        rendezvous = [int(x) for x in RENDEZVOUS.findall(text)]
        critical = [int(x) for x in CRITICAL.findall(text)]
        last = [int(x) for x in LAST.findall(text)]
        expected = Counter(range(n))
        assert Counter(rendezvous) == Counter(critical) == expected, label
        assert max(m.start() for m in RENDEZVOUS.finditer(text)) < min(m.start() for m in CRITICAL.finditer(text)), label
        summary = SUMMARY.search(text)
        assert summary and tuple(map(int, summary.groups())) == (n, n, len(last)), label
        assert 1 <= len(last) <= n, label
        if fixed:
            assert len(last) == 1, label
        assert 'Machine halting!' in text and 'Cleaning up...' in text, label
        ticks = TICKS.search(text)
        assert ticks, label
        result = {'threads':n, 'rendezvous_order':rendezvous, 'critical_count':len(critical),
                  'last_count':len(last), 'last_ids':last,
                  'ticks':list(map(int,ticks.groups())),
                  'arrival_ticks':[tuple(map(int,x)) for x in TRACE.findall(text)],
                  'wall_seconds':round(elapsed,3)}
        results[label] = result
        return result

    witness = None
    baseline_sorted = 0
    final_sorted = 0
    for seed in range(1,41):
        fixed = barrier_run('fixed-'+str(seed), ['-rs',str(seed),'-trace'])
        original = barrier_run('textbook-'+str(seed),
                               ['-rs',str(seed),'-barrier','textbook','-trace'],fixed=False)
        plain = barrier_run('none-'+str(seed), ['-rs',str(seed),'-delay','none','-trace'])
        baseline_sorted += plain['rendezvous_order'] == list(range(10))
        final_sorted += fixed['rendezvous_order'] == list(range(10))
        if original['last_count'] > 1 and witness is None:
            witness = seed
    assert witness is not None, 'No multiple-last witness found'
    assert final_sorted < 40, 'Simulated tick delay never changed arrival order'
    assert len({tuple(results['fixed-'+str(i)]['rendezvous_order']) for i in range(1,41)}) > 1

    repeat = barrier_run('fixed-repeat-7', ['-rs','7','-trace'])
    for key in ('rendezvous_order','last_ids','arrival_ticks','ticks'):
        assert repeat[key] == results['fixed-7'][key], key
    for n in [1,2,3,32,64]:
        for seed in [1,7,42]:
            barrier_run('size-'+str(n)+'-'+str(seed), ['-rs',str(seed),'-threads',str(n)],n=n)
    barrier_run('without-timer', [],n=10)
    barrier_run('one-tick', ['-rs','7','-ticks','1'])
    barrier_run('larger-delay', ['-rs','7','-ticks','20000'])

    delays = {}
    for mode in ['none','busy','sleep','ticks']:
        delays[mode] = barrier_run('delay-'+mode,
                                  ['-rs','7','-threads','3','-delay',mode,'-trace'],n=3)
    for mode in ['busy','sleep']:
        assert delays[mode]['arrival_ticks'] == delays['none']['arrival_ticks'], mode
        assert delays[mode]['ticks'] == delays['none']['ticks'], mode
    assert delays['sleep']['wall_seconds'] >= 2.8
    assert delays['ticks']['ticks'][2] > delays['none']['ticks'][2]
    assert '->Yield(' not in (HERE/'threadsbar.cc').read_text()

    bad = [['-threads','0'],['-threads','65'],['-threads','abc'],['-ticks','0'],
           ['-barrier','unknown'],['-delay','unknown'],['-rs'],['-threads'],
           ['-rs','2147483648'],['-unknown','1']]
    for i,flags in enumerate(bad):
        execute('bad-'+str(i),flags,2)
    execute('help',['-help-lab3'])
    data = {'status':'PASS','runner':runner or ['native'],
            'barrier_runs':len(results),'argument_checks':len(bad)+1,
            'multiple_last_witness_seed':witness,
            'textbook_witness':results['textbook-'+str(witness)],
            'fixed_same_seed':results['fixed-'+str(witness)],
            'none_creation_order_runs_out_of_40':baseline_sorted,
            'ticks_creation_order_runs_out_of_40':final_sorted,
            'delay_comparison':delays,'runs':results}
    (args.logs/'summary.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in data.items() if k!='runs'},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
