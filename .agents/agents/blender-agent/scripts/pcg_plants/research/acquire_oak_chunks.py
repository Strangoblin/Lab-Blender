"""Exact 128KiB range chunks for the three selected oak CSV members.

Some public-object gateways stall large ranges; bounded small ranges retain
CRC-checked member extraction without downloading 1.79GB. Eight workers max.
"""
import concurrent.futures
import hashlib
import json
import re
import struct
import subprocess
import zlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[6]
DATA=ROOT/'Data/261018-PCG-Plants'
REPORT=DATA/'reports/trunk-prototypes-v1/oak-chunks'
SOURCE=DATA/'sources/trunk-prototypes-v1'
URL='https://zenodo.org/records/17491805/files/CSV_Treedata.zip?download=1'
TOTAL=1792416621


def request(start,end,name):
    body=REPORT/(name+'.bin');header=REPORT/(name+'.headers.txt');receipt=REPORT/(name+'.json')
    size=end-start+1
    if receipt.exists():
        r=json.loads(receipt.read_text());raw=body.read_bytes() if body.exists() else b''
        if r['range']!=[start,end] or r['sha256']!=hashlib.sha256(raw).hexdigest():raise RuntimeError('Prior evidence mismatch')
    else:
        if body.exists() or header.exists():raise RuntimeError('Unrecorded evidence')
        out=subprocess.run(['curl.exe','-f','-sS','-L','--connect-timeout','8','--max-time','30','--max-filesize',str(size),'--range',f'{start}-{end}','--dump-header',str(header),'--output',str(body),'--write-out','%{http_code} %{size_download}',URL],capture_output=True,text=True)
        raw=body.read_bytes() if body.exists() else b''
        tokens=out.stdout.strip().split();status=int(tokens[-2]) if len(tokens)>=2 else 0
        matches=re.findall(r'(?im)^content-range:\s*bytes (\d+)-(\d+)/(\d+)\s*$',header.read_text(encoding='latin1') if header.exists() else '')
        actual=list(map(int,matches[-1])) if matches else None
        r={'url':URL,'range':[start,end],'content_range':actual,'http_status':status,'curl_exit':out.returncode,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'stderr':out.stderr,'body':body.relative_to(DATA).as_posix(),'headers':header.relative_to(DATA).as_posix()}
        receipt.write_text(json.dumps(r,indent=2)+'\n')
    if r['http_status']==206 and r['content_range']==[start,end,TOTAL] and len(raw)==size and r['curl_exit']==0:return raw
    if r['http_status']==206 and r['content_range']==[start,end,TOTAL] and 0<len(raw)<size and r['curl_exit']==28:
        return raw+request(start+len(raw),end,name+'-continued')
    if r['http_status']==0 and not raw and r['curl_exit'] in (7,28,35) and name.count('-retry')<3:
        return request(start,end,name+'-retry')
    raise RuntimeError('Response not exact HTTP206')


def main():
    REPORT.mkdir(parents=True,exist_ok=True);SOURCE.mkdir(parents=True,exist_ok=True)
    entries=json.loads((DATA/'reports/trunk-prototypes-v1/oak-csv-directory-direct.json').read_text())
    for label in ('B3','B4','B5'):
        m=next(e for e in entries if e['name']==label+'_cylinder.csv')
        # One header range plus bounded chunks of the complete member payload.
        header=request(m['local_offset'],m['local_offset']+29,label+'-header')
        f=struct.unpack('<4s5H3I2H',header)
        if f[0]!=b'PK\x03\x04' or f[2]!=m['flags'] or f[3]!=m['method']:raise RuntimeError('Header mismatch')
        offset=m['local_offset']+30;size=f[-2]+f[-1]+m['compressed_bytes'];chunk_size=131072
        tasks=[(offset+i,min(offset+i+chunk_size-1,offset+size-1),f'{label}-chunk-{i//chunk_size:04d}') for i in range(0,size,chunk_size)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            chunks=list(pool.map(lambda p:request(*p),tasks))
        payload=b''.join(chunks)
        if payload[:f[-2]].decode('utf8' if m['flags']&0x800 else 'cp437')!=m['name']:raise RuntimeError('Member name mismatch')
        raw=zlib.decompress(payload[f[-2]+f[-1]:],-15)
        if len(raw)!=m['uncompressed_bytes'] or f'{zlib.crc32(raw):08x}'!=m['crc32']:raise RuntimeError('Length/CRC mismatch')
        destination=SOURCE/(label+'_cylinder.csv')
        if destination.exists() and destination.read_bytes()!=raw:raise RuntimeError('Existing source mismatch')
        destination.write_bytes(raw)
        receipt={'archive_url':URL,'archive_bytes':TOTAL,'member':m,'path':destination.relative_to(DATA).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'crc32_valid':True,'full_archive_downloaded':False,'request_receipts':[p.relative_to(DATA).as_posix() for p in sorted(REPORT.glob(label+'-*.json'))]}
        (REPORT/(label+'-source.json')).write_text(json.dumps(receipt,indent=2)+'\n')
        print(json.dumps({'id':label,'path':str(destination),'bytes':len(raw),'sha256':receipt['sha256']}),flush=True)


if __name__=='__main__':main()
