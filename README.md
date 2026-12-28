# 🎙️ Sky Listener

**“Bom dia, Sky!”** abre o Skydive. **“Tchau, Sky!”** pede para silenciar a voz e recolher a caixa flutuante. O Sky Listener continua na bandeja do Windows, pronto para a próxima chamada em português.

Projeto independente da comunidade, sem vínculo com a OpenAI. Requer acesso ao Skydive no aplicativo ChatGPT para Windows.

## [Baixar instalador para Windows x64](https://github.com/gjoliveira9634/sky-listener/releases/latest/download/Sky-Listener-Setup-x64.exe)

Abra **Sky-Listener-Setup-x64.exe** e clique em **Instalar**. O programa já inclui o Python, a interface, o auxiliar de voz e o modelo de reconhecimento. A instalação é local e dispensa downloads adicionais. O assistente da OpenAI precisa estar disponível na sua conta no aplicativo ChatGPT para Windows.

O Listener abre na bandeja ao terminar. Diga **“Bom dia, Sky!”**. Para iniciar automaticamente nas próximas sessões, marque a opção de inicialização na tela de instalação.

O instalador e o auxiliar não têm assinatura digital. O Windows pode mostrar um alerta de editor desconhecido. Confira o arquivo e a soma SHA-256 da [release oficial](https://github.com/gjoliveira9634/sky-listener/releases/latest). A instalação é por usuário. A confirmação administrativa para controlar a voz do Skydive é separada e opcional. Se recusar, use Ctrl+D manualmente com o Skydive em foco.

## Um clique para pausar

Clique com o botão esquerdo no ícone da bandeja para pausar a escuta do Listener. O microfone azul dá lugar a um ícone cinza de pausa. Clique novamente para retomar. Durante o Estúdio de voz, a escuta fica suspensa automaticamente.

O clique direito mostra três opções.

| Opção | Efeito |
| --- | --- |
| **Configurações** | Frases, Estúdio de voz, guia de frases, controles do Skydive, diagnóstico e saída. |
| **Resetar** | Reinicia a captura no microfone padrão, mantendo os treinos, as preferências e a pausa. |
| **Restaurar configurações de fábrica…** | Pede confirmação antes de apagar os treinos e as referências antigas. Volta às oito frases padrão e devolve as excluídas às opcionais. Preserva o modelo, a instalação e a inicialização com o Windows. |

Na confirmação de restauração, escolha **Não**, pressione **Esc** ou **Enter**, ou feche pelo **X** para cancelar. Apenas **Sim** confirma a exclusão.

O ícone mostra o estado da escuta local. Se o Skydive não responder a um comando, o Listener mantém a captura e registra o aviso em **Configurações → Ver diagnóstico**. O ícone azul não confirma que o microfone do Skydive foi silenciado. Confira o indicador do próprio Skydive antes de falar sobre assuntos privados.

Para fechar o Listener, use **Configurações → Sair**. Para silenciar o próprio Skydive, use **Configurações → Skydive → Silenciar e recolher** ou diga “Tchau, Sky!”.

## Quatro cumprimentos e quatro despedidas

Diga **Sky** ou **Skydive** no fim da frase. Todos os cumprimentos funcionam a qualquer hora e todas as despedidas funcionam com qualquer cumprimento.

| Abrir | Despedir |
| --- | --- |
| Bom dia, Sky | Tchau, Sky |
| Boa tarde, Sky | Até mais, Sky |
| Boa noite, Sky | Até logo, Sky |
| Boa madrugada, Sky | Adeus, Sky |

“Boa noite” sem o nome não ativa o assistente. Para abrir uma conversa de madrugada e encerrá-la em seguida, experimente “Boa madrugada, Skydive” e “Até logo, Sky”.

## Escolha suas frases

![Configurações de frases com os oito comandos de fábrica](docs/frases.png)

Abra **Configurações → Frases** pelo ícone da bandeja. O Listener continua ouvindo enquanto você edita a lista, a menos que esteja pausado. Apenas o Estúdio de voz precisa liberar o microfone para o treino. As escolhas são salvas automaticamente em `.local/frases.json` e aplicadas ao fechar a janela.

- **Ativas** mostra as oito frases de fábrica e as que você escolheu. As oito de fábrica são fixas. Use **Desativar** para devolver uma frase extra às opcionais.
- **Opcionais** reúne 104 frases formais, cotidianas e memes. Busque “meu filho”, “missão” ou “papai chegou” e escolha **Ativar** ou **Excluir**. Ativar uma frase não ativa a categoria inteira.
- **Excluídas** permite recuperar uma frase sem ativá-la. Excluir uma frase da lista preserva o treino local. Para apagar o treino, ative a frase e use **Apagar treino** no Estúdio de voz.

Uma instalação nova começa com os oito comandos padrão. Atualizações preservam suas escolhas se você mantiver a pasta `.local`. Os treinos antigos só voltam a ser usados quando a frase correspondente é ativada. [Veja o catálogo completo](Chamadas.txt).

### Treine a pronúncia ao ativar uma frase

Ao clicar em **Ativar**, a frase já fica salva. Escolha **Treinar agora** para abrir o Estúdio com a frase certa selecionada ou **Agora não** para continuar na lista. A gravação só começa ao clicar em **Gravar**.

![Opção de treinar a frase recém-ativada](docs/treinar.png)

Para voltar depois, abra **Ativas** e clique em **Treinar** ou **Retreinar** ao lado da frase. O treino anterior só é substituído após a confirmação. Se o Skydive estiver ouvindo, silencie-o antes de treinar.

### O que acontece ao se despedir

1. O Listener verifica se o Skydive está captando pelo microfone padrão. Se estiver, tenta silenciar pelo controle de voz do Skydive ou pelo atalho Ctrl+D com a caixa em foco. O Listener aguarda a liberação do dispositivo.
2. Com a voz inativa, oculta o campo e a camada transparente que recebe os cliques. Não envia Esc, não limpa rascunhos nem solicita cancelamento de tarefas. Se a voz continuar ativa, ele avisa e mantém a caixa acessível.
3. Depois de confirmar a saída, o Listener oculta o botão da janela do Skydive na barra de tarefas. O ícone do Listener continua na bandeja. Os atalhos fixados pelo usuário permanecem intactos.
4. A próxima chamada restaura o assistente e seu botão. A proteção contra aberturas repetidas dura 1,2 segundo após a conexão. Se você se despedir enquanto a voz conecta, o Listener pode processar a despedida assim que o Skydive responder.

Se você reabrir o Skydive pelo menu Iniciar enquanto o Listener estiver rodando, o botão também volta. Sair do Listener restaura o botão da janela que ele ocultou, se ela ainda existir. O processo do Skydive pode continuar em segundo plano.

A interface do Skydive varia entre versões. O comando de voz pode ser ouvido pelo próprio Skydive enquanto ele estiver conectado. Confira o indicador de áudio antes de conversar sobre algo privado. Use **Configurações → Skydive → Silenciar e recolher** para fazer o mesmo sem falar.

## Instalação pelo código-fonte (alternativa para desenvolvimento)

Quem usou o instalador EXE pode pular esta seção.

1. Abra o Skydive pelo menu Iniciar e faça a configuração inicial. Confira se o microfone padrão funciona e se Ctrl+D inicia a voz com o Skydive em foco.
2. Instale [Python 3.12 de 64 bits](https://www.python.org/downloads/windows/) com o launcher **py** e Tcl/Tk ou use [uv](https://docs.astral.sh/uv/).
3. [Baixe o ZIP](https://github.com/gjoliveira9634/sky-listener/releases/latest/download/Sky-Listener-Windows-x64.zip), extraia em uma pasta local privada com permissão de escrita e abra **instalar.cmd**. O instalador cria um ambiente isolado em `.venv` e baixa o modelo [faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small) de aproximadamente 484 MB. Ele verifica o SHA-256 dos arquivos do modelo.
4. Abra **iniciar.cmd**. Procure o ícone azul do microfone junto ao relógio, inclusive nos ícones ocultos. Diga “Bom dia, Sky!” e faça uma pausa curta.

Não é preciso cadastrar chave de API no Listener. A instalação usa internet. O reconhecimento roda na CPU, e o Skydive usa a sua conta e conexão normalmente. O script instalar.cmd não altera a inicialização do Windows.

## Atualização de uma instalação anterior

Para atualizar uma instalação feita pelo EXE, saia pelo menu **Configurações → Sair** e execute o novo instalador. O aplicativo fica em `%LOCALAPPDATA%\Programs\Sky Listener`. A pasta `.local` guarda as preferências e as referências no próprio computador.

Ao migrar do ZIP para o EXE, saia da versão antiga e evite abrir as duas versões juntas. A instalação por EXE usa uma pasta separada. Ela não importa treinos e preferências automaticamente.

Para atualizar pelo código-fonte, saia do Listener antes de atualizar a pasta. Mantenha a sua pasta privada `.local`, execute **instalar.cmd** e, se usa o auxiliar, recompile com **compilar-atalho.cmd** antes de abrir **iniciar.cmd**. O executável da versão anterior não possui os novos controles de janela.

## Se o Skydive abrir em texto

Use **Configurações → Skydive → Testar voz** e **Configurações → Ver diagnóstico**. Se o Skydive estiver em um nível de permissões mais alto, o Windows pode impedir o envio do atalho. Você pode pressionar **Ctrl+D** manualmente ou optar pelo auxiliar abaixo.

### Atalho automático opcional

O instalador EXE já inclui este componente e solicita a autorização ao abrir. Para compilar a partir do código-fonte, revise [SkyListener.cs](SkyListener.cs) antes de usar. Execute **compilar-atalho.cmd** com o compilador C# do .NET Framework de 64 bits disponível no Windows. No menu do Listener, escolha **Configurações → Skydive → Autorizar voz e janela nesta sessão**. Confira o caminho do executável local antes de aceitar a solicitação de administrador. O binário compilado localmente não é assinado.

O processo de áudio permanece sem elevação. O auxiliar verifica a janela em foco, o processo e o pacote do Skydive antes de enviar Ctrl+D. Também pode acionar os controles de voz por acessibilidade e ocultar ou restaurar a caixa verificada do Skydive. Ele não usa o botão genérico de parar tarefas. Ele encerra quando o Listener sai. Recuse o pedido se não confiar no executável. Não execute o Python ou o instalador como administrador.

## Estúdio de voz

![Estúdio de voz com o cumprimento Bom dia, Sky selecionado](docs/estudio.png)

O treino é opcional. O reconhecimento por texto funciona de imediato. Use a calibração para frases que o modelo confunde com frequência.

1. Com o Skydive silenciado, use **Treinar agora** na lista de frases ou abra **Configurações → Estúdio de voz** na bandeja. O Listener pausa a escuta. Também é possível abrir **calibrar.cmd** quando o Listener estiver encerrado.
2. Se a frase ainda não estiver selecionada, escolha o estilo, a ação e uma frase ativa. Clique em **Gravar** e fale naturalmente. A gravação termina depois da pausa, ao clicar em **Parar** ou em seis segundos.
3. Use **Ouvir** para conferir a prévia. **Regravar** substitui a tentativa. **Descartar** limpa o treino pendente.
4. Clique em **Usar amostra**, repita a frase e confirme em **Salvar treino**. Se as amostras divergirem, refaça a segunda. **Concluir** devolve o controle ao Listener e preserva o estado de pausa anterior.

O treino compara duas referências acústicas locais com as falas futuras. Não reentreina o modelo Whisper. O resultado depende do microfone, do ritmo e do ruído. Selecione uma frase treinada e clique em **Apagar treino** para remover apenas esse par.

## Privacidade e controle

- O microfone fica em uso durante a escuta. Clique no ícone ou use **Configurações → Sair** para liberá-lo no Listener.
- O Listener processa trechos em memória. Não salva gravações nem transcrições completas. O diagnóstico local pode registrar horários, nível de áudio, correspondência aproximada com comandos e tempos de resposta.
- As referências confirmadas ficam em `.local/profiles/` por frase. Instalações anteriores podem manter `.local/referencias.npz`, removível pelo menu **Configurações → Apagar referências antigas**. São dados pessoais. Mantenha a pasta privada e fora de diretórios sincronizados.
- Uma gravação, outra pessoa ou a TV pode ativar o assistente. O reconhecimento não autentica o locutor. Desative memes individualmente em **Configurações → Frases** para evitar surpresas durante um filme.
- Ao entrar em voz, o próprio Skydive pode compartilhar áudio e tela e consumir o uso da sua conta. Confira as [orientações da OpenAI](https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows). Pausar o Listener não encerra uma sessão do Skydive.

## Solução de problemas

| Sintoma | O que verificar |
| --- | --- |
| Nenhuma reação | Em **Configurações → Ver diagnóstico**, confira o pico do microfone e a última chamada. O Listener verifica a entrada padrão a cada três segundos e tenta reconectar quando perde o dispositivo. Para forçar uma nova busca, use **Resetar**. |
| A despedida não recolheu a caixa | Confira **Configurações → Ver diagnóstico**. Se o microfone ainda estiver ativo, silencie-o no próprio Skydive. Confira a autorização e a versão do auxiliar. |
| Ícone vermelho com “Reconectando microfone…” | Confira se há uma entrada padrão no Windows. O ícone volta ao azul após o primeiro bloco de áudio. Se o problema persistir, veja o erro em **Configurações → Ver diagnóstico**. |
| Fica em “Starting voice…” | Teste Ctrl+D manualmente no Skydive e confira a conexão. A abertura da janela e a confirmação do microfone são etapas separadas. |
| Não encontra o aplicativo | A integração depende do registro do Skydive no menu Iniciar e de detalhes da versão do ChatGPT para Windows. Atualizações podem exigir ajustes. |
| Erro no download | Verifique a conexão e rode **instalar.cmd** novamente. Se o hash mudou, verifique a origem do modelo antes de atualizar os hashes. |

Para desinstalar, saia pelo menu do Listener. Na versão EXE, use **Configurações → Aplicativos → Aplicativos instalados** do Windows. Arquivos pessoais criados após a instalação podem permanecer em `.local`. Na versão ZIP, remova a pasta extraída. Guarde suas referências antes se quiser reutilizá-las.

## Contribua

[Como gerar o instalador](packaging/README.md)

Tem uma chamada melhor? Edite [commands.py](commands.py) ou as listas `CALLS` e `POP` em [listener.py](listener.py), atualize [Chamadas.txt](Chamadas.txt) e inclua um exemplo que deve ser aceito e outro que deve ser ignorado. Rode os testes no Windows com o ambiente instalado.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

Os testes não abrem o microfone nem enviam teclas. Ao relatar problemas, não publique áudio, referências, diagnósticos pessoais ou capturas com informações privadas.

Código sob [licença MIT](LICENSE). O modelo, as dependências e os produtos mencionados mantêm suas próprias licenças e marcas.
