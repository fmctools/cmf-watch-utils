from pathlib import Path
import subprocess,struct,json,hashlib,argparse,shutil,tempfile
r=Path(__file__).parent
parser=argparse.ArgumentParser(description="Build the experimental WP1 compatibility ROM locally")
parser.add_argument('--sdk-root',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--arm-prefix',default='arm-none-eabi-')
opts=parser.parse_args()
if opts.output.exists():parser.error('--output must be a new directory')
math_root=opts.sdk_root.resolve()/'zephyr/framework'
math_source=math_root/'display/sw_math.c'
if not math_source.is_file():parser.error('SDK root does not contain zephyr/framework/display/sw_math.c')
compiler=shutil.which(opts.arm_prefix+'gcc')
if not compiler:parser.error('ARM GCC not found; set --arm-prefix or PATH')
cc=Path(compiler)
objcopy=shutil.which(opts.arm_prefix+'objcopy')
nm=shutil.which(opts.arm_prefix+'nm')
if not objcopy or not nm:parser.error('ARM objcopy/nm not found; set --arm-prefix or PATH')
fmt=r.parent/'rom/format.c'
target=opts.output.resolve()
target.parent.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(prefix='wp1-rom-',dir=target.parent) as temporary:
    out=Path(temporary)/'rom'
    out.mkdir()
    names=['strcpy','strncpy','strchr','strrchr','strlen','strnlen','strcmp','strncmp','strtok_r','strcat','strncat','strstr','strspn','strcspn','memcmp','memmove','probe_memcpy','probe_memset','memchr','compat_cbvprintf','compat_vsnprintf']
    args=[str(cc),'-nostdlib','-Os','-fno-builtin','-mcpu=cortex-m4','-mthumb','-Wl,-Ttext=0x8000','-Wl,-e,probe_memcpy','-o',str(out/'probe-rom.elf'),str(r/'probe-rom.S'),str(r/'probe-libc.c'),str(r/'probe-nor.c'),str(r/'probe-graphics.c'),str(fmt),str(r/'probe-rotate.c'),str(r/'probe-power.S')]
    args += ['-DNDEBUG','-I'+str(math_root/'include'),str(math_source)]
    args += ['-Wl,-u,'+n for n in names]
    subprocess.run(args+['-lc','-lgcc'],check=True)
    subprocess.run([objcopy,'-O','binary',str(out/'probe-rom.elf'),str(out/'probe-rom-code.bin')],check=True)
    symbols={line.split()[2]:int(line.split()[0],16) for line in subprocess.check_output([nm,str(out/'probe-rom.elf')],text=True).splitlines() if len(line.split())==3}
    rom=bytearray(65536);code=(out/'probe-rom-code.bin').read_bytes()
    if len(code)>0x8000:raise ValueError('Compatibility ROM code exceeds 32 KiB')
    rom[0x8000:0x8000+len(code)]=code
    audio_abi = 0x20215123
    struct.pack_into('<II', rom, 0x144, audio_abi & 0xffff0000, audio_abi & 0xffff)
    for slot,name in enumerate(names):struct.pack_into('<I',rom,0x684c+slot*4,symbols[name]|1)
    nor_names=['wp1_rom_unsupported','wp1_rom_unsupported','wp1_nor_id','wp1_nor_status','wp1_nor_write_status','wp1_nor_read','wp1_nor_write','wp1_nor_erase','wp1_nor_reset','wp1_rom_unsupported','wp1_rom_unsupported','wp1_nor_command','wp1_rom_unsupported']
    for slot,name in enumerate(nor_names):struct.pack_into('<I',rom,0x5d10+slot*4,symbols[name]|1)
    graphics={0:'wp1_blend_argb8565',1:'wp1_blend_argb8888',2:'wp1_blend_argb8888_over_argb8888',3:'sw_cos30',4:'sw_sin30',5:'wp1_rotate_point32',6:'wp1_rotate_area16',7:'wp1_rotate_configure',8:'wp1_rotate_rgb565',9:'wp1_rotate_argb8888_to_rgb565',10:'wp1_rotate_argb8888'}
    for slot in range(11):struct.pack_into('<I',rom,0x6820+slot*4,symbols[graphics.get(slot,'wp1_rom_unsupported')]|1)
    rom[0x3758:0x375c] = bytes.fromhex('dff800f0')
    struct.pack_into('<I',rom,0x375c,symbols['wp1_nor_direct_command']|1)
    struct.pack_into('<I',rom,0x68b0,symbols['wp1_battery_capacity']|1)
    (out/'probe-rom.bin').write_bytes(rom)
    (out/'probe-rom-manifest.json').write_text(json.dumps({'formatSourceSha256':hashlib.sha256(fmt.read_bytes()).hexdigest(),'mathSourceSha256':hashlib.sha256(math_source.read_bytes()).hexdigest(),'drawHeaderSha256':hashlib.sha256((math_source.parent.parent/'include/display/sw_draw.h').read_bytes()).hexdigest(),'sources':{name:hashlib.sha256((r/name).read_bytes()).hexdigest() for name in ('probe-rom.S','probe-libc.c','probe-nor.c','probe-graphics.c','probe-rotate.c','probe-power.S')},'generatorSha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'syntheticAudioAbi':{'id':f'0x{audio_abi:08x}','words':['0x144','0x148']},'graphicsSlots':graphics,'tableBase':'0x684c','slots':names,'codeBytes':len(code),'romSha256':hashlib.sha256(rom).hexdigest()},indent=2))
    print('Research ROM bytes',len(code))
    out.rename(target)
