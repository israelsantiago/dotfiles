import os, json, subprocess, tempfile
from pathlib import Path
p=Path(__file__).resolve().parent
# Generate the helper from the exact versioned launcher, not a second implementation.
src=(p/"gerenciar-monitores-encore-v1.1.0.zsh").read_text().split("<<'PYMONITOR'\n",1)[1].rsplit("\nPYMONITOR",1)[0].split("try:main()",1)[0]
namespace={}
exec(src,namespace)
original=(p/"helper-original.sh").read_bytes()
candidate=namespace["helper_patch"](original)
assert namespace["helper_patch"](candidate,True)==original
namespace["helper_syntax"](candidate)
mock='''#!/usr/bin/env python3
import json,os,sys,re
from pathlib import Path
state=Path(os.environ["MOCK_STATE"]); d=json.loads(state.read_text()); args=sys.argv[1:]
log=Path(os.environ["MOCK_CALLS"])
if args==["monitors","all"]:print("ok")
elif args==["monitors","-j"]:print(json.dumps(d))
elif args==["activeworkspace","-j"]:print(json.dumps({"id":2,"monitor":"HDMI-A-1"}))
elif args[0]=="eval":
    expr=args[1]
    with log.open("a") as f:f.write(expr+"\\n")
    if "hl.monitor" in expr:
        name=re.search('output = "([^"]+)"',expr)[1]
        d=[x for x in d if x["name"]!=name]
        if "disabled = true" not in expr and not(name=="HDMI-A-1" and os.environ["MOCK_HDMI_FAIL"]=="1"):
            x=2560 if 'position = "2560x0"' in expr else 0
            d.append({"name":name,"x":x,"y":0,"disabled":False})
        state.write_text(json.dumps(d))
    print("ok")
else:sys.exit(2)
'''
def m(name,x=0):return {"name":name,"x":x,"y":0,"disabled":False}
hd=m("HDMI-A-1");ed=m("eDP-1");right=m("eDP-1",2560)
def case(name,physical,lid,initial,mode,failed,expected,dispatch=False,noop=False):
    with tempfile.TemporaryDirectory() as path:
        t=Path(path);b=t/"hyprctl";b.write_text(mock);b.chmod(0o700)
        drm=t/"drm/card7-HDMI-A-1";drm.mkdir(parents=True);(drm/"status").write_text(physical)
        l=t/"lid";l.write_text(lid);s=t/"monitors";s.write_text(json.dumps(initial));calls=t/"calls";calls.touch()
        env={**os.environ,"PATH":str(t)+":"+os.environ["PATH"],"XDG_STATE_HOME":str(t/"state"),"DRM_SYSFS_ROOT":str(t/"drm"),"LID_STATE_FILE":str(l),"MOCK_STATE":str(s),"MOCK_CALLS":str(calls),"MOCK_HDMI_FAIL":str(int(failed))}
        helper=t/"helper-candidate.sh";helper.write_bytes(candidate)
        r=subprocess.run(["bash",str(helper),mode],env=env,text=True,capture_output=True,timeout=20)
        assert r.returncode==0,(name,r.stderr)
        actual=json.loads(s.read_text());assert sorted(actual,key=lambda x:x["name"])==sorted(expected,key=lambda x:x["name"]),(name,actual,expected)
        command=calls.read_text()
        assert ("hl.dispatch" in command)==dispatch,(name,command)
        if noop:assert not command,(name,command)
        if failed:assert "disabled = true" not in command,(name,command)
        print("HELPER_RUNTIME_MOCK="+name+":PASS")
case("startup_already_correct","connected","state: closed",[hd],"startup",False,[hd],noop=True)
case("startup_both_closed","connected","state: closed",[hd,right],"startup",False,[hd])
case("unplug_fallback","disconnected","state: closed",[],"hotplug",False,[ed])
case("replug_closed","connected","state: closed",[ed],"hotplug",False,[hd])
case("open_lid_dual","connected","state: open",[hd],"reconcile",False,[hd,right],dispatch=True)
case("open_lid_already_dual","connected","state: open",[hd,right],"startup",False,[hd,right],noop=True)
case("hdmi_never_active","connected","state: closed",[],"startup",True,[ed])
case("unknown_sensor","connected","unknown",[hd],"startup",False,[hd,right])
print("HELPER_MOCKS=PASS_8_OF_8")
