#compdef aino
# Zsh completion for aino
# Install to /usr/share/zsh/site-functions/_aino

_aino() {
    if (( CURRENT == 2 )); then
        local -a operations
        operations=( ${(f)"$(aino --op-names 2>/dev/null)"} )
        _describe 'aino operation' operations
        return 0
    fi

    _arguments -s \
        '(-o --out)'{-o,--out}'[output file or directory]:path:_files' \
        '--force[overwrite existing outputs]' \
        '--dry-run[print commands without executing]' \
        '(-v --verbose)'{-v,--verbose}'[show commands and engine output]' \
        '--dpi[render DPI]:number:' \
        '--quality[JPEG quality 1-100]:number:' \
        '--page[process only page N]:number:' \
        '--pages[page selection]:range:' \
        '--every[pages per output file]:number:' \
        '--level[compression preset]:level:(screen ebook printer prepress)' \
        '--order[image order]:order:(name natural mtime)' \
        '--recursive[include subdirectories]' \
        '--lang[OCR language]:language:' \
        '--engine[conversion engine]:engine:(auto ocrmypdf tesseract pdf2docx libreoffice text)' \
        '--pdf-engine[pandoc PDF engine]:engine:(typst xelatex lualatex pdflatex)' \
        '--pagesize[img2pdf page size]:size:' \
        '--layout[preserve text layout]' \
        '*:input file:_files'
}

_aino "$@"
