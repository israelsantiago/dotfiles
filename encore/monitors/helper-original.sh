#!/usr/bin/env bash
set -Eeuo pipefail

LOG_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-hyprland-monitor-layout"
LOG_FILE="$LOG_DIR/runtime.log"
LID_STATE_FILE="${LID_STATE_FILE:-/proc/acpi/button/lid/LID0/state}"
DRM_SYSFS_ROOT="${DRM_SYSFS_ROOT:-/sys/class/drm}"
HYPRCTL="$(command -v hyprctl || true)"

mkdir -p "$LOG_DIR"

log() {
    printf '[%s] %s\n' "$(date --iso-8601=seconds)" "$*" | tee -a "$LOG_FILE" >&2
}

fail() {
    log "ERRO: $*"
    exit 1
}

[[ -n "$HYPRCTL" ]] || fail "hyprctl não encontrado."
[[ -r "$LID_STATE_FILE" ]] || fail "Sensor da tampa não encontrado."

# Espera o IPC do Hyprland ficar disponível.
ready=0
for attempt in $(seq 1 12); do
    if timeout --signal=TERM --kill-after=1s 2s "$HYPRCTL" monitors all >/dev/null 2>&1; then
        ready=1
        break
    fi
    sleep 0.5
done
[[ "$ready" -eq 1 ]] || fail "IPC do Hyprland indisponível."

# Todas as alterações de monitor e foco usam a API Lua 0.57.
hypr_eval() {
    local description="$1"
    local expression="$2"
    local result

    if ! result="$(timeout --signal=TERM --kill-after=1s 5s \
        "$HYPRCTL" eval "$expression" 2>&1)"; then
        fail "$description falhou: $result"
    fi

    if grep -Eqi 'unknown request|error:' <<< "$result"; then
        fail "$description retornou erro: $result"
    fi

    log "$description: ${result:-ok}"
}

# Detecta a saída física HDMI controlada pela Intel.
hdmi_connected=0
for status_file in "$DRM_SYSFS_ROOT"/card*-HDMI-A-1/status; do
    [[ -r "$status_file" ]] || continue
    if [[ "$(<"$status_file")" == connected ]]; then
        hdmi_connected=1
        break
    fi
done

lid_state="$(<"$LID_STATE_FILE")"
if grep -qi closed <<< "$lid_state"; then
    lid_closed=1
else
    lid_closed=0
fi

if [[ "$hdmi_connected" -eq 1 ]]; then
    log "LG detectado em HDMI-A-1; aplicando 2560x1080, posição 0x0."

    hypr_eval "Configurar LG" \
      'hl.monitor({ output = "HDMI-A-1", disabled = false, mode = "preferred", position = "0x0", scale = 1 })'

    if [[ "$lid_closed" -eq 1 ]]; then
        log "Tampa fechada: desativando eDP-1."
        hypr_eval "Desativar tela interna" \
          'hl.monitor({ output = "eDP-1", disabled = true })'
    else
        log "Tampa aberta: ativando eDP-1 à direita do LG."
        hypr_eval "Ativar tela interna" \
          'hl.monitor({ output = "eDP-1", disabled = false, mode = "preferred", position = "2560x0", scale = 1 })'
    fi

    target="HDMI-A-1"
else
    log "LG desconectado: ativando eDP-1 como monitor principal."

    hypr_eval "Ativar tela interna de fallback" \
      'hl.monitor({ output = "eDP-1", disabled = false, mode = "preferred", position = "0x0", scale = 1 })'

    target="eDP-1"
fi

sleep 0.3

# Identifica o workspace ativo e transfere-o para o monitor principal.
active_json="$(timeout --signal=TERM --kill-after=1s 3s "$HYPRCTL" activeworkspace -j)" ||
    fail "Não foi possível consultar o workspace ativo."

active_workspace="$(jq -r '.id // empty' <<< "$active_json")"
active_monitor="$(jq -r '.monitor // empty' <<< "$active_json")"

if [[ "$active_workspace" =~ ^[0-9]+$ && "$active_monitor" != "$target" ]]; then
    expression="hl.dispatch(hl.dsp.workspace.move({ workspace = $active_workspace, monitor = \"$target\" }))"
    hypr_eval "Mover workspace $active_workspace para $target" "$expression"
fi

hypr_eval "Focar monitor $target" \
    "hl.dispatch(hl.dsp.focus({ monitor = \"$target\" }))"

log "Layout concluído. Monitor principal: $target; tampa: $lid_state."
