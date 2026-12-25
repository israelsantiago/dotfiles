# Compatibility only: remove interactive aliases that would shadow generated PATH shims.
# Recipe names are discovered from the justfile; no command definitions live here.
[[ -o interactive ]] || return 0
_dotfiles_just_remove_managed_aliases() {
  local _dotfiles_summary _dotfiles_recipe _dotfiles_shim _dotfiles_dispatcher
  command -v just >/dev/null 2>&1 || return 0
  _dotfiles_summary=$(command just --global-justfile --summary 2>/dev/null) || return 0
  _dotfiles_dispatcher="$HOME/dotfiles/bin/dotfiles-just-dispatch"
  for _dotfiles_recipe in ${(z)_dotfiles_summary}; do
    _dotfiles_shim="$HOME/.local/bin/$_dotfiles_recipe"
    [[ -L "$_dotfiles_shim" ]] || continue
    [[ "$(readlink -f "$_dotfiles_shim" 2>/dev/null)" == "$_dotfiles_dispatcher" ]] || continue
    (( $+aliases[$_dotfiles_recipe] )) && unalias "$_dotfiles_recipe"
  done
}
_dotfiles_just_remove_managed_aliases
unfunction _dotfiles_just_remove_managed_aliases 2>/dev/null || true
