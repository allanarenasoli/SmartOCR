# SmartOCR 4.3

Aplicativo para Windows que converte o texto visível em uma região da tela em texto editável. Pode ser usado para registrar uma mensagem de erro que não permite seleção, revisar a transcrição e guardá-la em um arquivo TXT.

**[Ver demonstração com três imagens de teste](https://allanarenasoli.github.io/SmartOCR/)** · [Código Python](SmartOCR_v4_3.py) · [Dependências](requirements.txt)

<a id="instalacao"></a>
## Instalação automática no Windows

Use **Windows 10 ou 11 x64** com internet, WinGet e PowerShell de 64 bits (5.1 ou mais recente). Feche o SmartOCR se ele estiver aberto.

1. Abra o **PowerShell** pelo menu Iniciar, em uma janela comum.
2. Copie o bloco inteiro pelo botão de copiar no canto do código. Cole no PowerShell e pressione **Enter**.
3. Autorize as instalações do Windows se forem solicitadas. Aguarde o teste dos idiomas e a abertura do aplicativo.

[Revisar o instalador desta versão](https://github.com/allanarenasoli/SmartOCR/blob/f0ce507e5c0ae9e38a40ff0fcb37dae73c5d7b60/install.ps1) · [Ver a página com o botão de copiar](https://allanarenasoli.github.io/SmartOCR/#instalacao)

```powershell
& { $ErrorActionPreference='Stop'; $p=Join-Path $env:TEMP ("SmartOCR-"+[guid]::NewGuid()+".ps1"); try { Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/allanarenasoli/SmartOCR/f0ce507e5c0ae9e38a40ff0fcb37dae73c5d7b60/install.ps1' -OutFile $p; if ((Get-FileHash $p -Algorithm SHA256).Hash -ne '73a13aa93dfe96c1c725e30fa35b94d885f0457ebb9c5d6cb80ef7bcaaa0653d') { throw 'Download invalido' }; powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File $p } finally { Remove-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue } }
```

O comando baixa um script de uma revisão fixa e verifica o SHA-256 antes de executá-lo. A política `RemoteSigned` vale apenas para o processo de instalação. Ao executá-lo, você aceita os termos dos pacotes e da fonte do WinGet utilizados pelo instalador.

**O que será instalado**

- Python 3.13 x64 com Tcl/Tk. O instalador pede ao WinGet as atualizações disponíveis da série 3.13. Outras séries permanecem instaladas. Uma instalação 3.13 fora do catálogo pode ser reutilizada sem atualização.
- Tesseract 5, caso esteja ausente, e modelos locais de português e inglês. Os modelos ficam na pasta do aplicativo.
- SmartOCR 4.3, teste local, ambiente virtual e dependências com versões e hashes fixos em `%LOCALAPPDATA%\SmartOCR\4.3`.
- Atalho **SmartOCR 4.3** na área de trabalho. O aplicativo abre após o teste de carregamento dos idiomas `por`, `eng` e `por+eng`.

Para reparar arquivos do aplicativo ou verificar atualizações do Python 3.13, feche o SmartOCR e repita o comando. Ele verifica os arquivos e preserva as transcrições. Se o Windows não encontrar o WinGet, atualize o [Instalador de Aplicativo](https://aka.ms/getwinget) e reabra o PowerShell. Se uma política da empresa impedir a execução, consulte o suporte de TI.

## Instalação manual

1. Use Windows com Python 3.13 de 64 bits e Tcl/Tk. Instale também o Tesseract OCR 5 com os dados dos idiomas português (`por`) e inglês (`eng`). O aplicativo procura `C:\Program Files\Tesseract-OCR\tesseract.exe` e, se não encontrar, usa o executável disponível no PATH.
2. Baixe o projeto em **Code → Download ZIP** e extraia a pasta, ou clone o repositório. Abra o PowerShell na pasta que contém `requirements.txt`.
3. Crie o ambiente virtual e execute o aplicativo.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\SmartOCR_v4_3.py
```

Nas próximas vezes, abra **SmartOCR_v4_3.bat** na mesma pasta. O arquivo de dependências registra as versões do ambiente original. O Tesseract e seus idiomas são instalados separadamente.

## Primeira captura

1. Escolha o idioma em **Captura**. Para um parágrafo ou uma mensagem com números, desligue **Lista**. Selecione **Editor local** em **Destino**.
2. Clique em **Selecionar área** e arraste o mouse sobre o texto. A leitura inicial aparece em **Prévia do texto**. Use Esc para cancelar a seleção.
3. Revise acentos, pontuação, letras e números parecidos. Clique em **Copiar texto** ou **Salvar TXT**.

Para acompanhar uma área que muda, ajuste a duração e clique em **Iniciar captura**. Use **Parar (F8)** para interromper. O modo **Lista** trabalha com até três linhas e permite acompanhar a posição do cursor. O **Visor ao vivo** ajuda a conferir o recorte.

## Exemplo de leitura

| Recorte original | Imagem preparada pelo OpenCV |
| --- | --- |
| ![Aviso de conexão em fundo escuro](docs/dark.png) | ![Aviso em alto contraste](docs/dark-ocr.png) |

O Tesseract leu `Network connection restored.` no modo de texto livre com o idioma `eng`. As imagens da demonstração são exemplos sintéticos processados previamente pela função `read_screen`. A confiança indicada pelo motor de OCR não mede a precisão geral do aplicativo.

## Estrutura e privacidade

- **MSS e Pillow** capturam a tela e recortam a região selecionada. A seleção usa o monitor identificado por `s.monitors[1]`.
- **OpenCV e NumPy** tratam cores, contraste e escala. O código compara quadros para evitar leituras durante a rolagem.
- **Tesseract e pytesseract** fazem o reconhecimento local. O leitor de linha tenta usar a biblioteca nativa do Tesseract e tem uma alternativa via pytesseract.
- **CustomTkinter** oferece prévia, controles de sessão e exportação em UTF-8.
- **Brave** é o destino padrão da captura contínua. Esse modo envia teclas à janela ativa do navegador e não valida a página ou o campo. Use apenas em campos autorizados e confira o foco. Para manter o conteúdo fora do navegador, escolha **Editor local**.
- **Gravar TXT** cria arquivos de transcrição na pasta do programa. Evite selecionar dados sigilosos e revise o conteúdo antes de compartilhá-lo.

## Teste local

O botão **Benchmark privado** abre uma página de teste em `127.0.0.1`. Selecione **Benchmark HTTP** para usar a fila do aplicativo. O teste dura 60 segundos e mostra palavras por minuto e precisão. O arquivo [benchmark_privado.html](benchmark_privado.html) é uma versão independente para digitação manual, sem conexão com a fila.

A qualidade varia com a fonte, o contraste e a resolução. Para testar, use as imagens da pasta [docs](docs) com **Melhorar imagem** ligado, **Lista** desligada e idioma `eng`.

Projeto pessoal de [Allan Arenas](https://github.com/allanarenasoli).
