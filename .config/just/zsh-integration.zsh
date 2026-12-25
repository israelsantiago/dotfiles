# Dynamically expose global just recipes as interactive Zsh aliases.
# Existing aliases, functions, commands, builtins and reserved words win.
[[ -o interactive ]] || return 0

typeset -gA _DOTFILES_JUST_ALIAS_MAP

_dotfiles_just_refresh_aliases() {
  local recipe alias_value summary
  local -a previous_recipes recipe_names

  previous_recipes=("${(@k)_DOTFILES_JUST_ALIAS_MAP}")
  for recipe in "${previous_recipes[@]}"; do
    if [[ "${aliases[$recipe]-}" == "${_DOTFILES_JUST_ALIAS_MAP[$recipe]-}" ]]; then
      unalias "$recipe" 2>/dev/null || true
    fi
  done
  _DOTFILES_JUST_ALIAS_MAP=()

  command -v just >/dev/null 2>&1 || return 0
  summary=$(command just --global-justfile --summary 2>/dev/null) || return 0
  recipe_names=( ${=summary} )

  for recipe in "${recipe_names[@]}"; do
    [[ "$recipe" =~ '^[A-Za-z0-9_][A-Za-z0-9_-]*$' ]] || continue

    if (( $+aliases[$recipe] || $+functions[$recipe] || $+commands[$recipe] || $+builtins[$recipe] || $+reswords[$recipe] )); then
      continue
    fi

    alias_value="command just --global-justfile --working-directory . $recipe"
    alias "$recipe=$alias_value"
    _DOTFILES_JUST_ALIAS_MAP[$recipe]="$alias_value"
  done
}

# Rebuild generated aliases after editing justfile in the current shell.
if (( ! $+functions[just_aliases_refresh] && ! $+commands[just_aliases_refresh] && ! $+aliases[just_aliases_refresh] )); then
  just_aliases_refresh() {
    _dotfiles_just_refresh_aliases
  }
fi

_dotfiles_just_refresh_aliases
