#!/usr/bin/env python3
"""在临时磁盘上检查实验四，不改演示用的DISK。"""
import argparse
import json
import os
from pathlib import Path
import shlex
import struct
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
SECTOR = 128
MAX_SIZE = 30 * SECTOR


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runner', default='')
    parser.add_argument('--logs', type=Path, default=HERE/'test-logs')
    args = parser.parse_args()
    args.logs.mkdir(parents=True, exist_ok=True)
    runner = shlex.split(args.runner)
    commands = []
    checks = []
    with tempfile.TemporaryDirectory(prefix='oscp-lab4-') as tmp:
        cwd = Path(tmp)
        disk = cwd/'DISK'

        def run(label, *flags):
            command = runner + [str(HERE/'nachos')] + list(flags)
            proc = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=30,
                                  env={**os.environ, 'TZ':'UTC'})
            text = proc.stdout.decode(errors='backslashreplace')
            (args.logs/(label+'.txt')).write_text(text)
            assert proc.returncode == 0 and 'Machine halting!' in text, (label,text[-1000:])
            assert 'Assertion failed' not in text, label
            commands.append({'label':label,'args':list(flags),'exit':proc.returncode})
            return text

        def sector(number, data=None):
            data = disk.read_bytes() if data is None else data
            return data[4+number*SECTOR:4+(number+1)*SECTOR]

        def header(number):
            values = struct.unpack('<32i', sector(number))
            size, stamp = values[:2]
            assert 0 <= size <= MAX_SIZE
            blocks = list(values[2:2+(size+127)//128])
            assert len(blocks) == len(set(blocks)) and all(2 <= x < 1024 for x in blocks)
            content = b''.join(sector(x) for x in blocks)[:size]
            return {'size':size,'mtime':stamp,'blocks':blocks,'content':content}

        def files():
            directory = header(1)['content']
            result = {}
            for pos in range(0,len(directory),20):
                if directory[pos]:
                    number = struct.unpack_from('<i',directory,pos+4)[0]
                    name = directory[pos+8:pos+18].split(b'\0',1)[0].decode()
                    result[name] = {'sector':number,**header(number)}
            return result

        def bitmap():
            return header(0)['content']

        def used():
            return {i for i in range(1024) if bitmap()[i//8] & (1 << (i%8))}

        def fixture(name, content, stamp=1600000000):
            p=cwd/name; p.write_bytes(content); os.utime(p,(stamp,stamp)); return p

        big = (HERE/'test/big').read_bytes()
        small = (HERE/'test/small').read_bytes()
        fixture('big.in',big)
        fixture('small.in',small,1600000100)
        run('format','-f')
        assert files() == {} and used() == set(range(5))
        run('copy','-cp','big.in','big')
        assert files()['big']['content'] == big and files()['big']['mtime'] == 1600000000
        dump=run('copy-dump','-D')
        assert dump.count('File modification time:') == 1
        assert 'File modification time:' not in dump.split('Directory contents:')[0]
        checks.append('copy_preserves_source_time_and_D_only_shows_regular_file_time')

        before=int(time.time())
        run('append','-ap','small.in','big')
        rec=files()['big']; assert rec['content'] == big+small
        assert len(rec['blocks']) == (len(big+small)+127)//128
        assert before <= rec['mtime'] <= int(time.time())
        checks.append('append_extends_length_and_allocates_sectors')

        fixture('hundred.in',b'A'*100)
        fixture('ten.in',b'0123456789')
        run('copy-hundred','-cp','hundred.in','hundred')
        run('overwrite-middle','-hap','ten.in','hundred')
        rec=files()['hundred']
        assert rec['size']==100 and rec['content']==b'A'*50+b'0123456789'+b'A'*40
        assert rec['mtime']>=before
        checks.append('overwrite_keeps_tail_and_saves_time_without_length_change')

        run('append-new','-ap','small.in','small')
        assert files()['small']['content']==small and files()['small']['mtime']==1600000100
        run('nachos-copy','-nap','small','small2')
        assert files()['small2']['content']==small and files()['small2']['mtime']==1600000100
        run('nachos-append','-nap','small','small2')
        rec=files()['small2']; assert rec['content']==small*2 and rec['mtime']>=before
        assert files()['small']['mtime']==1600000100
        checks.append('new_append_preserves_source_time_existing_append_updates_time')

        snapshot=disk.read_bytes()
        run('read-only','-p','small2')
        run('final-dump','-D')
        assert disk.read_bytes()==snapshot
        run('self-append','-nap','small2','small2')
        assert disk.read_bytes()==snapshot
        checks.append('read_only_close_and_rejected_self_append_do_not_write_headers')

        fixture('edge.in',bytes(range(127)))
        fixture('two.in',b'XY')
        run('edge-copy','-cp','edge.in','edge')
        run('edge-append','-ap','two.in','edge')
        assert files()['edge']['content']==bytes(range(127))+b'XY'
        assert len(files()['edge']['blocks'])==2
        checks.append('unaligned_append_preserves_old_sector_bytes')

        fixture('limit.in',bytes(range(256))*15)
        fixture('one.in',b'Z')
        fixture('large.in',b'Z'*(MAX_SIZE+1))
        run('limit-copy','-cp','limit.in','limit')
        assert files()['limit']['size']==MAX_SIZE and len(files()['limit']['blocks'])==30
        snapshot=disk.read_bytes()
        assert 'not enough space or file too large' in run('limit-reject','-ap','one.in','limit')
        assert disk.read_bytes()==snapshot
        assert "couldn't create" in run('oversize-create','-cp','large.in','large')
        assert disk.read_bytes()==snapshot and 'large' not in files()
        checks.append('direct_block_limit_rejects_without_leaks_or_corruption')

        fixture('fullsec.in',b'Q'*128)
        run('fullsec-copy','-cp','fullsec.in','fullsec')
        original=disk.read_bytes(); image=bytearray(original)
        map_block=header(0)['blocks'][0]
        image[4+map_block*128:4+(map_block+1)*128]=b'\xff'*128
        disk.write_bytes(image)
        assert 'not enough space or file too large' in run('disk-full','-ap','one.in','fullsec')
        assert disk.read_bytes()==bytes(image)
        disk.write_bytes(original)
        checks.append('insufficient_free_sectors_leaves_file_and_bitmap_unchanged')

        allocated=used()
        released={files()['limit']['sector'],*files()['limit']['blocks']}
        run('remove','-r','limit')
        assert used()==allocated-released
        run('reuse','-cp','limit.in','limit')
        assert used()==allocated and files()['limit']['content']==(cwd/'limit.in').read_bytes()
        checks.append('remove_reclaims_all_data_sectors_and_header')
        perf=run('performance','-t')
        assert 'Perf test:' not in perf and 'TestFile' not in files()
        run('random-timer','-rs','7','-D')
        checks.append('course_performance_test_and_random_timer_run')
        for rec in files().values():
            assert rec['sector'] in used() and set(rec['blocks']) <= used()
        data={'status':'PASS','runner':runner or ['native'],'checks':checks,
              'process_runs':len(commands),'max_file_bytes':MAX_SIZE,'commands':commands}
        (args.logs/'summary.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
        print('Lab4 PASS: dynamic growth, modification time, copy/append, overwrite and space limits')
        print('Process runs:',len(commands))


if __name__ == '__main__':
    main()
