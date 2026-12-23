# 🎙️ Sky Listener

**“Sky, apareça, meu filho!”** Acione o Skydive no Windows falando em português. O Listener fica na bandeja do sistema e reconhece a chamada localmente. Quando ela combina com uma das frases cadastradas, ele abre o Skydive e tenta ativar a voz com Ctrl+D.

Projeto independente da comunidade, sem vínculo com a OpenAI. Requer acesso ao Skydive no aplicativo ChatGPT para Windows.

## Experimente

| Para chamar… | Diga |
| --- | --- |
| Com carinho | “Sky, meu filho, apareça!” |
| Em modo missão | “Skydive, ao resgate!” |
| Como Tony Stark | “Acorda, criança, papai chegou!” |
| Quando o relatório quebra | “Oh! E agora, quem poderá nos defender?” |
| No limite do expediente | “Sky, chama o adulto responsável!” |

Há [40 chamadas clássicas e 20 de cultura pop, além das variações](Chamadas.txt). A frase só abre o assistente. Aguarde a voz conectar e então diga a tarefa. Há uma pausa de seis segundos após cada ativação para evitar repetições.

## Instalação no Windows x64

1. Abra o Skydive pelo menu Iniciar e faça a configuração inicial. Confira se o microfone padrão funciona e se Ctrl+D inicia a voz com o Skydive em foco.
2. Instale [Python 3.12 de 64 bits](https://www.python.org/downloads/windows/) com o launcher **py** e Tcl/Tk ou use [uv](https://docs.astral.sh/uv/).
3. [Baixe o ZIP](https://github.com/gjoliveira9634/sky-listener/archive/refs/heads/main.zip), extraia em uma pasta local privada com permissão de escrita e abra **instalar.cmd**. O instalador cria um ambiente isolado em `.venv` e baixa o modelo [faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small) de aproximadamente 484 MB. Ele verifica o SHA-256 dos arquivos do modelo.
4. Abra **iniciar.cmd**. Procure o ícone azul do microfone junto ao relógio, inclusive nos ícones ocultos. Diga “Sky, apareça!” e faça uma pausa curta.

Não é preciso cadastrar chave de API no Listener. A instalação usa internet. O reconhecimento roda na CPU, e o Skydive usa a sua conta e conexão normalmente. O instalador não altera a inicialização do Windows.

## Se o Skydive abrir em texto

Use **Testar voz do Skydive** e **Ver diagnóstico** no menu do ícone. Se o Skydive estiver em um nível de permissões mais alto, o Windows pode impedir o envio do atalho. Você pode pressionar **Ctrl+D** manualmente ou optar pelo auxiliar abaixo.

### Atalho automático opcional

Revise [SkyListener.cs](SkyListener.cs) antes de usar. Execute **compilar-atalho.cmd** com o compilador C# do .NET Framework de 64 bits disponível no Windows. No menu do Listener, escolha **Autorizar Ctrl+D nesta sessão**. Confira o caminho do executável local antes de aceitar a solicitação de administrador. O binário compilado localmente não é assinado.

O processo de áudio permanece sem elevação. O auxiliar verifica a janela em foco, o processo e o pacote do Skydive antes de enviar Ctrl+D. Ele encerra quando o Listener sai. Recuse o pedido se não confiar no executável. Não execute o Python ou o instalador como administrador.

## Calibração opcional

Se as frases do Tony ou do Chapolin falharem, escolha **Sair** no menu do Listener e abra **calibrar.cmd**. Diga cada frase duas vezes e confirme apenas as tentativas completas. Ao final, abra **iniciar.cmd** de novo. A comparação acústica complementa a transcrição para essas duas chamadas.

## Privacidade e controle

- O microfone fica em uso durante a escuta. Use **Pausar escuta** ou **Sair** para liberá-lo no Listener.
- O Listener processa trechos em memória. Não salva gravações nem transcrições completas. O diagnóstico local pode registrar horários, nível de áudio, correspondência aproximada com comandos e tempos de resposta.
- A calibração cria quatro referências acústicas em `.local/referencias.npz`. São dados pessoais. Mantenha a pasta privada, fora de diretórios sincronizados. Para removê-las, escolha **Apagar referências de voz**.
- Uma gravação, outra pessoa ou a TV pode ativar o assistente. O reconhecimento não autentica o locutor. Desmarque **Chamadas de cultura pop** para evitar surpresas durante o filme.
- Ao entrar em voz, o próprio Skydive pode compartilhar áudio e tela e consumir o uso da sua conta. Confira as [orientações da OpenAI](https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows). Pausar o Listener não encerra uma sessão do Skydive.

## Solução de problemas

| Sintoma | O que verificar |
| --- | --- |
| Nenhuma reação | Em **Ver diagnóstico**, confira o pico do microfone e a última chamada. Reinicie o Listener se trocou o dispositivo padrão. |
| Fica em “Starting voice…” | Teste Ctrl+D manualmente no Skydive e confira a conexão. A abertura da janela e a confirmação do microfone são etapas separadas. |
| Não encontra o aplicativo | A integração depende do registro do Skydive no menu Iniciar e de detalhes da versão do ChatGPT para Windows. Atualizações podem exigir ajustes. |
| Erro no download | Verifique a conexão e rode **instalar.cmd** novamente. Se o hash mudou, verifique a origem do modelo antes de atualizar os hashes. |

Para desinstalar, saia do Listener e remova a pasta extraída, incluindo `.venv` e `.local`. Guarde suas referências antes se quiser reutilizá-las.

## Contribua

Tem uma chamada melhor? Edite `CALLS` ou `POP` em [listener.py](listener.py), atualize [Chamadas.txt](Chamadas.txt) e inclua um exemplo que deve ser aceito e outro que deve ser ignorado. Rode os testes no Windows com o ambiente instalado.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

Os testes não abrem o microfone nem enviam teclas. Ao relatar problemas, não publique áudio, referências, diagnósticos pessoais ou capturas com informações privadas.

Código sob [licença MIT](LICENSE). O modelo, as dependências e os produtos mencionados mantêm suas próprias licenças e marcas.
