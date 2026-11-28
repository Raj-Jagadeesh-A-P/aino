# Bash completion for aino
# Install to /usr/share/bash-completion/completions/aino

_aino() {
    local cur prev
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"

    if [[ ${COMP_CWORD} -eq 1 ]]; then
        COMPREPLY=( $(compgen -W "$(aino --op-names 2>/dev/null)" -- "$cur") )
        return 0
    fi

    case "$prev" in
        -o|--out)
            compopt -o filenames 2>/dev/null
            COMPREPLY=( $(compgen -f -- "$cur") )
            return 0
            ;;
        --level)
            COMPREPLY=( $(compgen -W "screen ebook printer prepress" -- "$cur") )
            return 0
            ;;
        --order)
            COMPREPLY=( $(compgen -W "name natural mtime" -- "$cur") )
            return 0
            ;;
        --engine)
            COMPREPLY=( $(compgen -W "auto ocrmypdf tesseract pdf2docx libreoffice text" -- "$cur") )
            return 0
            ;;
    esac

    if [[ "$cur" == -* ]]; then
        COMPREPLY=( $(compgen -W "-o --out --force --dry-run --verbose --version --help --dpi --quality --page --pages --every --level --order --recursive --lang --engine --pdf-engine --pagesize --layout" -- "$cur") )
    else
        compopt -o filenames 2>/dev/null
        COMPREPLY=( $(compgen -f -- "$cur") )
    fi
}

complete -F _aino aino
