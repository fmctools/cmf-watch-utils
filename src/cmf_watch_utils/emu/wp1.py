from pathlib import Path
import json
import shutil
from importlib.resources import files

from .image import require
from .preview import wp1_ui_preview
from .vm import child, executable, headless, live, runtime_env


def run(args, profile):
    for name in ("nand", "ota_image", "ota_snapshot", "nand_export", "host_mic", "watch_face", "fmc_face", "hci_port"):
        require(not getattr(args, name, None), f"WP1 does not yet support --{name.replace('_','-')}")
    require(not args.wav and args.audio in (None,"auto","none"), "WP1 packaged audio integration is not verified")
    base, _, _ = profile.fixtures(args.fixtures)
    data=bytearray((args.nor or base).read_bytes())
    require(len(data)==profile.model.nor_bytes,"Invalid virtual NOR size")
    if args.app:
        app=args.app.read_bytes();profile.model.validate_app(app)
        if args.sdfs:profile.model.sdfs.stage(data,args.sdfs.read_bytes())
    else:
        require(not args.sdfs,"--sdfs requires --app")
        app=profile.stock_app(data)
        if args.watch_face_preview:app=wp1_ui_preview(app)
    profile.model.app.stage(data,app)
    require(args.rom.is_file() and args.rom.stat().st_size==65536,"Expected a 64 KiB WP1 compatibility ROM")
    args.output.mkdir(parents=True,exist_ok=False)
    nor=args.output/"nor.bin";nor.write_bytes(data)
    rom=args.output/"probe-rom.bin";shutil.copyfile(args.rom,rom)
    (args.output/"input.txt").touch()
    inputs=json.loads(files(__package__).joinpath("wp1-inputs.json").read_text(encoding="utf-8"))
    def tcl(value):
        text=str(value)
        require(not any(char in text for char in "{}\\\n\r"),"Invalid control metadata")
        return "{"+text+"}"
    values=[item[key] for item in inputs for key in ("name","label","min","max","default")]
    (args.output/"model-inputs.tcl").write_text("set wp1Inputs {"+" ".join(map(tcl,values))+"}\n",encoding="utf-8")
    env=runtime_env(args,profile.model,FRAME=args.output/"frame.ppm",INPUT=args.output/"input.txt",MOTOR_LOG=args.output/"motor.log")
    argv=[executable(args.qemu,env),"-M",profile.model.machine,"-L",str(args.output),"-bios",str(nor),
          "-display","none","-monitor","none","-serial","none","-chardev",f"file,id=wp1-console,path={args.output/'uart0.log'}",
          "-icount","shift=3,align=off"]
    if args.trace_mmio:argv += ["-d","unimp,guest_errors","-D",str(args.output/"mmio.log")]
    if args.gdb_port:argv += ["-gdb",f"tcp:127.0.0.1:{args.gdb_port}"]
    require(not args.qmp_port,"WP1 external monitor sessions are not yet integrated")
    report={"profile":profile.name,"version":profile.stock_version,"storage":"synthetic_nor","physical_capacity_verified":False}
    try:
        if args.headless:
            report["registers"]=headless(args,argv,env,args.output)
        else:
            live(args,argv,env,args.output,profile.stock_version,True,profile)
        uart=(args.output/"uart0.log").read_text(encoding="utf-8",errors="replace")
        log=(args.output/"qemu.log").read_text(encoding="utf-8",errors="replace")
        require("ZEPHYR FATAL" not in uart and "Unsupported WP1" not in log and "unsupported" not in log.lower(),"WP1 hit an unsupported or fatal path; inspect run logs")
        require((args.output/"frame.ppm").is_file(),"WP1 did not render a frame")
        report["outcome"]="completed"
    except BaseException as error:
        report.update(outcome="failed",error=str(error));raise
    finally:
        (args.output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report
