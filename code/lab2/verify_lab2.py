#!/usr/bin/env python3
"""实验二自动检查，先执行 make。"""
import argparse
import json
from pathlib import Path
import re
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
ROW = re.compile(r'^\*\*\* thread (\d+) looped (\d+) times, priority=(\d+)$', re.M)
SWITCH = re.compile(r'^Switching from thread "([^"]+)" to thread "([^"]+)"$', re.M)
TICKS = re.compile(r'^Ticks: total (\d+), idle (\d+), system (\d+), user (\d+)$', re.M)


def expected_rows(priorities, yield_all=False):
    """用独立的调度模型生成预期顺序。"""
    waiting = [1, 2, 3] if len(priorities) == 4 else []
    waiting.sort(key=lambda t: priorities[t])
    loops = [0] * len(priorities)
    current = 0
    rows = []
    while True:
        rows.append((current, loops[current], priorities[current]))
        loops[current] += 1
        done = loops[current] == 5
        if done and not yield_all:
            if not waiting:
                break
            current = waiting.pop(0)
        elif waiting:
            nxt = waiting.pop(0)
            # 同级按入队顺序排列。
            waiting.append(current)
            waiting.sort(key=lambda t: priorities[t])
            current = nxt
        # 已完成打印的线程回来后只执行 Finish。
        while loops[current] == 5:
            if not waiting:
                return rows
            current = waiting.pop(0)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runner', default='', help='e.g. qemu-i386 on an ARM host')
    parser.add_argument('--logs', type=Path, default=HERE/'test-logs')
    args = parser.parse_args()
    args.logs.mkdir(parents=True, exist_ok=True)
    runner = shlex.split(args.runner)
    results = {}

    def run(name, flags, expected_status=0):
        p = subprocess.run(runner + [str(HERE/'nachos')] + flags, cwd=HERE,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=30)
        (args.logs/(name+'.txt')).write_text(p.stdout)
        assert p.returncode == expected_status, (name, p.returncode, p.stdout[-2000:])
        if expected_status == 0 and name not in ('help',):
            assert 'Machine halting!' in p.stdout and 'Cleaning up...' in p.stdout, name
        edges = SWITCH.findall(p.stdout)
        assert all(a != b for a, b in edges), (name, 'self switch')
        rows = [tuple(map(int, row)) for row in ROW.findall(p.stdout)]
        ticks = TICKS.search(p.stdout)
        results[name] = {'exit_status': p.returncode, 'print_lines': len(rows),
                         'switches': len(edges),
                         'ticks': list(map(int, ticks.groups())) if ticks else None}
        return p.stdout, rows, len(edges)

    base, base_rows, base_switches = run('priority-before', ['-d','t','-yield-all'])
    opt, opt_rows, opt_switches = run('priority-after', ['-d','t'])
    assert base_rows == expected_rows([9,1,2,3], True)
    assert opt_rows == expected_rows([9,1,2,3])
    # 与课程示例的打印顺序对照。
    reference = HERE/'n2screen.txt'
    if reference.exists():
        assert base_rows == [tuple(map(int,x)) for x in ROW.findall(reference.read_text())]
    assert len(base_rows) == len(opt_rows) == 20
    assert base_switches == 23 and opt_switches == 19
    assert abs(opt_switches-20) < abs(base_switches-20)
    assert opt_rows == base_rows, 'optimization changed visible work'

    for name, priorities in [('equal',[9,9,9,9]), ('boundary',[9,99,0,9]), ('single',[9])]:
        _, rows, switches = run(name, ['-d','t','-lab2',name])
        assert rows == expected_rows(priorities), name
        # 每次打印线程变化对应一次切换；只剩一个线程时连续执行。
        assert switches == sum(a[0] != b[0] for a, b in zip(rows, rows[1:])), name
    assert ROW.findall((args.logs/'equal.txt').read_text())[0][0] == '0'
    assert [row[0] for row in ROW.findall((args.logs/'equal.txt').read_text())] == list('0123')*5

    for seed in [1,7,42]:
        _, rows, switches = run('priority-rs-'+str(seed), ['-d','t','-rs',str(seed)])
        assert rows == opt_rows and switches == opt_switches
        output, _, _ = run('nonpreempt-rs-'+str(seed),
                          ['-d','ti','-rs',str(seed),'-lab2','nonpreempt'])
        events = re.findall(r'^\[nonpreempt\] (.+)$', output, re.M)
        assert events == ['low: before Fork',
                          'low: after Fork, high has not run',
                          'low: after timer ticks, high has not run',
                          'low: Yield','high: running',
                          'low: resumed after high','PASS'], (seed, events)
        assert 'Lab2 timer tick: no preemption requested.' in output
    run('help', ['-help-lab2'])
    run('bad-case', ['-lab2','unknown'], 2)
    run('missing-case', ['-lab2'], 2)
    run('missing-seed', ['-rs'], 2)

    summary = {'status':'PASS', 'runner': runner or ['native'], 'runs':len(results),
               'checks':results,
               'comparison':{'print_lines':20,'before_switches':base_switches,
                             'after_switches':opt_switches,
                             'before_gap':abs(base_switches-20),
                             'after_gap':abs(opt_switches-20)}}
    (args.logs/'summary.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
