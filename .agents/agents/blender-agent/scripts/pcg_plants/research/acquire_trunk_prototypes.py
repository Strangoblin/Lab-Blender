"""Bounded single-member public-data acquisition; immutable HTTP byte evidence.

No whole archive download. Re-running reuses only SHA-checked responses.
"""
import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import zlib
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[6]
DATA = ROOT / 'Data/261018-PCG-Plants'
REPORT = DATA / 'reports/trunk-prototypes-v1'
if os.environ.get('PCG_TRUNK_ACQ_SUBDIR'):
    subdir=os.environ['PCG_TRUNK_ACQ_SUBDIR']
    if not re.fullmatch(r'[A-Za-z0-9_-]+',subdir):
        raise RuntimeError('Unsafe evidence subdirectory')
    REPORT=REPORT/subdir
SOURCE = DATA / 'sources/trunk-prototypes-v1'
BUDGET = 80_000_000


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf8')


def get_range(url, total, start, end, name):
    REPORT.mkdir(parents=True, exist_ok=True)
    logpath = REPORT / 'http-receipt.json'
    log = json.loads(logpath.read_text(encoding='utf8')) if logpath.exists() else {'budget_bytes': BUDGET, 'requests': []}
    body, headers = REPORT / 'http' / (name + '.bin'), REPORT / 'http' / (name + '.headers.txt')
    body.parent.mkdir(parents=True, exist_ok=True)
    prior = next((r for r in log['requests'] if r['name'] == name), None)
    size = end - start + 1
    if prior:
        raw = body.read_bytes()
        if prior['url'] != url or prior['range'] != [start, end] or sha(raw) != prior['sha256']:
            raise RuntimeError('Prior request evidence mismatch')
        if len(raw) == size and prior['valid']:
            return raw
        if prior['http_status'] == 206 and prior['curl_exit'] == 28 and 0 < len(raw) < size:
            return raw + get_range(url, total, start + len(raw), end, name + '-continued')
        raise RuntimeError('Prior request failed without safe resumable partial')
    if body.exists() or headers.exists():
        raise RuntimeError('Unrecorded request evidence exists')
    if sum(r['body_bytes'] for r in log['requests']) + size > BUDGET:
        raise RuntimeError('Download budget exceeded')
    result = subprocess.run(['curl.exe', '-f', '-sS', '-L', '--connect-timeout', '8', '--max-time', '50', '--max-filesize', str(size), '--range', f'{start}-{end}', '--dump-header', str(headers), '--output', str(body), '--write-out', '%{http_code} %{size_download}', url], capture_output=True, text=True, encoding='utf8', errors='replace')
    raw = body.read_bytes() if body.exists() else b''
    tokens = result.stdout.strip().split()
    status = int(tokens[-2]) if len(tokens) >= 2 else 0
    matches = re.findall(r'(?im)^content-range:\s*bytes (\d+)-(\d+)/(\d+)\s*$', headers.read_text(encoding='latin1') if headers.exists() else '')
    actual = list(map(int, matches[-1])) if matches else None
    valid = result.returncode == 0 and status == 206 and actual == [start, end, total] and len(raw) == size
    log['requests'].append({'name': name, 'url': url, 'range': [start, end], 'content_range': actual, 'http_status': status, 'curl_exit': result.returncode, 'body_bytes': len(raw), 'sha256': sha(raw), 'valid': valid, 'stderr': result.stderr, 'body': body.relative_to(DATA).as_posix(), 'headers': headers.relative_to(DATA).as_posix()})
    log['downloaded_body_bytes'] = sum(r['body_bytes'] for r in log['requests'])
    write_json(logpath, log)
    if valid:
        return raw
    if status == 206 and actual == [start, end, total] and result.returncode == 28 and 0 < len(raw) < size:
        return raw + get_range(url, total, start + len(raw), end, name + '-continued')
    raise RuntimeError('Exact HTTP206 response required; no whole archive fallback')


def directory(url, total, prefix):
    tail_size = 131072
    tail = get_range(url, total, total-tail_size, total-1, prefix+'-tail')
    pos = tail.rfind(b'PK\x05\x06')
    if pos < 0:
        raise RuntimeError('ZIP EOCD not found')
    _, disk, ddisk, dcount, count, size, offset, _ = struct.unpack_from('<4s4H2LH', tail, pos)
    if disk or ddisk or dcount != count or count == 65535 or offset == 0xffffffff:
        raise RuntimeError('Multipart/ZIP64 not supported')
    raw = tail[offset-(total-tail_size):offset-(total-tail_size)+size] if offset >= total-tail_size else get_range(url,total,offset,offset+size-1,prefix+'-directory')
    cursor, entries = 0, []
    while cursor < len(raw):
        f = struct.unpack_from('<4s6H3I5H2I', raw, cursor)
        if f[0] != b'PK\x01\x02':
            raise RuntimeError('Invalid central directory signature')
        _, _, _, flags, method, _, _, crc, compressed, expanded, nlen, xlen, clen, _, _, _, local = f
        name = raw[cursor+46:cursor+46+nlen].decode('utf8' if flags&0x800 else 'cp437')
        path = PurePosixPath(name.replace('\\','/'))
        if path.is_absolute() or '..' in path.parts or any(':' in p for p in path.parts):
            raise RuntimeError('Unsafe member path')
        entries.append({'name':name,'flags':flags,'method':method,'crc32':f'{crc:08x}','compressed_bytes':compressed,'uncompressed_bytes':expanded,'local_offset':local})
        cursor += 46+nlen+xlen+clen
    if count != len(entries):
        raise RuntimeError('Directory count mismatch')
    result = {'source':url,'total_bytes':total,'directory_offset':offset,'directory_bytes':size,'entries':entries}
    write_json(REPORT/(prefix+'-directory.json'),result)
    return result


def extract(url,total,member,prefix):
    if member['method'] not in (0,8) or member['flags']&1:
        raise RuntimeError('Unsupported/encrypted member')
    offset = member['local_offset']
    raw = get_range(url,total,offset,offset+29,prefix+'-header')
    sig,_,flags,method,_,_,crc,compressed,expanded,nlen,xlen=struct.unpack('<4s5H3I2H',raw)
    if sig != b'PK\x03\x04' or method != member['method'] or flags != member['flags']:
        raise RuntimeError('Local header mismatch')
    payload=get_range(url,total,offset+30,offset+29+nlen+xlen+member['compressed_bytes'],prefix+'-payload')
    if payload[:nlen].decode('utf8' if flags&0x800 else 'cp437') != member['name']:
        raise RuntimeError('Member name mismatch')
    data = zlib.decompress(payload[nlen+xlen:],-15) if method == 8 else payload[nlen+xlen:]
    if len(data) != member['uncompressed_bytes'] or f'{zlib.crc32(data):08x}' != member['crc32']:
        raise RuntimeError('Expanded length/CRC mismatch')
    SOURCE.mkdir(parents=True,exist_ok=True)
    destination=SOURCE/(prefix+'-'+PurePosixPath(member['name']).name)
    if destination.exists():
        if destination.read_bytes() != data:
            raise RuntimeError('Existing raw source differs')
    else:
        destination.write_bytes(data)
    receipt={'archive_url':url,'archive_bytes':total,'member':member,'path':destination.relative_to(DATA).as_posix(),'bytes':len(data),'sha256':sha(data),'crc32_valid':True,'full_archive_downloaded':False}
    write_json(REPORT/(prefix+'-source.json'),receipt)
    print(json.dumps(receipt,indent=2))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['pine','oak-directory','oak-members','oak-qsm-directory','oak-qsm-members']);args=parser.parse_args()
    if args.mode=='pine':
        d=json.loads((DATA/'reports/field-trunk-sample-v1/zip-directory.json').read_text(encoding='utf8'))
        for n in (2,3):
            m=next(m for m in d['entries'] if m['name']==f'Stem_points_Site1/site1_plot1_tree{n}.txt')
            extract(d['source'],d['total_bytes'],m,f'pine-tree{n}')
    elif args.mode.startswith('oak'):
        qsm='qsm' in args.mode
        archive,total=('QSM_trees.zip',647620748) if qsm else ('CSV_Treedata.zip',1792416621)
        prefix='oak-qsm' if qsm else 'oak-csv'
        url=f'https://zenodo.org/records/17491805/files/{archive}?download=1'
        d=directory(url,total,prefix)
        if args.mode.endswith('directory'):
            print(json.dumps(d,indent=2));return
        wanted=[m for m in d['entries'] if (m['name'].lower().endswith('.mat') if qsm else m['name'].lower().endswith('_cylinder.csv'))]
        for i,m in enumerate(wanted[:3]):
            extract(url,total,m,f'{prefix}-{i+1}')


if __name__=='__main__':
    main()
