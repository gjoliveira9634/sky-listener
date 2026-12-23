@echo off
cd /d "%~dp0"
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /lib:"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\WPF" /r:UIAutomationClient.dll,UIAutomationTypes.dll,WindowsBase.dll /target:winexe /platform:x64 /optimize+ /out:SkyListener.exe SkyListener.cs
if errorlevel 1 (
  echo Verifique o compilador C# do .NET Framework de 64 bits.
  pause
  exit /b 1
)
echo Compilado. No menu do Listener, escolha Autorizar voz e janela nesta sessao.
