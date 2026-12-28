# Montar o instalador offline

Este roteiro é para mantenedores. Para instalar o aplicativo, use o [EXE publicado](https://github.com/gjoliveira9634/sky-listener/releases/latest/download/Sky-Listener-Setup-x64.exe).

Use Windows x64, uv, uma distribuição limpa e relocável de CPython 3.12 x64 com Tcl/Tk, o compilador do .NET Framework 4.x e Inno Setup com português brasileiro. O pacote 1.1.0 foi construído com CPython 3.12.16 gerenciado pelo uv e Inno Setup 6.7.4. Confira as licenças dos componentes antes de redistribuir.

Na raiz do repositório execute no PowerShell, com ISCC.exe no PATH. Use uma pasta de preparo nova a cada compilação.

```powershell
uv venv --python 3.12 .venv
.\instalar.cmd
.\compilar-atalho.cmd
.\.venv\Scripts\python.exe -B -m unittest -v
$stage = Join-Path $env:TEMP ("sky-" + [guid]::NewGuid())
.\.venv\Scripts\python.exe -B packaging\build.py $stage
if ($LASTEXITCODE) { throw "Falha ao preparar o pacote" }
ISCC.exe "/DStage=$stage" "/O$env:TEMP" packaging\setup.iss
```

O script monta o runtime privado e instala as dependências em uma pasta limpa. Copia somente arquivos listados do aplicativo e os quatro arquivos do modelo verificados por SHA-256. O arquivo python312._pth limita a busca por módulos ao diretório instalado. A compilação inclui o auxiliar de voz e usa a imagem gerada pelo próprio Listener.

Antes de publicar, instale em um perfil de teste, confira a abertura pelo menu Iniciar, a captura do microfone, as telas, o reconhecimento de frases, a integração com o Skydive e a remoção. Verifique se a pasta de preparo não contém preferências pessoais, referências acústicas nem logs. Gere as somas SHA-256 depois da compilação e de qualquer assinatura.
