# SmartOCR 4.3 | Windows x64 | Windows PowerShell 5.1 / PowerShell 7
[CmdletBinding()]
param([switch]$NoLaunch)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$PSNativeCommandUseErrorActionPreference = $false

function Save-CheckedFile {
    param([string]$Uri, [string]$Path, [string]$Digest)
    if ((Test-Path -LiteralPath $Path -PathType Leaf) -and
        (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -eq $Digest) { return }
    $temp = "$Path.$([guid]::NewGuid().ToString('N')).part"
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $Uri -OutFile $temp -TimeoutSec 150
        if ((Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash -ne $Digest) {
            throw "Falha de integridade em $Uri. Nenhum arquivo desse download sera usado."
        }
        Move-Item -LiteralPath $temp -Destination $Path -Force
    } finally {
        if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force }
    }
}

function Find-Python313 {
    $candidates = @()
    foreach ($key in @('HKCU:\Software\Python\PythonCore\3.13\InstallPath',
                       'HKLM:\Software\Python\PythonCore\3.13\InstallPath')) {
        if (Test-Path -LiteralPath $key) {
            $loc = Get-Item -LiteralPath $key
            $candidates += $loc.GetValue('ExecutablePath')
            if ($loc.GetValue('')) { $candidates += Join-Path $loc.GetValue('') 'python.exe' }
        }
    }
    $candidates += "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
    $candidates += "$env:ProgramFiles\Python313\python.exe"
    $candidates += "$env:LOCALAPPDATA\Python\pythoncore-3.13-64\python.exe"
    foreach ($path in $candidates) {
        if ($path -and (Test-Path -LiteralPath $path -PathType Leaf)) {
            & $path -I -c 'import sys, struct, tkinter, venv; sys.exit(0 if sys.version_info[:2] == (3,13) and struct.calcsize(chr(80)) == 8 else 1)' 2>$null
            if ($LASTEXITCODE -eq 0) { return $path }
        }
    }
}

function Find-OcrEngine {
    $paths = @("$env:ProgramFiles\Tesseract-OCR\tesseract.exe",
               "$env:LOCALAPPDATA\Programs\Tesseract-OCR\tesseract.exe",
               "$env:LOCALAPPDATA\Tesseract-OCR\tesseract.exe")
    $cmd = Get-Command tesseract.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { $paths += $cmd.Source }
    foreach ($path in $paths) {
        if (Test-Path -LiteralPath $path -PathType Leaf) {
            $ver = & $path --version 2>$null
            if ($LASTEXITCODE -eq 0 -and ($ver -match 'tesseract\s+v?5\.')) { return $path }
        }
    }
}

function Install-WinGetPackage {
    param([string]$Id, [switch]$Update)
    $action = if ($Update) { 'upgrade' } else { 'install' }
    & $winget $action --id $Id --exact --source winget --architecture x64 --silent --accept-package-agreements --accept-source-agreements
    $result = $LASTEXITCODE
    if ($result -eq 0) { return }
    $hex = '{0:X8}' -f $result
    if ($hex -eq '8A15002B') { Write-Host "$Id ja esta atualizado."; return }
    if ($Update -and $hex -eq '8A150014') {
        Write-Warning 'Python 3.13 encontrado fora do catalogo do WinGet. Sera usada a versao local sem altera-la.'
        return
    }
    throw "WinGet falhou em $Id (0x$hex). Confira a conexao e o Instalador de Aplicativo da Microsoft Store."
}

function Install-SmartOCR {
    if ($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitProcess -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or $PSVersionTable.PSVersion -lt [version]'5.1') {
        throw 'Abra o PowerShell de 64 bits (5.1 ou mais recente) no Windows x64.'
    }
    $winget = (Get-Command winget.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
    if (-not $winget) { throw 'Instale ou atualize o Instalador de Aplicativo na Microsoft Store (https://aka.ms/getwinget) e reabra o PowerShell.' }
    $root = Join-Path $env:LOCALAPPDATA 'SmartOCR\4.3'
    $models = Join-Path $root 'tessdata'
    [void][IO.Directory]::CreateDirectory($models)
    $base = 'https://raw.githubusercontent.com/allanarenasoli/SmartOCR/b8716639b1c919ece2108ee22fbb08ec1c432b3e'
    $data = 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/87416418657359cb625c412a48b6e1d6d41c29bd'
    Write-Host '[1/5] Verificando o SmartOCR e os modelos de portugues e ingles...'
    $files = [ordered]@{
        'SmartOCR_v4_3.py' = '9695841939b5692bb81def2a674275d030773c900a3545350156f7bd4284e003'
        'SmartOCR_v4_3.bat' = '97f42df02a8f6a02b22d0ae2aa72d252ca7213bda6d87ea62bc70a8b6aa3bea8'
        'benchmark_privado.html' = 'c1c95e7844878878ad8fa6c0efefea87610564c5eaa7e1b009f58e9bf43db96e'
        'requirements-win64.lock' = '76b659f00ad7e1b8f90fa50d5abed59e0ae0ba8a1a07a46d12b269bebe84a73f'
        'requirements.txt' = 'e00b47ed54972acedc76885bb921f7265572fe001d467bbb3f5bf55a7501362b'
    }
    foreach ($name in $files.Keys) {
        Save-CheckedFile "$base/$name" (Join-Path $root $name) $files[$name]
    }
    Save-CheckedFile "$data/por.traineddata" (Join-Path $models 'por.traineddata') 'c4932b937207a9514b7514d518b931a99938c02a28a5a5a553f8599ed58b7deb'
    Save-CheckedFile "$data/eng.traineddata" (Join-Path $models 'eng.traineddata') '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2'
    Write-Host '[2/5] Verificando Python 3.13 x64 e atualizacoes...'
    $existing = Find-Python313
    Install-WinGetPackage 'Python.Python.3.13' -Update:([bool]$existing)
    $python = Find-Python313
    if (-not $python) { throw 'Python 3.13 x64 com Tcl/Tk nao encontrado. Repare a instalacao do Python e tente outra vez.' }
    Write-Host '[3/5] Verificando o Tesseract 5...'
    $engine = Find-OcrEngine
    if (-not $engine) {
        Install-WinGetPackage 'tesseract-ocr.tesseract'
        $engine = Find-OcrEngine
    }
    if (-not $engine) { throw 'Tesseract 5 nao encontrado. Verifique a instalacao do Tesseract e reabra o PowerShell.' }
    [IO.File]::WriteAllText((Join-Path $root 'tesseract-path.txt'), $engine)
    Write-Host '[4/5] Preparando dependencias do SmartOCR...'
    $venv = Join-Path $root '.venv'
    $exe = Join-Path $venv 'Scripts\python.exe'
    & $python -I -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao preparar o ambiente Python. Feche o SmartOCR e tente novamente.' }
    & $exe -I -m pip --isolated install --disable-pip-version-check --only-binary=:all: --require-hashes -r (Join-Path $root 'requirements-win64.lock')
    if ($LASTEXITCODE -ne 0) { throw 'Falha nas dependencias. Verifique o acesso ao PyPI e repita o comando.' }
    Write-Host '[5/5] Testando o aplicativo e os idiomas...'
    $app = Join-Path $root 'SmartOCR_v4_3.py'
    $check = @'
import runpy, sys
app = runpy.run_path(sys.argv[1], run_name='smartocr_check')
ocr = app['pytesseract']
from PIL import Image
for lang in ('por', 'eng', 'por+eng'):
    ocr.image_to_string(Image.new('RGB', (160, 64), 'white'), lang=lang, timeout=20)
print('OK - Python, interface, Tesseract, por, eng, por+eng')
'@
    & $exe -I -c $check $app
    if ($LASTEXITCODE -ne 0) { throw 'O teste do aplicativo falhou. Confira a mensagem acima antes de iniciar.' }
    $windowed = Join-Path $venv 'Scripts\pythonw.exe'
    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    $link = Join-Path $desktop 'SmartOCR 4.3.lnk'
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($link)
    $shortcut.TargetPath = $windowed
    $shortcut.Arguments = '-I "' + $app + '"'
    $shortcut.WorkingDirectory = $root
    $shortcut.Description = 'SmartOCR 4.3 - Reconhecimento de texto'
    $shortcut.Save()
    Write-Host "SmartOCR instalado em $root" -ForegroundColor Green
    Write-Host "Atalho criado em $link"
    if (-not $NoLaunch) { Start-Process -FilePath $windowed -WorkingDirectory $root -ArgumentList ('-I "' + $app + '"') }
}

Install-SmartOCR
