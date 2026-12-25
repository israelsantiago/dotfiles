#!/bin/sh
# Create/remove only symlinks owned by this dotfiles dispatcher.
set -eu
umask 077
HOME_DIR=${HOME:?HOME is required}
REPO_DIR="$HOME_DIR/dotfiles"
LOCAL_BIN="$HOME_DIR/.local/bin"
STATE_HOME=${XDG_STATE_HOME:-$HOME_DIR/.local/state}
MANIFEST_DIR="$STATE_HOME/dotfiles-just"
MANIFEST="$MANIFEST_DIR/managed-shims"
DISPATCHER="$REPO_DIR/bin/dotfiles-just-dispatch"
ALLOW_CTR_SHADOW=0
MODE=--audit
for arg in "$@"; do
  case "$arg" in
    --audit|--apply) MODE=$arg ;;
    --allow-system-ctr-shadow) ALLOW_CTR_SHADOW=1 ;;
    *) printf 'Unknown argument: %s\n' "$arg" >&2; exit 2 ;;
  esac
done
command -v just >/dev/null 2>&1 || { echo 'just not found' >&2; exit 127; }
[ -x "$DISPATCHER" ] || { echo 'dispatcher missing' >&2; exit 1; }
summary=$(just --global-justfile --summary)
# Refuse executable collisions outside the managed directory, except the explicitly approved ctr.
python3 - "$LOCAL_BIN" "$DISPATCHER" "$summary" "${PATH:-}" "$ALLOW_CTR_SHADOW" <<'PY'
import os,sys
local=os.path.realpath(sys.argv[1]); dispatcher=os.path.realpath(sys.argv[2]); names=sys.argv[3].split(); entries=sys.argv[4].split(':'); allow=sys.argv[5]=='1'
for name in names:
    dst=os.path.join(sys.argv[1],name)
    if os.path.lexists(dst) and not (os.path.islink(dst) and os.path.realpath(dst)==dispatcher):
        raise SystemExit(f'refusing to overwrite existing path: {dst}')
    for ent in entries:
        ent=ent or os.getcwd()
        if os.path.realpath(ent)==local: continue
        candidate=os.path.join(ent,name)
        if name == 'ctr' and allow and os.path.realpath(candidate) == '/usr/bin/ctr':
            continue
        if os.path.isfile(candidate) and os.access(candidate,os.X_OK):
            raise SystemExit(f'recipe {name} conflicts with executable {candidate}')
PY
# Shell functions and builtins cannot be superseded by PATH executables in interactive Zsh.
if command -v zsh >/dev/null 2>&1; then
  zsh_conflicts=$(DOTFILES_JUST_SUMMARY="$summary" zsh -ic '
    for n in ${(z)DOTFILES_JUST_SUMMARY}; do
      (( $+functions[$n] || $+builtins[$n] || $+reswords[$n] )) && print -r -- "$n"
    done
  ' 2>/dev/null || true)
  [ -z "$zsh_conflicts" ] || { printf 'Zsh function/builtin collisions: %s\n' "$zsh_conflicts" >&2; exit 1; }
fi
mkdir -p "$LOCAL_BIN"
if [ "$MODE" = --apply ]; then mkdir -p "$MANIFEST_DIR"; chmod 700 "$MANIFEST_DIR"; fi
tmp_manifest=$(mktemp "${TMPDIR:-/tmp}/dotfiles-shims.XXXXXX")
trap 'rm -f "$tmp_manifest"' 0
trap 'exit 1' HUP INT TERM
for recipe in $summary; do
  case "$recipe" in ''|*[!A-Za-z0-9_-]*|[!A-Za-z0-9]*) echo "invalid recipe: $recipe" >&2; exit 1 ;; esac
  dst="$LOCAL_BIN/$recipe"
  if [ "$recipe" = ctr ] && [ -x /usr/bin/ctr ] && [ "$ALLOW_CTR_SHADOW" -ne 1 ]; then
    echo 'ctr collision with /usr/bin/ctr; explicit --allow-system-ctr-shadow required' >&2
    exit 1
  fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    if [ -L "$dst" ] && [ "$(readlink -f "$dst" 2>/dev/null || true)" = "$DISPATCHER" ]; then
      :
    elif [ "$recipe" = ctr ] && [ "$ALLOW_CTR_SHADOW" -eq 1 ] && [ ! -e "$dst" ] && [ ! -L "$dst" ]; then
      :
    else
      echo "refusing to overwrite $dst" >&2
      exit 1
    fi
  fi
  printf '%s\n' "$recipe" >> "$tmp_manifest"
  if [ "$MODE" = --apply ] && { [ ! -L "$dst" ] || [ "$(readlink -f "$dst" 2>/dev/null || true)" != "$DISPATCHER" ]; }; then
    link_tmp="$LOCAL_BIN/.${recipe}.dotfiles-tmp.$$"
    rm -f "$link_tmp"
    ln -s "$DISPATCHER" "$link_tmp"
    mv -f "$link_tmp" "$dst"
  fi
done
if [ "$MODE" = --apply ]; then
  if [ -f "$MANIFEST" ]; then
    while IFS= read -r old; do
      [ -n "$old" ] || continue
      case " $summary " in *" $old "*) continue ;; esac
      old_path="$LOCAL_BIN/$old"
      if [ -L "$old_path" ] && [ "$(readlink -f "$old_path" 2>/dev/null || true)" = "$DISPATCHER" ]; then
        rm -f "$old_path"
      fi
    done < "$MANIFEST"
  fi
  mv "$tmp_manifest" "$MANIFEST"
  chmod 600 "$MANIFEST"
else
  echo 'Dry-run: links that would be managed:'
  cat "$tmp_manifest"
fi
