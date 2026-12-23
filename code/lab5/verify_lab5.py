#!/usr/bin/env python3
"""在临时磁盘上检查实验五，不改演示用的DISK。"""
import argparse
import json
import os
import re
from pathlib import Path
import shlex
import struct
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
SECTOR = 128
MAX_SIZE = 61 * SECTOR


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runner', default='')
    parser.add_argument('--logs', type=Path, default=HERE/'test-logs')
    args = parser.parse_args()
    args.logs.mkdir(parents=True, exist_ok=True)
    runner = shlex.split(args.runner)
    commands = []
    checks = []
    with tempfile.TemporaryDirectory(prefix='oscp-lab5-') as tmp:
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
            count=(size+127)//128
            blocks=list(values[2:2+min(count,29)])
            index=values[31]
            if count <= 29:
                assert index == -1
            else:
                assert 2 <= index < 1024
                entries=struct.unpack('<32i',sector(index))
                blocks.extend(entries[:count-29])
                assert all(x == -1 for x in entries[count-29:])
                assert index not in blocks
            assert len(blocks) == len(set(blocks)) and all(2 <= x < 1024 for x in blocks)
            content = b''.join(sector(x) for x in blocks)[:size]
            return {'size':size,'mtime':stamp,'blocks':blocks,'index':index,'content':content}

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

        def diskinfo(label, expected=None):
            snapshot=disk.read_bytes()
            text=run(label,'-DI')
            patterns=[r'Disk size: (\d+) sectors, (\d+) bytes\.',
                      r'Used: (\d+) sectors, (\d+) bytes\.',
                      r'Free: (\d+) sectors, (\d+) bytes\.',
                      r'(\d+) bytes in (\d+) files, occupy (\d+) bytes\((\d+) sectors\)\.',
                      r'(\d+) bytes of internal fragmentation in (\d+) sectors\.']
            values=[]
            for pattern in patterns:
                match=re.search(pattern,text); assert match,(label,pattern)
                values.extend(map(int,match.groups()))
            records=files(); data_blocks=sum(len(r['blocks']) for r in records.values())
            file_bytes=sum(r['size'] for r in records.values())
            measured=[1024,131072,len(used()),len(used())*128,
                      1024-len(used()),(1024-len(used()))*128,
                      file_bytes,len(records),data_blocks*128,data_blocks,
                      data_blocks*128-file_bytes,sum(r['size']%128!=0 for r in records.values())]
            assert values==measured,(label,values,measured)
            if expected is not None: assert values==expected,(label,values)
            claimed=set(range(5))
            for r in records.values():
                blocks={r['sector'],*r['blocks']}
                if r['index']!=-1:blocks.add(r['index'])
                assert not (claimed & blocks),(label,'overlapping sectors')
                claimed.update(blocks)
            assert used()==claimed,(label,'bitmap differs from allocated objects')
            assert disk.read_bytes()==snapshot,label
            return values

        huge=(HERE/'test/huge').read_bytes()
        fixture('huge.in',huge)
        fixture('small.in',(HERE/'test/small').read_bytes())
        fixture('medium.in',(HERE/'test/medium').read_bytes())
        run('course-format','-f')
        diskinfo('course-empty',[1024,131072,5,640,1019,130432,0,0,0,0,0,0])
        run('course-copy-huge','-cp','huge.in','huge')
        assert files()['huge']['content']==huge and files()['huge']['index']==-1
        run('course-append-huge','-ap','huge.in','huge')
        assert files()['huge']['content']==huge*2 and files()['huge']['index']!=-1
        run('course-large-dump','-D')
        run('course-append-small','-ap','small.in','huge')
        run('course-copy-small','-cp','small.in','small')
        run('course-copy-medium','-cp','medium.in','medium')
        course_stats=diskinfo('course-populated',[1024,131072,51,6528,973,124544,5092,3,5376,42,284,3])
        for name in ['huge','small','medium']:run('course-remove-'+name,'-r',name)
        diskinfo('course-reclaimed',[1024,131072,5,640,1019,130432,0,0,0,0,0,0])
        checks.append('course_example_DI_matches_all_reference_totals')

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

        fixture('direct.in',b'R'*(29*128))
        fixture('one.in',b'Z')
        fixture('tail.in',b'T'*127)
        run('direct-boundary','-cp','direct.in','direct')
        assert files()['direct']['size']==3712 and files()['direct']['index']==-1
        original=disk.read_bytes(); image=bytearray(original)
        map_block=header(0)['blocks'][0]
        bitmap_offset=4+map_block*128
        free_sector=next(i for i in range(1024) if i not in used())
        image[bitmap_offset:bitmap_offset+128]=b'\xff'*128
        image[bitmap_offset+free_sector//8] &= ~(1 << (free_sector%8))
        disk.write_bytes(image)
        assert 'not enough space or file too large' in run('index-space-reject','-ap','one.in','direct')
        assert disk.read_bytes()==bytes(image)
        disk.write_bytes(original)
        before_used=used()
        run('first-indirect-byte','-ap','one.in','direct')
        rec=files()['direct']; index=rec['index']
        assert rec['size']==3713 and index!=-1 and rec['content']==b'R'*3712+b'Z'
        assert len(used()-before_used)==2
        diskinfo('first-indirect-DI')
        before_used=used()
        run('same-indirect-sector','-ap','tail.in','direct')
        assert used()==before_used and files()['direct']['index']==index
        run('second-indirect-sector','-ap','one.in','direct')
        rec=files()['direct']
        assert rec['content']==b'R'*3712+b'Z'+b'T'*127+b'Z' and rec['index']==index
        assert len(used()-before_used)==1
        diskinfo('second-indirect-DI')
        checks.append('dynamic_index_at_3713_and_capacity_check_includes_index_block')

        fixture('limit.in',bytes(i%256 for i in range(MAX_SIZE)))
        fixture('one.in',b'Z')
        fixture('large.in',b'Z'*(MAX_SIZE+1))
        run('limit-copy','-cp','limit.in','limit')
        assert files()['limit']['size']==MAX_SIZE and len(files()['limit']['blocks'])==61 and files()['limit']['index']!=-1
        snapshot=disk.read_bytes()
        assert 'not enough space or file too large' in run('limit-reject','-ap','one.in','limit')
        assert disk.read_bytes()==snapshot
        assert "couldn't create" in run('oversize-create','-cp','large.in','large')
        assert disk.read_bytes()==snapshot and 'large' not in files()
        diskinfo('maximum-file-DI')
        checks.append('7808_byte_limit_rejects_without_leaks_or_corruption')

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
        released={files()['limit']['sector'],*files()['limit']['blocks'],files()['limit']['index']}
        run('remove','-r','limit')
        assert used()==allocated-released
        run('reuse','-cp','limit.in','limit')
        assert used()==allocated and files()['limit']['content']==(cwd/'limit.in').read_bytes()
        checks.append('remove_reclaims_all_data_sectors_and_header')
        perf=run('performance','-t')
        assert 'Perf test:' not in perf and 'TestFile' not in files()
        run('random-timer','-rs','7','-D')
        checks.append('course_performance_test_and_random_timer_run')
        final_stats=diskinfo('final-DI')
        for rec in files().values():
            assert rec['sector'] in used() and set(rec['blocks']) <= used()
        data={'status':'PASS','runner':runner or ['native'],'checks':checks,
              'process_runs':len(commands),'max_file_bytes':MAX_SIZE,
              'course_statistics':course_stats,'final_statistics':final_stats,'commands':commands}
        (args.logs/'summary.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
        print('Lab5 PASS: indirect indexing, disk information, growth, timestamps and reclamation')
        print('Process runs:',len(commands))


if __name__ == '__main__':
    main()
