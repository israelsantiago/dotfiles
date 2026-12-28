import os,tempfile,sys
from pathlib import Path
p=Path(__file__).resolve().parent
src=(p/"gerenciar-monitores-encore-v1.1.0.zsh").read_text().split("<<'PYMONITOR'\n",1)[1].rsplit("\nPYMONITOR",1)[0].split("try:main()",1)[0]
n={};exec(src,n)
cfg='\n'.join([n["HDMI"],n["PANEL"],'-- BEGIN PERSONAL WORKSPACES V1','-- OMARCHY-LG-LID-MONITOR-MANAGED:BEGIN','local omarchyMonitorLayoutHelper = "test"',n["START"],'hl.bind("switch:on", hl.dsp.exec_cmd(omarchyMonitorLayoutHelper .. " reconcile"))','hl.bind("switch:off", hl.dsp.exec_cmd(omarchyMonitorLayoutHelper .. " reconcile"))']).encode()
helper=(p/"helper-original.sh").read_bytes()
baseline=([("HDMI-A-1",False),("eDP-1",True)],[(i,name,"HDMI-A-1",0) for i,name in n["NAMES"].items()],[],2)
with tempfile.TemporaryDirectory() as d:
    root=Path(d);cf=root/"hyprland.lua";hf=root/"helper";cf.write_bytes(cfg);hf.write_bytes(helper);hf.chmod(0o700)
    os.environ["XDG_STATE_HOME"]=d
    n.update(paths=lambda:(cf,hf),context=lambda c:None,live=lambda:baseline,hardware=lambda:(True,True),rules=lambda:None,clean=lambda:None,watcher=lambda:"active",reload=lambda:None)
    def invoke(mode):sys.argv=["test",mode];n["main"]()
    invoke("--plan");assert cf.read_bytes()==cfg and hf.read_bytes()==helper
    invoke("--apply");assert cf.read_bytes()!=cfg and hf.read_bytes()!=helper
    invoke("--rollback");assert cf.read_bytes()==cfg and hf.read_bytes()==helper
    def failure():raise RuntimeError("simulated reload failure")
    n["reload"]=failure
    try:invoke("--apply")
    except RuntimeError:pass
    else:raise AssertionError("failure unexpectedly accepted")
    assert cf.read_bytes()==cfg and hf.read_bytes()==helper
    hf.write_bytes(n["helper_patch"](helper))
    invoke("--recover-config");assert cf.read_bytes()==cfg and hf.read_bytes()==helper
    print("TRANSACTION_TEST=PASS_PLAN_APPLY_ROLLBACK_FAILURE_PARTIAL_RECOVERY")
