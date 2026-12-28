"""Noctalia lifecycle adapter. Native Encore captures and restores all windows.
No app allowlist, custom launch commands, process signals or startup sleeps.
Explicit departure captures mapped windows even if a previous restore is pending.
"""
import os, sys, json, subprocess, fcntl, hashlib, re, shutil, time, tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit,unquote

TARGET='encore-hyprland-session.target'
UNIT='encore-watch.service'
KEYS=('HYPRLAND_INSTANCE_SIGNATURE','WAYLAND_DISPLAY','XDG_RUNTIME_DIR','XDG_CURRENT_DESKTOP')
DESKTOP='Hyprland:Noctalia'
MAX=16*1024*1024
DEADLINE=None

def require(ok,msg):
    if not ok: raise RuntimeError(msg)

def run(*args,timeout=20,env=None):
    if DEADLINE is not None:
        timeout=min(timeout,DEADLINE-time.monotonic())
        require(timeout>0,'Orçamento do hook de saída esgotado')
    return subprocess.run(args,check=True,capture_output=True,text=True,timeout=timeout,env=env).stdout.strip()

def system(*args,timeout=20):
    return run('systemctl','--user',*args,timeout=timeout)

def manager():
    return dict(line.split('=',1) for line in system('show-environment',timeout=3).splitlines() if '=' in line)

def context(env,m):
    return (env.get('XDG_CURRENT_DESKTOP')==DESKTOP and env.get('XDG_SESSION_DESKTOP')=='hyprland-noctalia'
            and env.get('XDG_SESSION_TYPE')=='wayland' and all(env.get(k) and env[k]==m.get(k) for k in KEYS))

def identity(signature):
    require(re.fullmatch(r'[a-zA-Z0-9_-]+',signature),'Assinatura Hyprland inválida')
    return hashlib.sha256(signature.encode()).hexdigest()

def digest(raw):return hashlib.sha256(raw).hexdigest()

def boot():return digest(Path('/proc/sys/kernel/random/boot_id').read_text().strip().encode())

def read(path,limit=MAX):
    require(path.is_file() and not path.is_symlink() and path.stat().st_uid==os.getuid()
            and path.stat().st_size<=limit,'Arquivo inválido: '+path.name)
    return path.read_bytes()

def exists(path):return os.path.lexists(path)

def private_dir(path):
    path.mkdir(mode=0o700,parents=True,exist_ok=True)
    require(path.is_dir() and not path.is_symlink() and path.stat().st_uid==os.getuid()
            and path.stat().st_mode & 0o077==0,'Diretório de evidência não privado')

def atomic(path,data):
    private_dir(path.parent)
    if exists(path):require(not path.is_symlink() and path.is_file() and path.stat().st_uid==os.getuid(),'Arquivo de destino externo')
    fd,name=tempfile.mkstemp(prefix='.encore-fidelity-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchmod(f.fileno(),0o600);f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
        dirfd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(dirfd)
        finally:os.close(dirfd)
    finally:
        if os.path.exists(name):os.unlink(name)

def write_json(path,value):atomic(path,json.dumps(value,ensure_ascii=False,indent=2).encode())

def read_layout(raw):
    data=json.loads(raw)
    require(data.get('schema')==1 and data.get('name')=='last' and isinstance(data.get('windows'),list),'Layout last inválido')
    require(all(isinstance(w.get('class'),str) and w['class'] and isinstance(w.get('pid'),int) and
                isinstance(w.get('workspace_id'),int) for w in data['windows']),'Entrada inválida')
    return data

def live_keys(rows):
    return Counter((c['class'].lower(),c['pid'],c['workspace']['id']) for c in rows
                   if c.get('mapped',True) and c.get('class'))

def saved_keys(doc):
    return Counter((w['class'].lower(),w['pid'],w['workspace_id']) for w in doc['windows'] if not w.get('disabled'))

def classes(keys):
    out=Counter()
    for (cls,_,_),n in keys.items():out[cls]+=n
    return dict(out)

def live(env):return live_keys(json.loads(run('hyprctl','-j','clients',env=env,timeout=3)))

def pending_active(path,signature):
    if not exists(path):return False
    try:
        data=json.loads(read(path))
        return data['instance']==signature and data['expires_at']>int(time.time())
    except (OSError,ValueError,RuntimeError,KeyError,TypeError):return True

def validate_capture(before,after,actual):
    # A layout contains the windows selected by Encore's native capture rules.
    # Unmapped/excluded windows never become our own relaunch recipes.
    require(before==after,'Janelas mudaram durante a captura de saída')
    require(not (actual-after),'Captura contém janela que não está mais mapeada')
    require(bool(actual) or not after,'Captura vazia apesar de janelas mapeadas')
    return classes(after-actual)

def safe_name(value):
    return re.sub(r'[^a-zA-Z0-9_.@+:-]','_',str(value))[:160]

def program_state(argv,cwd,env):
    if not isinstance(argv,list) or not argv or not isinstance(argv[0],str) or not argv[0]:return 'EMPTY'
    prog=argv[0]
    if '/' not in prog:return 'EXECUTABLE' if shutil.which(prog,path=env.get('PATH',os.defpath)) else 'NOT_IN_PATH'
    path=Path(prog)
    if not path.is_absolute():
        if not cwd or not Path(cwd).is_absolute():return 'RELATIVE_UNRESOLVED'
        path=Path(cwd)/path
    return 'MISSING' if not path.exists() else 'EXECUTABLE' if path.is_file() and os.access(path,os.X_OK) else 'NOT_EXECUTABLE'

def path_states(argv,cwd):
    # Generic path argument analysis; no list of applications or extensions.
    out=Counter()
    for arg in argv[1:]:
        if not isinstance(arg,str):continue
        candidate=arg.split('=',1)[1] if arg.startswith('-') and '=' in arg else arg
        if candidate.startswith('file://'):
            uri=urlsplit(candidate)
            if uri.netloc not in ('','localhost'):continue
            candidate=unquote(uri.path)
        path=Path(candidate)
        if not path.is_absolute() and not candidate.startswith(('./','../')) and '/' not in candidate:
            if not cwd or not (Path(cwd)/path).exists():continue
        if not path.is_absolute():
            if not cwd:out['UNRESOLVED_RELATIVE']+=1;continue
            path=Path(cwd)/path
        out['PRESENT' if path.exists() else 'MISSING']+=1
    return dict(out)

def metadata(doc,env):
    rows=[]
    for w in doc['windows']:
        l=w.get('launch') or {};desk=l.get('desktop') or {};argv=l.get('argv') or []
        alternate=desk.get('argv') or []
        rows.append({'class':safe_name(w['class']),'initial_class':safe_name(w.get('initial_class','')),
                     'workspace':w['workspace_id'],'secondary':bool(w.get('secondary')),
                     'disabled':bool(w.get('disabled')),'command_override':bool(l.get('command')),
                     'program':safe_name(Path(argv[0]).name) if argv and isinstance(argv[0],str) else None,
                     'program_status':program_state(argv,l.get('cwd'),env),'argument_count':len(argv),
                     'path_arguments':path_states(argv,l.get('cwd')),
                     'cwd_exists':Path(l['cwd']).is_dir() if l.get('cwd') else None,
                     'desktop_program':safe_name(Path(alternate[0]).name) if alternate and isinstance(alternate[0],str) else None,
                     'desktop_program_status':program_state(alternate,desk.get('cwd'),env),
                     'desktop_relaunch':bool(desk.get('relaunch'))})
    return rows

def folder_for(cfg,token):
    folder=Path(cfg['XDG_STATE_HOME'])/'encore-ubuntu-fidelity'/token
    private_dir(folder.parent);private_dir(folder)
    return folder

def state_paths(cfg):
    state=Path(cfg['XDG_STATE_HOME'])/'encore'
    return state,state/'layouts/last.json'

def exit_capture(cfg,env,token,armed):
    # Noctalia 5.8.0 waits at most 30 s for a power hook. Stop first, then
    # take the authoritative native snapshot, including an intentionally empty session.
    state,last=state_paths(cfg)
    if not armed:
        system('stop',TARGET,timeout=10)
        return 'WATCH_ONLY_STOPPED'
    folder=folder_for(cfg,token)
    if exists(folder/'exit.json'):
        prior=json.loads(read(folder/'exit.json'))
        if prior.get('status')=='SAVED_NATIVE_FINAL' and system('show',UNIT,'-p','ActiveState','--value',timeout=3) in ('inactive','failed'):
            return 'ALREADY_SAVED_NATIVE_FINAL'
    old=read(last) if exists(last) else None
    if old is not None:atomic(folder/'last-before-exit.json',old)
    info={'boot':boot(),'signature':token,'started_ns':time.time_ns(),
          'previous_sha256':digest(old) if old is not None else None}
    write_json(folder/'exit.json',dict(info,status='STARTED'))
    write_json(folder.parent/'latest-exit-attempt.json',{'signature':token,'started_ns':info['started_ns']})
    changed=None
    try:
        system('stop',TARGET,timeout=10)
        # Confirm the watcher is stopped before writing native last.
        require(system('show',UNIT,'-p','ActiveState','--value',timeout=3) in ('inactive','failed'),'Watcher ainda ativo')
        status=json.loads(run(cfg['binary'],'status','--json',env=env,timeout=4))
        if status['restore_active'] or status['session_ending']:
            write_json(folder/'exit.json',dict(info,status='PRESERVED_ACTIVE_TRANSACTION'))
            return 'PRESERVED_ACTIVE_TRANSACTION'
        # A completed restore can have unresolved late mappings. At explicit
        # logout/reboot/shutdown this is NOT the user's current window set.
        # Preserve the failure metadata separately, then capture actual IPC.
        # Do not delete/expire the native pending transaction or signal apps.
        pending=state/'pending-restore.json'
        info['pending_at_exit']=pending_active(pending,env['HYPRLAND_INSTANCE_SIGNATURE'])
        if exists(pending):
            try:
                atomic(folder/'pending-before-exit.json',read(pending))
                info['pending_evidence']='PRESERVED'
            except (OSError,ValueError,RuntimeError):
                info['pending_evidence']='UNREADABLE_PREVIOUS_LAYOUT_PRESERVED'
        before=live(env)
        try:
            run(cfg['binary'],'save','last',env=env,timeout=7)
        finally:
            # If Encore completed the atomic write but exited abnormally,
            # recover only its exact changed bytes, never a foreign file.
            if exists(last):
                value=read(last)
                if value!=old:changed=value
        raw=read(last);doc=read_layout(raw)
        after=live(env)
        actual=saved_keys(doc)
        excluded=validate_capture(before,after,actual)
        atomic(folder/'exit-last.json',raw)
        write_json(folder/'exit.json',dict(info,status='SAVED_NATIVE_FINAL',last_sha256=digest(raw),
                                         classes=classes(actual),not_captured=excluded,completed_ns=time.time_ns()))
        # Pointer updated only after successful validated capture.
        write_json(folder.parent/'latest-exit.json',{'signature':token,'sha256':digest(raw)})
        return 'SAVED_NATIVE_FINAL'
    except Exception as exc:
        # Keep a previous good last if captured state was inconsistent.
        if changed is not None and exists(last) and read(last)==changed:
            if old is not None:atomic(last,old)
            else:last.unlink()
        write_json(folder/'exit.json',dict(info,status='FAILED_PRESERVED_PREVIOUS',error=type(exc).__name__))
        raise

def record_boot(cfg,env,token):
    state,last=state_paths(cfg);folder=folder_for(cfg,token)
    data={'boot':boot(),'signature':token,'started_ns':time.time_ns(),'status':'NO_LAST'}
    if exists(last):
        raw=read(last);doc=read_layout(raw)
        atomic(folder/'boot-input.json',raw)
        data.update(status='INPUT_RECORDED',input_sha256=digest(raw),classes=classes(saved_keys(doc)),
                    metadata=metadata(doc,env))
        pointer=folder.parent/'latest-exit.json'
        if exists(pointer):
            p=json.loads(read(pointer))
            data['latest_exit_matches_input']=p.get('sha256')==digest(raw)
            data['previous_exit_signature']=p.get('signature')
    attempt=folder.parent/'latest-exit-attempt.json'
    if exists(attempt):
        try:
            last_attempt=json.loads(read(attempt))
            prior=last_attempt.get('signature','')
            if re.fullmatch(r'[a-f0-9]{64}',prior) and prior!=token:
                ex=json.loads(read(folder.parent/prior/'exit.json'))
                data['previous_exit_attempt']={'signature':prior,'status':ex.get('status'),
                    'pending_at_exit':ex.get('pending_at_exit'),
                    'matches_input':bool(ex.get('last_sha256')) and ex.get('last_sha256')==data.get('input_sha256')}
        except (OSError,ValueError,RuntimeError,KeyError,TypeError):
            data['previous_exit_attempt']={'status':'EVIDENCE_UNAVAILABLE'}
    write_json(folder/'boot.json',data)
    return folder

def launch_decision(action,already,armed):
    if action=='leaving':return 'stop'
    if action=='start-current':return 'watch-only'
    if action=='started' and already:return 'skip-duplicate'
    if action=='started' and not armed:return 'skip-unarmed'
    if action=='started':return 'restore-then-watch'
    raise RuntimeError('Ação inválida')

def main(action,home=None):
    global DEADLINE
    DEADLINE=time.monotonic()+26 if action=='leaving' else None
    os.umask(0o077)
    home=home or Path(__file__).resolve().parent
    if not context(os.environ,manager()):
        print('HOOK=SKIP_NOT_MATCHING_HYPRLAND_SESSION',flush=True);return 0
    runtime=Path(os.environ['XDG_RUNTIME_DIR'])
    require(runtime.is_dir() and runtime.stat().st_uid==os.getuid(),'Runtime inválido')
    require(bool(json.loads(run('hyprctl','-j','version',timeout=3))),'Hyprland indisponível')
    token=identity(os.environ['HYPRLAND_INSTANCE_SIGNATURE'])
    with (runtime/'encore-ubuntu-lifecycle.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            print('HOOK=SKIP_LIFECYCLE_BUSY',flush=True);return 0
        record=runtime/('encore-ubuntu-session-'+token)
        armed=(home/'restore-enabled').is_file()
        decision=launch_decision(action,record.exists(),armed)
        print('HOOK='+decision,flush=True)
        if decision.startswith('skip-'):return 0
        cfg=json.loads(read(home/'runtime.json',16384))
        for name in (TARGET,UNIT):
            require(system('show',name,'-p','FragmentPath','--value',timeout=3)==str(Path(cfg['XDG_CONFIG_HOME'])/'systemd/user'/name),'Unidade externa: '+name)
        env=dict(os.environ,HOME=cfg['HOME'],XDG_CONFIG_HOME=cfg['XDG_CONFIG_HOME'],XDG_STATE_HOME=cfg['XDG_STATE_HOME'],
                 PATH=str(Path(cfg['binary']).parent)+':'+os.environ.get('PATH','/usr/bin:/bin'))
        if decision=='stop':
            print('EXIT_NATIVE_CAPTURE='+exit_capture(cfg,env,token,armed),flush=True)
            return 0
        if decision=='restore-then-watch':
            system('stop',TARGET,timeout=18)
            record.touch(mode=0o600,exist_ok=False)
            # Exact boot input copied before the existing native restore hook
            # runs and before the watcher starts. Diagnostics never alter it.
            folder=None
            try:folder=record_boot(cfg,env,token)
            except Exception as exc:print('BOOT_EVIDENCE_ERROR='+type(exc).__name__,flush=True)
            try:
                subprocess.run(['/bin/bash',str(home/'post-boot-restore.sh')],env=env,check=True,timeout=600)
            finally:
                if folder is not None:
                    try:
                        state,_=state_paths(cfg)
                        log=state/'restore.log'
                        if exists(log):atomic(folder/'boot-restore.log',read(log,4*1024*1024))
                        write_json(folder/'boot-finished.json',{'boot':boot(),'completed_ns':time.time_ns()})
                    except Exception as exc:print('BOOT_EVIDENCE_ERROR='+type(exc).__name__,flush=True)
        else:record.touch(mode=0o600,exist_ok=True)
        system('start',TARGET)
        return 0

if __name__=='__main__':
    try:
        require(len(sys.argv)==2,'Uso: session_hook.py started|leaving|start-current')
        raise SystemExit(main(sys.argv[1]))
    except Exception as exc:
        print('HOOK_ERROR='+str(exc),file=sys.stderr,flush=True)
        raise SystemExit(1)
