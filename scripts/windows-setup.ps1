#Requires -Version 5.1
<#
.SYNOPSIS
Install aino-cli and its local conversion engines on Windows with winget.

.DESCRIPTION
Core install: Python, aino-cli, pdf2docx, Poppler, qpdf and ImageMagick.
With -Full: also LibreOffice, Ghostscript, Tesseract, Pandoc, Typst,
ocrmypdf and img2pdf.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File .\scripts\windows-setup.ps1

.EXAMPLE
powershell -ExecutionPolicy Bypass -File .\scripts\windows-setup.ps1 -Full
#>
[CmdletBinding()]
param(
    [switch]$Full,
    [switch]$SkipAino
)

$ErrorActionPreference = 'Stop'

$script:PythonExe = $null
$script:PythonPrefix = @()

function Write-Info {
    param([string]$Message)
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Test-Command {
    param([string]$Name)
    return [bool](Get-Command -Name $Name -ErrorAction SilentlyContinue)
}

function Refresh-Path {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = "$machine;$user"
}

function Add-UserPath {
    param([string]$Directory)

    if ([string]::IsNullOrWhiteSpace($Directory)) {
        return
    }

    $Directory = $Directory.TrimEnd('\')
    if (-not (Test-Path -LiteralPath $Directory)) {
        return
    }

    $current = [Environment]::GetEnvironmentVariable('Path', 'User')
    $parts = if ($current) { $current -split ';' } else { @() }
    if ($parts -notcontains $Directory) {
        $updated = if ($current) { "$current;$Directory" } else { $Directory }
        [Environment]::SetEnvironmentVariable('Path', $updated, 'User')
    }

    $processParts = $env:Path -split ';'
    if ($processParts -notcontains $Directory) {
        $env:Path = "$env:Path;$Directory"
    }
}

function Install-Winget {
    param([string]$Id)

    Write-Info "Installing $Id via winget"
    winget install --id $Id --exact --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) {
        throw "winget failed to install $Id (exit $LASTEXITCODE)"
    }
}

function Invoke-Python {
    $all = @($script:PythonPrefix) + @($args)
    & $script:PythonExe @all
}

function Get-PythonVersion {
    $raw = Invoke-Python -c "import sys; print('{}.{}'.format(*sys.version_info[:2]))"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not determine the Python version."
    }
    $line = $raw | Where-Object { $_ -match '^\d+\.\d+' } | Select-Object -First 1
    if (-not $line) {
        throw "Could not parse the Python version output."
    }
    return [version]($line.Trim())
}

function Install-Engine {
    param(
        [string]$CommandName,
        [string]$Id,
        [string[]]$Paths
    )

    if (-not (Test-Command $CommandName)) {
        Install-Winget $Id
    }
    else {
        Write-Info "$CommandName is already available"
    }
    foreach ($path in $Paths) {
        Add-UserPath $path
    }
}

Write-Info "Checking winget"
if (-not (Test-Command 'winget')) {
    throw "winget was not found. Install App Installer from the Microsoft Store, then run this script again."
}

Write-Info "Checking Python"
if (Test-Command 'py') {
    $script:PythonExe = 'py'
    $script:PythonPrefix = @('-3')
}
elseif (Test-Command 'python') {
    $script:PythonExe = 'python'
}

if (-not $script:PythonExe) {
    Install-Winget 'Python.Python.3.11'
    Refresh-Path
    $script:PythonExe = 'py'
    $script:PythonPrefix = @('-3.11')
}
else {
    try {
        $version = Get-PythonVersion
    }
    catch {
        $version = [version]'0.0'
    }

    if ($version -lt [version]'3.11') {
        Write-Info "Python $version is too old; installing Python 3.11"
        Install-Winget 'Python.Python.3.11'
        Refresh-Path
        $script:PythonExe = 'py'
        $script:PythonPrefix = @('-3.11')
        $version = Get-PythonVersion
    }
    Write-Info "Using Python $version"
}

Write-Info "Installing core engines"
Install-Engine -CommandName 'pdftoppm' -Id 'oschwartz10612.Poppler' -Paths @('C:\Program Files\poppler\Library\bin')
Install-Engine -CommandName 'qpdf' -Id 'QPDF.QPDF' -Paths @()
Install-Engine -CommandName 'magick' -Id 'ImageMagick.Q16-HDRI' -Paths @()

if ($Full) {
    Write-Info "Installing optional engines"
    Install-Engine -CommandName 'soffice' -Id 'TheDocumentFoundation.LibreOffice' -Paths @('C:\Program Files\LibreOffice\program')
    Install-Engine -CommandName 'gs' -Id 'ArtifexSoftware.GhostScript' -Paths @()
    Install-Engine -CommandName 'tesseract' -Id 'tesseract-ocr.tesseract' -Paths @('C:\Program Files\Tesseract-OCR')
    Install-Engine -CommandName 'pandoc' -Id 'JohnMacFarlane.Pandoc' -Paths @()
    Install-Engine -CommandName 'typst' -Id 'Typst.Typst' -Paths @()

    Get-ChildItem -Path 'C:\Program Files\gs' -Directory -ErrorAction SilentlyContinue |
        ForEach-Object { Add-UserPath (Join-Path $_.FullName 'bin') }
}

if (-not $SkipAino) {
    Write-Info "Installing aino-cli and pdf2docx"
    Invoke-Python -m pip install --upgrade --user aino-cli pdf2docx
    if ($LASTEXITCODE -ne 0) {
        throw "pip failed to install aino-cli and pdf2docx."
    }

    if ($Full) {
        Write-Info "Installing optional Python engines"
        Invoke-Python -m pip install --upgrade --user ocrmypdf img2pdf
        if ($LASTEXITCODE -ne 0) {
            throw "pip failed to install ocrmypdf and img2pdf."
        }
    }

    $scriptsDir = Invoke-Python -c "import os, site; print(os.path.join(site.USER_BASE, 'Scripts'))" |
        Select-Object -Last 1
    Add-UserPath $scriptsDir.Trim()
}

Write-Info "Verifying"
foreach ($name in @('pdftoppm', 'qpdf', 'magick')) {
    if (-not (Test-Command $name)) {
        Write-Warning "$name is still not on PATH. Open a new terminal and run 'aino --list'."
    }
}
if ($Full) {
    foreach ($name in @('soffice', 'gs', 'tesseract', 'pandoc', 'typst')) {
        if (-not (Test-Command $name)) {
            Write-Warning "$name is still not on PATH. Open a new terminal and run 'aino --list'."
        }
    }
}
if (Test-Command 'aino') {
    & aino --version
}
elseif (-not $SkipAino) {
    Write-Warning "aino is not on PATH yet. Open a new terminal and run 'aino --version'."
}

Write-Info "Done. Open a new terminal, then run: aino --list"
