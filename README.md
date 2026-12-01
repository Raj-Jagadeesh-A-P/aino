# aino

Offline all-in-one CLI converter for PDF, images, documents and OCR.

`aino` is a thin, local frontend: every conversion is performed by an engine
already installed on your machine. It makes no network calls and does not bundle
LibreOffice, Ghostscript or other large native applications.

Current release: **0.1.1**.

```bash
aino <operation> [inputs ...] [-o PATH] [flags]
```

Run `aino --list` to see every operation, its engines and whether they are
installed. Run `aino --help` for all flags.

## Why aino

- One command shape for 19 conversion and PDF utility operations.
- Local-only processing; no upload, no account, no telemetry.
- Safe output handling: existing files and non-empty output directories are
  protected unless you pass `--force`.
- Engine fallbacks: uses the best available engine, with explicit overrides
  where conversion quality is inherently lossy.
- Generated shell completions and man page from a single operation registry.

## Install

### Arch Linux (AUR)

```bash
yay -S aino
# or: paru -S aino
```

AUR package: <https://aur.archlinux.org/packages/aino/>

The AUR package installs `/usr/bin/aino`, Bash/Zsh completions and the man page.
Common engines are declared as dependencies or optional dependencies; see
[Engines](#engines) below for the full list.

### PyPI (Linux, macOS, Windows)

The distribution is named `aino-cli`; the installed command is still `aino`.
Python 3.11 or newer is required. `aino` itself has **no runtime dependencies**;
install the engines you need separately.

```bash
python3 -m pip install --user aino-cli
```

With pipx:

```bash
pipx install aino-cli
```

Verify:

```bash
aino --version
aino --list
```

PyPI project: <https://pypi.org/project/aino-cli/>

### From source

```bash
git clone https://github.com/Raj-Jagadeesh-A-P/aino.git
cd aino
python3 -m pip install .
python3 aino.py --list
```

`python3 aino.py` also works directly from a source checkout without installing.

### Windows

There is no bundled `.exe`. Install Python 3.11+ and the native engines with
winget, then install `aino-cli` from PyPI.

Quick setup from a cloned repository:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows-setup.ps1
```

Add `-Full` to also install LibreOffice, Ghostscript, Tesseract, Pandoc, Typst,
`ocrmypdf` and `img2pdf`:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows-setup.ps1 -Full
```

Manual setup (open a **new** terminal after each install so `PATH` is refreshed):

```powershell
winget install --id Python.Python.3.11 -e
winget install --id oschwartz10612.Poppler -e
winget install --id QPDF.QPDF -e
winget install --id ImageMagick.Q16-HDRI -e
python -m pip install --user aino-cli pdf2docx
```

Optional engines:

```powershell
winget install --id TheDocumentFoundation.LibreOffice -e
winget install --id ArtifexSoftware.GhostScript -e
winget install --id tesseract-ocr.tesseract -e
winget install --id JohnMacFarlane.Pandoc -e
winget install --id Typst.Typst -e
python -m pip install --user ocrmypdf img2pdf
```

Some Windows installers do not add their binaries to `PATH`. If
`aino --list` reports an engine as missing even after installing it, add the
install directory manually. The setup script adds the common locations for
Poppler, Tesseract, LibreOffice and the Python user `Scripts` directory.

## Quick start

```bash
# Render PDF pages to PNG at 200 DPI
aino pdf2png report.pdf -o scans/ --dpi 200

# Combine images into a PDF
aino jpg2pdf IMG_0001.jpg IMG_0002.jpg -o photos.pdf --order natural

# Merge and rotate PDFs
aino pdfmerge a.pdf b.pdf -o merged.pdf
aino pdfrotate report.pdf 90 -o rotated.pdf

# Office document to PDF
aino office2pdf contract.docx -o out/

# Searchable PDF from a scanned PDF
aino ocr scan.pdf -o searchable.pdf --lang eng

# Markdown/HTML/text to PDF
aino md2pdf README.md -o README.pdf --pdf-engine typst

# Inspect metadata (prints to stdout; no -o)
aino pdfinfo report.pdf

# Preview the exact engine commands without running them
aino --dry-run pdf2png report.pdf -o scans/
```

## Operations

| Operation | What it does | Main engines |
| --- | --- | --- |
| `pdf2png` | Render PDF pages to PNG images | `pdftoppm` |
| `pdf2jpg` | Render PDF pages to JPEG images | `pdftoppm` |
| `png2pdf` | Combine PNG images or a directory into a PDF | `img2pdf` → `magick` |
| `jpg2pdf` | Combine JPEG images or a directory into a PDF | `img2pdf` → `magick` |
| `pdf2txt` | Extract text from a PDF | `pdftotext` |
| `pdfinfo` | Print PDF metadata and page count | `pdfinfo` |
| `pdfmerge` | Concatenate two or more PDFs | `pdfunite` |
| `pdfsplit` | Split a PDF into pages or page groups | `pdfseparate`, `qpdf` |
| `pdfrotate` | Rotate all pages by `DEGREES` | `qpdf` |
| `pdfcompress` | Downsize a PDF with a Ghostscript preset | `gs` |
| `pdf2svg` | Convert a PDF page to SVG | `pdftocairo` |
| `pdf2pdfa` | Convert a PDF to archival PDF/A-2 | `gs` |
| `office2pdf` | Convert docx/xlsx/pptx/odt/etc. to PDF | `soffice` |
| `pdf2docx` | Convert a PDF to DOCX (lossy; best-effort layout) | `pdf2docx` → `soffice` → `pdftotext` + `pandoc` |
| `ocr` | OCR an image or PDF into a searchable PDF | `ocrmypdf` → `tesseract` |
| `md2pdf` | Render Markdown to PDF | `pandoc` + `--pdf-engine` |
| `html2pdf` | Render HTML to PDF | `pandoc` + `--pdf-engine` |
| `txt2pdf` | Render plain text to PDF | `pandoc` + `--pdf-engine` |

That is 19 operations. The same list is always available from `aino --list`.

## Flags

Global options:

| Flag | Meaning |
| --- | --- |
| `-o`, `--out PATH` | Output file or directory. A trailing `/` forces a directory. |
| `--force` | Overwrite an existing output file or a non-empty output directory. |
| `--dry-run` | Print the engine commands without executing them or creating outputs. |
| `-v`, `--verbose` | Show engine commands and their output. |
| `--version` | Print version and license. |
| `--list` | List operations, engines and installation status. |

Operation-specific options:

| Flag | Operations | Meaning |
| --- | --- | --- |
| `--dpi N` | `pdf2png`, `pdf2jpg`, `ocr` | Render DPI (default: 150, or 300 for PDF OCR). |
| `--quality N` | `pdf2jpg` | JPEG quality 1–100. |
| `--page N` | `pdf2png`, `pdf2jpg`, `pdf2svg` | Process only page N. |
| `--pages RANGE` | `pdfsplit` | qpdf-style selection, e.g. `1-5,7,9-z`. |
| `--every N` | `pdfsplit` | Group N pages per output file. |
| `--level NAME` | `pdfcompress` | `screen`, `ebook`, `printer` or `prepress` (default: `ebook`). |
| `--order NAME` | `png2pdf`, `jpg2pdf` | `name`, `natural` (default) or `mtime`. |
| `--recursive` | `png2pdf`, `jpg2pdf` | Include images from subdirectories. |
| `--pagesize SIZE` | `png2pdf`, `jpg2pdf` | `img2pdf` page size (default: `A4`). |
| `--layout` | `pdf2txt` | Preserve PDF layout in extracted text. |
| `--lang LANG` | `ocr` | OCR language (default: `eng`). |
| `--engine NAME` | `ocr`, `pdf2docx` | Force an engine chain; see below. |
| `--pdf-engine ENGINE` | `md2pdf`, `html2pdf`, `txt2pdf` | Pandoc PDF engine (default: `typst`). |

Only flags listed for an operation are accepted; using an unrelated flag is an
error. For example, `pdfinfo` prints to stdout and does not accept `-o`.

## Output rules

- Single-output operations default to `<input-stem>.<ext>`, or use the exact
  path given by `-o`.
- Multi-output operations default to `<input-stem>_aino/`. Use `-o DIR/` to
  choose a directory; a trailing slash is required for a new directory.
- `office2pdf` accepts either an exact output file for one input, or a directory
  for multiple inputs.
- Existing output files and non-empty output directories are refused unless
  `--force` is passed.
- `--dry-run` never writes anything, so it is safe to preview a command first.

## Engines

`aino --list` reports `installed` or `missing` for each engine on the current
`PATH`.

| Engine | Used by | Arch Linux | Windows |
| --- | --- | --- | --- |
| Poppler (`pdftoppm`, `pdftotext`, `pdfinfo`, `pdfunite`, `pdfseparate`, `pdftocairo`) | most PDF operations | `sudo pacman -S poppler` | `winget install --id oschwartz10612.Poppler -e` |
| `qpdf` | split with groups/ranges, rotate | `sudo pacman -S qpdf` | `winget install --id QPDF.QPDF -e` |
| ImageMagick (`magick`) | image → PDF fallback | `sudo pacman -S imagemagick` | `winget install --id ImageMagick.Q16-HDRI -e` |
| `img2pdf` | lossless image → PDF | `sudo pacman -S img2pdf` | `python -m pip install --user img2pdf` |
| Ghostscript (`gs`) | compress, PDF/A | `sudo pacman -S ghostscript` | `winget install --id ArtifexSoftware.GhostScript -e` |
| LibreOffice (`soffice`) | Office ↔ PDF, PDF → DOCX fallback | `sudo pacman -S libreoffice-fresh` | `winget install --id TheDocumentFoundation.LibreOffice -e` |
| `pdf2docx` | higher-fidelity PDF → DOCX | `yay -S python-pdf2docx` | `python -m pip install --user pdf2docx` |
| Tesseract | OCR fallback | `sudo pacman -S tesseract` | `winget install --id tesseract-ocr.tesseract -e` |
| OCRmyPDF | higher-quality PDF OCR | `sudo pacman -S ocrmypdf` | `python -m pip install --user ocrmypdf` |
| Pandoc | Markdown/HTML/text → PDF | `sudo pacman -S pandoc-cli` | `winget install --id JohnMacFarlane.Pandoc -e` |
| Typst | default Pandoc PDF engine | `sudo pacman -S typst` | `winget install --id Typst.Typst -e` |

LibreOffice remains an **external optional engine**. It is not bundled with
`aino` on any platform.

### PDF → DOCX caveat

PDF → DOCX is always lossy. Complex layouts, tables, images and fonts may not
survive. Auto mode tries engines in this order:

1. `pdf2docx` (standalone CLI, or an interpreter that can import the module)
2. LibreOffice Draw PDF import (`soffice`)
3. `pdftotext --layout` followed by Pandoc plain-text conversion

Force a chain with `--engine pdf2docx`, `--engine libreoffice` or
`--engine text`. For `ocr`, use `--engine ocrmypdf` or `--engine tesseract`.

### `pdf2docx` interpreter detection

`aino` looks for `pdf2docx` in this order:

1. `AINO_PDF2DOCX_PYTHON` — an explicit interpreter that can import `pdf2docx`
2. `AINO_PYTHON` — a general Python override
3. a standalone `pdf2docx` command on `PATH`
4. the current interpreter, the base interpreter (when running in a venv),
   `python3` on `PATH`, and `/usr/bin/python3`

This lets `pip`/pipx users point `aino` at the Python environment that actually
contains `pdf2docx`:

```bash
AINO_PDF2DOCX_PYTHON=/path/to/python aino pdf2docx in.pdf -o out.docx
```

```powershell
$env:AINO_PDF2DOCX_PYTHON = "C:\Users\me\AppData\Local\Programs\Python\Python311\python.exe"
aino pdf2docx in.pdf -o out.docx
```

## Completions and man page

The AUR package installs:

- Bash: `/usr/share/bash-completion/completions/aino`
- Zsh: `/usr/share/zsh/site-functions/_aino`
- Man page: `/usr/share/man/man1/aino.1`

Source checkouts also contain `completions/` and `man/`. Both are generated from
the operation registry, so they stay in sync with `aino --list`.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success |
| `1` | Invalid command, inputs or output path |
| `2` | Required engine missing |
| `3` | An external engine exited unsuccessfully |
| `130` | Interrupted |

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
