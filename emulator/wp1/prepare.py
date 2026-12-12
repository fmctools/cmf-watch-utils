from pathlib import Path
import argparse,sys,struct,zlib,json,hashlib,xml.etree.ElementTree as ET,tempfile
repo=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(repo/'tooling/src'))
sys.path.insert(0,str(repo/'src'))
from cmf_watch_utils.emu.prepare import empty_app_volume
from fwkit import image as image_module, aota
parser=argparse.ArgumentParser(description="Prepare a synthetic WP1 NOR fixture; not a physical storage image")
parser.add_argument('--image',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--writable-mib',type=int,choices=range(1,15),metavar='MIB',
                    help='Add an erased 1 to 14 MiB synthetic writable FAT partition')
parser.add_argument('--format-writable',action='store_true',help='Initialize the synthetic writable volume for app and browser tests')
opts=parser.parse_args()
if opts.format_writable and opts.writable_mib is None:parser.error('--format-writable requires --writable-mib')
output=opts.output.resolve()
if output.exists():parser.error('--output must be a new directory; existing fixtures are never overwritten')
try:
 raw=opts.image.read_bytes()
except OSError as error:
 parser.error(f'Cannot read firmware: {error}')
if hashlib.sha256(raw).hexdigest()!='0ae464afecb3aa125724b2dfa37fa4a93aa8fc54c06b7be313024d713523362f':
 parser.error('Only the verified stock WP1 11.0.0.57 package is supported')
output.parent.mkdir(parents=True,exist_ok=True)
firmware=image_module.Image(raw)
payloads={'outer-'+name:firmware.decompressed(name) for name in firmware.names}
nested=payloads['outer-TEMP.bin']
_,entries=aota.parse(nested)
for entry in entries:payloads['nested-'+entry.name]=entry.stored(nested)
with tempfile.TemporaryDirectory(prefix='wp1-fixture-',dir=output.parent) as temporary:
 scratch=Path(temporary)/'fixture';scratch.mkdir()
 parts=[('fw0_para',6,2,0x1000,0x1000,None),('fw0_sys',2,4,0x10000,0x1a0000,'nested-app.bin'),('fw0_sdfs',4,5,0x1b0000,0x8000,'nested-sdfs.bin'),('nvram_fa',4,6,0x1b8000,0x1000,None),('nvram_fa',4,7,0x1b9000,0x2000,None),('nvram_us',4,8,0x1bb000,0x4000,None),('res_a',4,10,0x200000,0x400000,'outer-res.bin'),('font',4,12,0x600000,0x500000,'outer-fonts.bin'),('res_b',4,11,0xb00000,0x80000,'outer-res_b.bin'),('sdfs_k',4,20,0xb80000,0x80000,'outer-sdfs_k.bin'),('dstorage',4,249,0xc00000,0x200000,None),('runtimel',4,250,0xe00000,0x200000,None),('fw0_temp',5,254,0x1000000,0x200000,'outer-TEMP.bin')]
 if opts.writable_mib is not None:
  parts.append(('udisk',4,40,0x1200000,opts.writable_mib*0x100000,None))
 image=bytearray(b'\xff'*0x2000000)
 records=[]
 for name,kind,fid,offset,size,source in parts:
  if offset%4096 or offset+size>len(image):
   raise ValueError(f'Invalid synthetic partition bounds: {name}')
  for p in records:
   if offset<p['offset']+p['bytes'] and offset+size>p['offset']:
    raise ValueError(f'Overlapping synthetic partitions: {name}, {p["name"]}')
  record=dict(name=name,fileId=fid,offset=offset,bytes=size,source=source)
  if source:
   data=payloads[source]
   if len(data)>size:raise ValueError(f'Payload exceeds synthetic partition: {name}')
   image[offset:offset+len(data)]=data
   record.update(payloadBytes=len(data),sha256=hashlib.sha256(data).hexdigest())
  if name=='udisk' and opts.format_writable:
   data=empty_app_volume(size);image[offset:offset+size]=data
   record.update(initializedFilesystem=True,payloadBytes=len(data),sha256=hashlib.sha256(data).hexdigest())
  records.append(record)
 table=struct.pack('<4sBBHHH4x',b'ACPT',1,1,744,len(parts),24)
 table+=b''.join(struct.pack('<8sBBBBIII',n.encode(),k,f,0,0,o,s,o) for n,k,f,o,s,_ in parts)
 table=table.ljust(740,b'\0');table+=struct.pack('<I',zlib.crc32(table))
 v=ET.fromstring(firmware.xml).find('firmware_version')
 version=struct.pack('<IIII64s32s12x',0x52455646,int(v.findtext('version_code'),0),int(v.findtext('version_res'),0),0,v.findtext('version_name').encode(),v.findtext('board_name').encode())
 params=table+version+struct.pack('<I',zlib.crc32(version))
 image[0x1000:0x1000+len(params)]=params
 (scratch/'nor.bin').write_bytes(image)
 (scratch/'app.bin').write_bytes(payloads['nested-app.bin'])
 (scratch/'layout.json').write_text(json.dumps(dict(scope='Synthetic emulator fixture, NOT the physical WP1 partition table or capacity',norBytes=len(image),partitions=records,sha256=hashlib.sha256(image).hexdigest()),indent=2))
 scratch.rename(output)
 print('Synthetic emulator fixture created at', output)
