#!/usr/bin/env python3
"""Read-only audit and reproducible rendering of the accepted Encore adapter.
No restore, save, process signals, installed config writes or systemd changes.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "v0.9.1"
BINARY_SHA = "d5c3e9670803b07993181b6062360dc279099e2353931a8edf6722591197b36f"
PACKAGE_SHA = "1e0b886a5b77a758a4352ff16e666b9645c2c7ea95657680bc2034ac93f3bd95"
TARGET = "encore-hyprland-session.target"
UNIT = "encore-watch.service"
EVENTS = ("started", "logging_out", "rebooting", "shutting_down")
KEYS = ("HYPRLAND_INSTANCE_SIGNATURE", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "XDG_CURRENT_DESKTOP")
ASSETS = {
    "session_hook.py": "1e16aae371443f13d870b6193d6e8267828839ab91a0f5bbc4e6c8d731777703",
    "post-boot-restore.sh": "d473bd70c3a6d59aa7a2cc4f89338307460af610581da028e4f6f7ef3fd756c0",
    "ENCORE-LICENSE.txt": "de967f49700b8f4638a3c71e9ecc140454784724401ad1238c158ca23db2b1bb",
}

def require(ok, label):
    if not ok:
        raise RuntimeError(label)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path, limit=128*1024*1024):
    require(path.is_file() and not path.is_symlink() and path.stat().st_uid == os.getuid()
            and path.stat().st_size <= limit, "INVALID_OWNED_FILE:" + path.name)
    return path.read_bytes()

def safe(path):
    require(path.is_absolute() and re.fullmatch(r"/[a-zA-Z0-9_./-]+", str(path)) and ".." not in path.parts,
            "UNSUPPORTED_PATH")
    return path

def render(home, config, state, noc):
    home, config, state, noc = map(safe, (home, config, state, noc))
    managed = home / ".local/lib/encore-ubuntu"
    binary = home / ".local/bin/encore"
    systemd = config / "systemd/user"
    cmd = "/usr/bin/python3 " + str(managed / "session_hook.py")
    hook = "[hooks]\n" + "".join(f'{ev} = "{cmd} {"started" if ev == "started" else "leaving"}"\n' for ev in EVENTS)
    target = "[Unit]\nDescription=Encore Hyprland Noctalia lifecycle\nWants=encore-watch.service\n"
    service = f"""[Unit]
Description=Encore native watcher (Ubuntu Hyprland Noctalia)
PartOf={TARGET}
ConditionEnvironment=HYPRLAND_INSTANCE_SIGNATURE
ConditionEnvironment=XDG_CURRENT_DESKTOP=Hyprland:Noctalia
StartLimitIntervalSec=120
StartLimitBurst=5

[Service]
Type=exec
ExecStart={binary} watch
Restart=on-failure
RestartSec=5
TimeoutStopSec=8
Slice=session.slice
Environment="HOME={home}"
Environment="XDG_CONFIG_HOME={config}"
Environment="XDG_STATE_HOME={state}"
"""
    runtime = json.dumps({"binary":str(binary),"HOME":str(home),"XDG_CONFIG_HOME":str(config),"XDG_STATE_HOME":str(state)},indent=2)
    return {binary:BINARY_SHA, **{managed/name: digest for name,digest in ASSETS.items()},
            managed/"runtime.json":sha(runtime.encode()),systemd/TARGET:sha(target.encode()),
            systemd/UNIT:sha(service.encode()),noc/"90-encore-ubuntu.toml":sha(hook.encode())}

def run(*argv, env=None):
    return subprocess.run(argv, check=True, capture_output=True, text=True, timeout=15, env=env).stdout.strip()

def show(name, prop):
    return run("systemctl","--user","show",name,"-p",prop,"--value")

def procenv(proc):
    require(proc.stat().st_uid == os.getuid(), "FOREIGN_PROCESS")
    return dict((os.fsdecode(k),os.fsdecode(v)) for item in (proc/"environ").read_bytes().split(b"\0")
                for k,sep,v in [item.partition(b"=")] if sep)

def real_shell():
    hits=[]
    for p in Path("/proc").iterdir():
        try:
            if p.name.isdigit() and p.stat().st_uid==os.getuid() and Path(os.readlink(p/"exe")).name=="noctalia":
                hits.append(p)
        except OSError:
            continue
    require(len(hits)==1,"NOCTALIA_PROCESS_NOT_UNIQUE")
    return procenv(hits[0])

def verify_manifest(manifest, expected):
    require(manifest.get("version")==PIN and manifest.get("files")=={str(p):v for p,v in expected.items()},
            "MANIFEST_DIFFERS_FROM_PINNED_RENDER")
    for p,v in expected.items():
        require(sha(read(p))==v, "DIGEST_MISMATCH:"+p.name)

def asset_check():
    for name,digest in ASSETS.items():
        require(sha((HERE/name).read_bytes())==digest,"REPOSITORY_ASSET_MISMATCH:"+name)

def audit():
    require(os.getuid()!=0,"DO_NOT_USE_SUDO")
    asset_check()
    shell=real_shell()
    manager=dict(line.split("=",1) for line in run("systemctl","--user","show-environment").splitlines() if "=" in line)
    require(shell.get("XDG_CURRENT_DESKTOP")=="Hyprland:Noctalia" and shell.get("XDG_SESSION_DESKTOP")=="hyprland-noctalia"
            and shell.get("XDG_SESSION_TYPE")=="wayland" and all(shell.get(k) and manager.get(k)==shell[k] for k in KEYS),
            "SESSION_CONTEXT_MISMATCH")
    home=Path(shell.get("HOME") or Path.home())
    require(home==Path.home(),"HOME_MISMATCH")
    config=Path(shell.get("XDG_CONFIG_HOME") or home/".config")
    state=Path(shell.get("XDG_STATE_HOME") or home/".local/state")
    noc=Path(shell.get("NOCTALIA_CONFIG_HOME") or config)/"noctalia"
    managed=home/".local/lib/encore-ubuntu"
    binary=home/".local/bin/encore"
    expected=render(home,config,state,noc)
    verify_manifest(json.loads(read(managed/"manifest.json")),expected)
    print("PINNED_INSTALLATION=PASS")
    # Use the running Noctalia process environment, not a potentially stale terminal.
    env=dict(shell,HOME=str(home),XDG_CONFIG_HOME=str(config),XDG_STATE_HOME=str(state))
    require("0.57.2" in run("hyprctl","-j","version",env=env),"UNVALIDATED_HYPRLAND")
    require("noctalia 5.8.0" in run("dpkg-query","-W","-f=${Package} ${Version}\n","noctalia"),"UNVALIDATED_NOCTALIA")
    require(run(binary,"--version",env=env)=="encore "+PIN.removeprefix("v"),"BINARY_VERSION_MISMATCH")
    for name in (TARGET,UNIT):
        require(show(name,"FragmentPath")==str(config/"systemd/user"/name) and show(name,"ActiveState")=="active",
                "UNIT_NOT_ACTIVE_OR_FOREIGN:"+name)
    proc=Path("/proc")/show(UNIT,"MainPID")
    require((proc/"exe").resolve()==binary.resolve(),"WATCHER_BINARY_MISMATCH")
    penv=procenv(proc)
    require(all(penv.get(k)==env.get(k) for k in (*KEYS,"XDG_STATE_HOME")),"WATCHER_CONTEXT_MISMATCH")
    status=json.loads(run(binary,"status","--json",env=env))
    require(status["watcher_running"] is True and not status["restore_active"] and not status["session_ending"],
            "WATCHER_NOT_IDLE")
    print("WATCHER=PASS")
    print("AUTO_RESTORE_ARMED="+str((managed/"restore-enabled").is_file()).upper())
    native=config/"encore/config.toml"
    data=tomllib.loads(read(native,2*1024*1024).decode()) if native.exists() else {}
    # Report only expected allowlisted key names, never environment values.
    reader_keys={"CALIBRE_QT_PREFIX","LD_LIBRARY_PATH","OPENSSL_MODULES"}
    global_keys=set(data.get("capture_env",[]))
    scoped=data.get("app_capture_env",{})
    print("READER_GLOBAL_CAPTURE_KEYS="+str(sorted(reader_keys & global_keys)))
    print("READER_SCOPED_CAPTURE_KEYS="+str(sorted(reader_keys & set(scoped.get("calibre-ebook-viewer",[])))))
    print("ZEDITOR_IN_NOCTALIA_PATH="+str(bool(shutil.which("zeditor",path=env.get("PATH",os.defpath)))).upper())
    print("RESULT=PASS_DOTFILES_PINNED_RUNTIME_AUDIT")

if __name__=="__main__":
    try:
        require(sys.argv[1:]==["--audit"],"USAGE: python3 -IB audit.py --audit")
        audit()
    except Exception as exc:
        print("RESULT=FAIL_OR_INCOMPLETE",file=sys.stderr)
        print("DIAGNOSTIC="+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__),file=sys.stderr)
        raise SystemExit(1)
