#!/usr/bin/env zsh
emulate -L zsh
setopt ERR_EXIT NO_UNSET
umask 077
exec python3 -B - "$@" <<'PYMONITOR'
import ctypes, ctypes.util, fcntl, hashlib, json, os, re, stat, subprocess, sys, tempfile, time
from pathlib import Path

# Embedded policy/patch data
DATA = {'policy': '-- BEGIN OMARCHY EARLY MONITOR POLICY V2\ndo\n    -- Read hardware state before registering the panel rule. No subprocess,\n    -- compositor timer, workspace assignment or application launch here.\n    local function read(path)\n        local ok, value = pcall(function()\n            local f = io.open(path, "r")\n            if not f then return nil end\n            local data = f:read("*l")\n            f:close()\n            return data\n        end)\n        return ok and value or nil\n    end\n    local connected, found = false, 0\n    -- DRM card numbers vary across boots. Ambiguity keeps the panel enabled.\n    for card = 0, 63 do\n        local s = read("/sys/class/drm/card" .. card .. "-HDMI-A-1/status")\n        if s ~= nil then\n            found = found + 1\n            connected = s == "connected"\n        end\n    end\n    local hdmi = found == 1 and connected\n    local lid = read("/proc/acpi/button/lid/LID0/state")\n    local closed = lid ~= nil and lid:lower():match("^state:%s*closed%s*$") ~= nil\n    hl.monitor({ output = "eDP-1", mode = "preferred",\n        position = hdmi and "2560x0" or "0x0", scale = 1,\n        disabled = hdmi and closed })\nend\n-- END OMARCHY EARLY MONITOR POLICY V2\n', 'events': '-- BEGIN OMARCHY HDMI HOTPLUG V2\n-- Use only HDMI events; eDP changes made by the helper cannot trigger a loop.\nlocal function omarchyHdmiChanged(mon)\n    if mon and mon.name == "HDMI-A-1" then\n        hl.exec_cmd(omarchyMonitorLayoutHelper .. " hotplug")\n    end\nend\nhl.on("monitor.added", omarchyHdmiChanged)\nhl.on("monitor.removed", omarchyHdmiChanged)\n-- END OMARCHY HDMI HOTPLUG V2\nhl.exec_cmd(omarchyMonitorLayoutHelper .. " startup")\n', 'lock': '# BEGIN OMARCHY MONITOR RECONCILE V2\n# Serialize startup, hotplug and lid events, then re-read physical state.\nexec 9>"$LOG_DIR/reconcile.lock"\nflock -w 30 9 || fail "Reconciliação de monitor já em andamento."\n# END OMARCHY MONITOR RECONCILE V2\n', 'guard': '    # Never disable the panel just because DRM reports a cable. Require the\n    # external output to actually be active in this Hyprland instance.\n    hdmi_active=0\n    for attempt in {1..8}; do\n        if timeout --signal=TERM --kill-after=1s 2s "$HYPRCTL" monitors -j |\n            jq -e \'any(.[]; .name == "HDMI-A-1" and .disabled != true)\' >/dev/null; then\n            hdmi_active=1\n            break\n        fi\n        sleep 0.25\n    done\n    if [[ "$hdmi_active" -ne 1 ]]; then\n        log "HDMI não ativo no compositor; mantendo painel de fallback."\n        hypr_eval "Ativar tela interna de fallback" \\\n          \'hl.monitor({ output = "eDP-1", disabled = false, mode = "preferred", position = "0x0", scale = 1 })\'\n        exit 0\n    fi\n\n', 'focus': '# Startup/hotplug adjust outputs only. Hyprland/Encore own workspace placement.\n# Preserve the original explicit lid-event focus behavior.\nif [[ "${1:-startup}" == startup || "${1:-startup}" == hotplug ]]; then\n    log "Layout concluído sem mover workspace ou foco. Monitor principal: $target."\n    exit 0\nfi\n\n', 'idempotent': '# Do not reconfigure working outputs during startup or duplicate hotplug events.\nif [[ "${1:-startup}" == startup || "${1:-startup}" == hotplug ]]; then\n    if current="$(timeout --signal=TERM --kill-after=1s 2s "$HYPRCTL" monitors -j)" &&\n        jq -e --argjson hdmi "$hdmi_connected" --argjson lid "$lid_closed" \'\n          def active($n): any(.[]; .name == $n and .disabled != true);\n          def at($n; $x): any(.[]; .name == $n and .disabled != true and .x == $x and .y == 0);\n          if $hdmi == 1 then\n            at("HDMI-A-1"; 0) and\n              (if $lid == 1 then (active("eDP-1") | not) else at("eDP-1"; 2560) end)\n          else at("eDP-1"; 0) and (active("HDMI-A-1") | not) end\n        \' <<< "$current" >/dev/null; then\n        log "Layout de monitores já correto; nenhuma alteração."\n        exit 0\n    fi\nfi\n\n'}
PANEL='hl.monitor({ output = "eDP-1", mode = "preferred", position = "2560x0", scale = 1 })'
HDMI='hl.monitor({ output = "HDMI-A-1", mode = "preferred", position = "0x0", scale = 1 })'
START='hl.exec_cmd(omarchyMonitorLayoutHelper .. " startup")'
SENSOR='[[ -r "$LID_STATE_FILE" ]] || fail "Sensor da tampa não encontrado."'
NEW_SENSOR='[[ -r "$LID_STATE_FILE" ]] || log "Sensor da tampa indisponível; mantendo painel disponível."'
LID='lid_state="$(<"$LID_STATE_FILE")"'
NEW_LID='lid_state="$(cat "$LID_STATE_FILE" 2>/dev/null || printf unknown)"'
LG='    hypr_eval "Configurar LG" \\\n      \'hl.monitor({ output = "HDMI-A-1", disabled = false, mode = "preferred", position = "0x0", scale = 1 })\''
PRE='''    # If HDMI is not yet active, keep a safe internal output before trying it.
    if ! timeout --signal=TERM --kill-after=1s 2s "$HYPRCTL" monitors -j |
        jq -e 'any(.[]; .name == "HDMI-A-1" and .disabled != true)' >/dev/null; then
        hypr_eval "Manter painel de segurança" \\
          'hl.monitor({ output = "eDP-1", disabled = false, mode = "preferred", position = "0x0", scale = 1 })'
    fi
'''
# Exact anchors only; inversion swaps the exact same substrings.
CONFIG_PAIRS=[(PANEL,DATA["policy"].rstrip("\n")),(START,DATA["events"].rstrip("\n"))]
HELPER_PAIRS=[(SENSOR,NEW_SENSOR+"\n"+DATA["lock"].rstrip("\n")),
              (LID,NEW_LID), ('if [[ "$hdmi_connected" -eq 1 ]]; then', DATA["idempotent"]+'if [[ "$hdmi_connected" -eq 1 ]]; then'), (LG,PRE+LG+"\n\n"+DATA["guard"].rstrip("\n")),
              ('sleep 0.3\n',DATA["focus"]+'sleep 0.3\n')]
NAMES={1:"Aprendizado Rust",2:"Navegação",3:"3",4:"4",5:"5"}
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
def report(k,v):print(k+"="+json.dumps(v,ensure_ascii=False,sort_keys=True),flush=True)
def digest(b):return hashlib.sha256(b).hexdigest()
def run(*args,timeout=20,required=True):
    p=subprocess.run(args,text=True,capture_output=True,timeout=timeout,errors="replace")
    if required:check(p.returncode==0,f"{args[0]} {args[1]} rc={p.returncode}: {p.stderr.strip()[:400]}")
    return p
def hy(*args):return json.loads(run("hyprctl","-j",*args).stdout)
def transform(raw,pairs,undo=False):
    for old,new in (reversed(pairs) if undo else pairs):
        a,b=(new,old) if undo else (old,new)
        a,b=a.encode(),b.encode()
        check(raw.count(a)==1,"Âncora ausente/ambígua: "+a.decode().splitlines()[0])
        if not undo: check(b not in raw,"Alteração já presente")
        raw=raw.replace(a,b,1)
    return raw
def cfg_patch(raw,undo=False):
    check(raw.count(HDMI.encode())==1,"Regra HDMI não reconhecida")
    check(raw.count(b'OMARCHY-LG-LID-MONITOR-MANAGED:BEGIN')==1,"Integração de tampa não reconhecida")
    check(raw.count(b'hl.dsp.exec_cmd(omarchyMonitorLayoutHelper .. " reconcile")')==2,"Binds da tampa não reconhecidos")
    check(raw.count(b'-- BEGIN PERSONAL WORKSPACES V1')==1,"Regras pessoais não reconhecidas")
    return transform(raw,CONFIG_PAIRS,undo)
def helper_patch(raw,undo=False):
    check(raw.startswith(b"#!/usr/bin/env bash\n"),"Helper não corresponde à implementação Bash fornecida")
    return transform(raw,HELPER_PAIRS,undo)
def lua(src,execute=False):
    name=ctypes.util.find_library("lua5.4") or ctypes.util.find_library("lua5.3")
    check(name,"Interpretador Lua compartilhado não encontrado; nada será modificado")
    l=ctypes.CDLL(name)
    l.luaL_newstate.restype=ctypes.c_void_p
    l.lua_close.argtypes=[ctypes.c_void_p]
    l.luaL_openlibs.argtypes=[ctypes.c_void_p]
    l.luaL_loadbufferx.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_size_t,ctypes.c_char_p,ctypes.c_char_p];l.luaL_loadbufferx.restype=ctypes.c_int
    l.lua_pcallk.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_longlong,ctypes.c_void_p];l.lua_pcallk.restype=ctypes.c_int
    l.lua_tolstring.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p];l.lua_tolstring.restype=ctypes.c_char_p
    L=l.luaL_newstate();check(L,"Lua state indisponível")
    try:
        rc=l.luaL_loadbufferx(L,src,len(src),b"@monitor-policy",b"t")
        if rc==0 and execute:
            l.luaL_openlibs(L);rc=l.lua_pcallk(L,0,0,0,0,None)
        check(rc==0,"Lua: "+str(l.lua_tolstring(L,-1,None)))
    finally:l.lua_close(L)
def tests():
    pre='''
local files, rules, callbacks, calls = {}, {}, {}, {}
io.open=function(p)
  if files[p]==nil then return nil end
  return {read=function() return files[p] end,close=function() end}
end
hl={monitor=function(m) table.insert(rules,m) end,
    on=function(e,f) callbacks[e]=f end,
    exec_cmd=function(c) table.insert(calls,c) end}
local omarchyMonitorLayoutHelper="FAKE"
'''
    hd='/sys/class/drm/card7-HDMI-A-1/status';lid='/proc/acpi/button/lid/LID0/state'
    cases=[('closed',{hd:"connected",lid:"state:      closed"},True,"2560x0"),
           ('dual',{hd:"connected",lid:"state: open"},False,"2560x0"),
           ('laptop',{hd:"disconnected",lid:"state: closed"},False,"0x0"),
           ('unknown_lid',{hd:"connected"},False,"2560x0"),
           ('unknown_drm',{lid:"state: closed"},False,"0x0"),
           ('ambiguous',{hd:"connected",hd.replace("card7","card8"):"connected",lid:"state: closed"},False,"0x0")]
    for name,files,disabled,position in cases:
        setfiles="\n".join("files["+json.dumps(k)+"]="+json.dumps(v) for k,v in files.items())
        assertion='assert(#rules==1 and rules[1].disabled=='+str(disabled).lower()+' and rules[1].position=="'+position+'")'
        lua((pre+setfiles+"\n"+DATA["policy"]+"\n"+assertion+"\n"+DATA["events"]+'''
assert(#calls==1 and calls[1]=="FAKE startup")
callbacks["monitor.added"]({name="eDP-1"}); callbacks["monitor.removed"]({name="eDP-1"})
assert(#calls==1)
callbacks["monitor.added"]({name="HDMI-A-1"});callbacks["monitor.removed"]({name="HDMI-A-1"})
assert(#calls==3 and calls[2]=="FAKE hotplug" and calls[3]=="FAKE hotplug")
''').encode(),True)
        report("LUA_TEST",name+":PASS")
    for pairs in (CONFIG_PAIRS,HELPER_PAIRS):
        original="\n".join(a for a,b in pairs).encode()
        edited=transform(original,pairs)
        check(transform(edited,pairs,True)==original,"Rollback round-trip")
        try:transform(original+original,pairs)
        except RuntimeError:pass
        else:raise RuntimeError("Conflito não rejeitado")
    print("SELF_TEST=PASS")
def paths():
    h=Path.home()
    cfg=(Path(os.environ.get("XDG_CONFIG_HOME") or h/".config")/"hypr/hyprland.lua").resolve(strict=True)
    helper=(h/".local/bin/omarchy-hyprland-monitor-layout").resolve(strict=True)
    for p in (cfg,helper):
        check(p.is_file() and p.stat().st_uid==os.getuid(),"Arquivo inválido ou de outro usuário")
    return cfg,helper
def atomic(p,old,new):
    check(p.read_bytes()==old,"Arquivo alterado externamente: "+str(p))
    fd,tmp=tempfile.mkstemp(prefix=".monitor-v2-",suffix=".tmp",dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            os.fchmod(f.fileno(),stat.S_IMODE(p.stat().st_mode));f.write(new);f.flush();os.fsync(f.fileno())
        check(p.read_bytes()==old,"Conflito de escrita")
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def hardware():
    rows=[]
    for p in Path("/sys/class/drm").glob("card*-HDMI-A-1/status"):
        try:rows.append(p.read_text().strip())
        except OSError:pass
    try:lid=Path("/proc/acpi/button/lid/LID0/state").read_text().strip().lower()
    except OSError:lid=""
    hdmi=rows==["connected"];closed=bool(re.fullmatch(r"state:\s*closed",lid))
    report("DRM_HDMI",rows);report("LID_STATE",lid or "UNKNOWN")
    return hdmi,closed
def live():
    monitors=sorted((m["name"],m.get("disabled",False)) for m in hy("monitors","all"))
    ws=sorted((w["id"],w["name"],w.get("monitor"),w["windows"]) for w in hy("workspaces"))
    clients=sorted((x["address"],x.get("class",""),x["workspace"]["id"],x.get("monitor"),tuple(x.get("at",[])),tuple(x.get("size",[])),x.get("floating"),x.get("fullscreen"),tuple(x.get("grouped") or [])) for x in hy("clients") if x.get("mapped",True))
    return monitors,ws,clients,hy("activeworkspace").get("id")
def show(s):
    report("MONITORS",s[0]);report("WORKSPACES",s[1]);report("ACTIVE_WORKSPACE",s[3])
    report("WINDOWS",[{"class":x[1],"workspace":x[2],"geometry":list(x[4])+list(x[5])} for x in s[2]])
def clean():
    r=run("hyprctl","configerrors");check(r.stdout.strip().lower() in ("","no errors","no errors found","ok"),"Hyprland reportou erros de configuração")
def context(cfg):
    sig=os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    check(sig,"Execute no terminal da sessão Hyprland")
    check(str(hy("version").get("version","")).lstrip("v")=="0.57.2","Versão diferente de Hyprland 0.57.2")
    ins=[x for x in hy("instances") if x.get("instance")==sig]
    check(len(ins)==1,"Instância ambígua")
    proc=Path("/proc")/str(ins[0]["pid"]);check(proc.stat().st_uid==os.getuid(),"Compositor de outro usuário")
    args=proc.joinpath("cmdline").read_bytes().split(b"\0")
    for i,a in enumerate(args):
        if a in (b"-c",b"--config"):check(i+1<len(args) and Path(os.fsdecode(args[i+1])).resolve()==cfg,"Config alternativa")
        if a.startswith(b"--config="):check(Path(os.fsdecode(a.split(b"=",1)[1])).resolve()==cfg,"Config alternativa")
def rules():
    rs=hy("workspacerules")
    check(len(rs)==5,"Número de regras persistentes diferente de cinco")
    for i,n in NAMES.items():
        rr=[r for r in rs if str(r.get("workspaceString"))==str(i)]
        check(len(rr)==1 and rr[0].get("persistent") is True and rr[0].get("defaultName")==n and not rr[0].get("monitor"),"Regra persistente divergente")
def watcher():return run("systemctl","--user","is-active","encore-watch.service",required=False).stdout.strip()
def reload():
    r=run("hyprctl","reload");check(r.stdout.strip().lower()=="ok","Reload não confirmado")
    time.sleep(3);clean()
def helper_syntax(b):
    p=subprocess.run(["bash","-n"],input=b,capture_output=True)
    check(p.returncode==0,"Sintaxe do helper: "+p.stderr.decode(errors="replace"))
def main():
    mode=sys.argv[1] if len(sys.argv)==2 else "--status" if len(sys.argv)==1 else ""
    check(mode in ("--plan","--apply","--status","--rollback","--recover-config","--self-test"),"Use --plan, --apply, --status, --rollback, --recover-config, --self-test")
    if mode=="--self-test":tests();return
    check(os.getuid()!=0,"Execute como usuário normal")
    cfg,helper=paths();c=cfg.read_bytes();h=helper.read_bytes()
    cp=b"-- BEGIN OMARCHY EARLY MONITOR POLICY V2" in c
    hp=b"# BEGIN OMARCHY MONITOR RECONCILE V2" in h
    report("CONFIG",str(cfg));report("HELPER",str(helper));report("POLICY_INSTALLED",cp and hp)
    offline=mode=="--recover-config"
    if not offline:
        context(cfg);before=live();show(before);report("WATCHER",watcher())
        hdmi,closed=hardware();rules();clean()
        if mode=="--status":print("RESULT=STATUS_ONLY");return
    undo=mode in ("--rollback","--recover-config")
    if mode=="--apply" and cp and hp:
        check(cfg_patch(c,True) and helper_patch(h,True),"Política instalada alterada")
        print("RESULT=ALREADY_INSTALLED");return
    if offline:
        check(cp or hp,"Nenhum bloco V2 encontrado")
        cn=cfg_patch(c,True) if cp else c
        hn=helper_patch(h,True) if hp else h
    else:
        check(cp==hp and cp==undo,"Estado parcial ou modo incompatível")
        cn=cfg_patch(c,undo);hn=helper_patch(h,undo)
    check((cn==c or cfg_patch(cn,not undo)==c) and (hn==h or helper_patch(hn,not undo)==h),"Roundtrip falhou")
    lua(cn);helper_syntax(hn);tests()
    report("LUA_FULL_PARSE_ONLY","PASS_NO_EXECUTION");report("HELPER_BASH_SYNTAX","PASS")
    report("CONFIG_BEFORE_SHA256",digest(c));report("CONFIG_AFTER_SHA256",digest(cn))
    report("HELPER_BEFORE_SHA256",digest(h));report("HELPER_AFTER_SHA256",digest(hn))
    if mode=="--plan":print("RESULT=PASS_PLAN_NO_CHANGES");return
    if not offline and not undo:
        check(hdmi and closed and {n for n,d in before[0] if not d}=={"HDMI-A-1"},"Aplicação inicial somente com o cenário HDMI ativo e tampa fechada já validado")
        check({(w[0],w[1]) for w in before[1]}==set(NAMES.items()),"Topologia divergente")
        check(watcher()=="active","Watcher Encore não está ativo")
    root=Path(os.environ.get("XDG_STATE_HOME") or Path.home()/".local/state")/"omarchy-monitor-policy-v2"
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    check(root.stat().st_uid==os.getuid() and not root.is_symlink(),"Diretório de backup inválido")
    with (root/"lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        backup=Path(tempfile.mkdtemp(prefix="change-",dir=root))
        for name,data in (("hyprland.before.lua",c),("hyprland.after.lua",cn),("helper.before.sh",h),("helper.after.sh",hn)):
            (backup/name).write_bytes(data)
        report("BACKUP",str(backup))
        order=[(helper,h,hn),(cfg,c,cn)] if not undo else [(cfg,c,cn),(helper,h,hn)]
        done=[]
        try:
            if not offline:check(live()==before,"Sessão mudou durante validação")
            for p,old,new in order:
                if old!=new:atomic(p,old,new);done.append((p,old,new))
            if not offline:
                reload();rules()
                after=live();show(after)
                check(watcher()=="active","Watcher deixou de estar ativo")
                if not undo:check(after==before,"Estado real divergiu após aplicação")
                report("LIVE_STATE_MATCH",after==before)
        except BaseException:
            for p,old,new in reversed(done):
                if p.read_bytes()==new:atomic(p,new,old)
                else:report("ROLLBACK_CONFLICT",str(p))
            if not offline and done:
                try:reload();report("LIVE_STATE_MATCH_AFTER_ROLLBACK",live()==before)
                except Exception as e:report("ROLLBACK_RELOAD_ERROR",str(e))
            raise
    print("ENCORE_CONFIG_AND_ACTIVATION=NOT_MODIFIED")
    print("RESULT="+("PASS_RECOVERY_RELOGIN_IF_NEEDED" if offline else "PASS_ROLLBACK" if undo else "PASS_EARLY_MONITOR_POLICY_AWAITING_REBOOT"))
try:main()
except Exception as e:
    report("ERROR",str(e));print("RESULT=FAIL_OR_INCOMPLETE");sys.exit(1)

PYMONITOR
