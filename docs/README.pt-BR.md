<div align="center">

<img src="images/icon.svg" width="72" height="72" alt="">

# Talaria Notify

**Notificações em tempo real para o Talaria**

Um plugin para o [Hermes Agent](https://github.com/NousResearch/hermes-agent) que envia as notificações ao app [Talaria](https://github.com/0t2/hermes-talaria-android) para Android na hora em que acontecem.<br>
Nenhum servidor próprio: ele roda dentro do Hermes que você já tem.

<a href="../README.md"><kbd>&nbsp;English&nbsp;</kbd></a>
<a href="README.zh-TW.md"><kbd>&nbsp;繁體中文&nbsp;</kbd></a>
<a href="README.zh-CN.md"><kbd>&nbsp;简体中文&nbsp;</kbd></a>
<a href="README.ja.md"><kbd>&nbsp;日本語&nbsp;</kbd></a>
<a href="README.ko.md"><kbd>&nbsp;한국어&nbsp;</kbd></a>
<a href="README.es.md"><kbd>&nbsp;Español&nbsp;</kbd></a>
<a href="README.pt-BR.md"><kbd>&nbsp;<b>Português</b>&nbsp;</kbd></a>
<a href="README.fr.md"><kbd>&nbsp;Français&nbsp;</kbd></a>
<a href="README.de.md"><kbd>&nbsp;Deutsch&nbsp;</kbd></a>
<a href="README.it.md"><kbd>&nbsp;Italiano&nbsp;</kbd></a>

[Instalação](#instalação) · [Registro de alterações](../CHANGELOG.md) · [Talaria para Android](https://github.com/0t2/hermes-talaria-android) · [Talaria para a web](https://github.com/0t2/hermes-talaria-web)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../LICENSE)

</div>

<br>

**Resumindo**

- Um plugin no Hermes, o app ntfy no celular e um interruptor no Talaria: as notificações chegam em segundos, e não em minutos.
- Nada mais para rodar. Por padrão, o push passa pelo `ntfy.sh` público, que só chega a ver uma mensagem criptografada.
- Opcional: seu próprio servidor ntfy dentro de uma tailnet, para que nada saia da sua rede e não haja limite diário.
- Não sabe qual escolher? Passe [o prompt abaixo](#deixe-o-seu-hermes-configurar) ao seu Hermes: ele examina a sua instalação e sugere uma das opções.

> [!NOTE]
> O Talaria é um cliente não oficial. Ele não é feito, endossado nem mantido pela Nous Research.

O Talaria funciona sem este plugin: ele verifica por conta própria se há relatórios agendados e respostas concluídos, com alguns minutos de atraso. Com o plugin instalado no seu Hermes, a notificação chega em segundos, em todos os dispositivos que você registrou.

## O que você instala

- **Na máquina do Hermes:** este plugin. Ele roda dentro do Hermes; não há nenhum outro serviço para iniciar.
- **Em cada celular ou tablet:** o app [ntfy](https://ntfy.sh), que recebe o push e o entrega ao Talaria.
- **Nenhum servidor seu.** Por padrão, o push passa pelo `ntfy.sh` público, que só chega a ver uma mensagem criptografada. Rodar seu próprio servidor ntfy é opcional.

Por enquanto, só o ntfy é compatível. O Talaria fala [UnifiedPush](https://unifiedpush.org), então outros distribuidores podem funcionar, mas nenhum foi testado.

Duas formas de transportar o push:

| | TL;DR | Escolha quando |
|---|---|---|
| **`ntfy.sh`** (padrão) | Nada para rodar nem configurar. Há um limite diário de mensagens. | Você quer o mínimo de manutenção, ou o seu celular não está em uma tailnet. |
| **[Seu próprio ntfy no Tailscale](#seu-próprio-servidor-ntfy-no-tailscale)** | Um contêiner e uma linha de `tailscale serve`. Sem limite, e nada sai da sua rede. O celular precisa continuar no Tailscale. | A máquina do Hermes e o seu celular já estão na mesma tailnet. |

## Instalação

**TL;DR:** dois comandos na máquina do Hermes e depois um interruptor no app.

O Talaria Notify é compatível com o Hermes 0.23.6 e 1.0.0 e é testado nas duas versões. Ele precisa do plugin Hermes Mobile (`hermes-mobile-app-connector`) ativado. O Hermes o instala e ativa por padrão quando consegue baixá-lo.

O Hermes 0.23.6 obtém a entrada do conector no catálogo de plugins on-line, então uma instalação nova e off-line fica sem conector. O Hermes 1.0.0 inclui a entrada no catálogo que vem embutido, mas em uma instalação nova ainda precisa baixar o plugin em si.

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

Os mesmos dois comandos funcionam em uma instalação no host e dentro de um contêiner Docker. Não é preciso reiniciar.

Executada em um terminal, a instalação termina com um menu com as duas configurações do plugin. Escolha **Done** (ou pressione `q`): os padrões estão certos, a não ser que você rode seu próprio servidor ntfy sem TLS.

Depois, no Talaria, em cada dispositivo: Configurações, Notificações, Notificações em tempo real. Com um dispositivo registrado, `hermes send -t push "test"` envia uma notificação pelo caminho inteiro sem chamar nenhum modelo.

No Android, **Progresso em tempo real** vem desativado. Ative em cada dispositivo para receber em silêncio as atualizações de `/activity` do Hermes Mobile. Elas consomem a cota de notificações push. As versões anteriores do plugin continuam enviando as notificações habituais.

Para atualizar: `hermes plugins update talaria-notify`. O Hermes 0.23.6 recarrega o plugin sozinho e avisa; se em vez disso ele pedir um reinício, execute `hermes gateway restart` (e reinicie o painel, se você roda um separadamente).

Atualizar a partir de uma cópia instalada antes de o endereço do relay levar um token (veja [CHANGELOG.md](../CHANGELOG.md)) sempre exige esse reinício, do gateway e de um painel que rode separadamente: até lá, o Hermes continua entregando aos apps o endereço antigo, que o relay atualizado não atende mais. Depois do reinício, cada perfil precisa ser pareado de novo. O Talaria faz isso sozinho na próxima sincronização; abrir o app, ou desativar e reativar as notificações em tempo real, faz isso na hora. Até que um dispositivo tenha feito isso, as notificações chegam pela verificação do próprio app, com alguns minutos de atraso.

Para remover: primeiro desative as notificações em tempo real no app, depois `hermes plugins remove talaria-notify`, depois reinicie o Hermes (`hermes gateway restart`, e um painel que rode separadamente). O plugin para de escutar quando o Hermes o descarrega; o reinício garante isso em um Hermes que não o descarregue. O que fica para trás é `plugin-data/talaria-notify/` na pasta base raiz do Hermes: `devices.json` (o endpoint de push e a chave pública de cada dispositivo), `relay-token` e um `devices.json.lock` (além de `devices.json.corrupt`, se o arquivo já foi danificado alguma vez). Apague a pasta depois que o plugin for removido. O app vem primeiro porque um perfil que continua pareado mantém no Hermes o endereço do relay, onde nada mais responde.

### Deixe o seu Hermes configurar

**TL;DR:** cole isto em um chat com o seu Hermes. Ele verifica a sua instalação, instala o plugin, recomenda um servidor de push para o seu ambiente e espera a sua resposta antes de executar qualquer coisa fora do Hermes.

```text
Configure as notificações em tempo real do Talaria neste Hermes. Leia primeiro o README
em https://github.com/0t2/hermes-talaria-notify e depois siga os passos abaixo.
Pergunte a mim antes de qualquer coisa que altere esta máquina fora do Hermes.

1. Verifique, e me diga o que encontrou:
   - a sua versão do Hermes (o plugin é testado na 0.23.6 e na 1.0.0) e se o plugin
     `hermes-mobile-app-connector` está ativado;
   - se você roda no host ou dentro de um contêiner Docker;
   - se esta máquina tem Tailscale (`tailscale status`) e Docker (`docker version`);
   - se já há um servidor ntfy rodando aqui.

2. Instale o plugin: `hermes plugins install 0t2/hermes-talaria-notify --enable` e
   depois `hermes talaria-notify doctor`. Mostre o que o doctor imprimiu. Se a
   instalação abrir um menu de configurações, deixe os padrões. Não altere nenhuma
   outra configuração do Hermes.

3. Recomende uma forma de transportar o push, em duas ou três frases que citem o que
   você encontrou no passo 1, e espere a minha resposta:
   - O `ntfy.sh` público: nada para rodar, um limite diário de mensagens, e o celular
     só precisa de internet. Recomende quando esta máquina não tiver Tailscale ou não
     tiver Docker, ou quando eu quiser o mínimo de manutenção.
   - Meu próprio ntfy dentro da minha tailnet: um contêiner e uma linha de
     `tailscale serve`, sem limite, nada sai da minha rede, mas o celular precisa
     continuar no Tailscale. Recomende quando esta máquina estiver em uma tailnet e
     houver Docker disponível, e pergunte se o meu celular está na mesma tailnet.
   - Meu próprio ntfy sem HTTPS: só se eu pedir. Precisa da configuração do plugin
     `allow_http_endpoints: true`.

4. Se eu escolher meu próprio ntfy, siga "Example: ntfy in Docker behind tailscale serve"
   no README. Olhe primeiro o `tailscale serve status`, escolha uma porta HTTPS que
   esteja livre e não mexa no que já está sendo servido. Depois verifique `/v1/health`
   pelo endereço da tailnet. Se você estiver dentro de um contêiner e não puder
   executar Docker nem Tailscale, me passe os comandos preenchidos para esta máquina e
   espere eu dizer que foram executados. Se o Hermes roda em um contêiner, verifique
   também, de dentro dele, se o endereço do ntfy é resolvido e responde.

5. Termine com o que eu faço no celular, com o endereço real preenchido: instalar o
   app ntfy; com meu próprio servidor, defini-lo como servidor padrão nas configurações
   do ntfy; depois, no Talaria, abrir Configurações, Notificações, Notificações em
   tempo real e ativar (desativar e ativar de novo, se já estava ativado). Diga para
   eu não me inscrever em um tópico manualmente. Depois ofereça executar
   `hermes send -t push "test"`, e leia o log do gateway em busca da linha
   `talaria-notify: sent to <host>` para confirmar por qual servidor ela passou.
```

## Como funciona

```
O Hermes conclui uma tarefa agendada ou uma resposta
  -> o plugin Hermes Mobile envia a notificação a este plugin, em loopback
  -> este plugin a criptografa para cada dispositivo registrado (Web Push, RFC 8291) e a
     envia ao endpoint ntfy do dispositivo
  -> o app ntfy no dispositivo a entrega ao Talaria, que a descriptografa e notifica você
```

- O plugin escuta só em `127.0.0.1:8377`. Nada é aberto para a rede; ele só faz requisições de saída.
- Esse listener só responde a programas na máquina do Hermes. Ele recusa uma requisição feita por uma página web (com um `Origin`, ou com um `Host` diferente de `127.0.0.1:8377` ou `localhost:8377`), uma que veio por um proxy (`X-Forwarded-…`, `Forwarded` ou `Via`) e uma que o próprio plugin enviou, para que o endpoint de um dispositivo não possa levar uma notificação de volta para dentro. Não coloque um proxy na frente dele.
- O endereço para o qual o Hermes envia as notificações termina em um token aleatório, criado no primeiro uso e guardado em `plugin-data/talaria-notify/relay-token`, legível só por você. Uma requisição sem ele recebe `404`, de modo que um programa executado por outro usuário da máquina não consegue fazer nada ser enviado aos seus dispositivos, nem fica sabendo quais dispositivos existem ou como foram os pushes. Os programas que você mesmo executa podem ler esse arquivo, assim como podem ler o resto da sua pasta base do Hermes.
- Isso vale enquanto o Hermes ocupa a porta. Um programa que escute em `127.0.0.1:8377` antes do Hermes, ou enquanto o gateway está parado, recebe no lugar dele o que o Hermes envia para lá: o endereço com o token, e as notificações como o Hermes as criptografou, que ele não consegue ler. O plugin então avisa no log (`port 8377 is held by a program that does not answer as this plugin's relay`) e o `doctor` falha. Qualquer programa na máquina também pode manter o listener ocupado, de modo que as notificações chegam atrasadas, pela verificação do próprio app. Em uma máquina que você divide com pessoas em quem não confia, mantenha o gateway rodando e olhe o `doctor` quando as notificações pararem.
- Ele encaminha o que o plugin Hermes Mobile envia sem ler, a não ser o tipo da notificação. O texto de uma notificação já vem criptografado pelo Hermes com uma chave que só os seus dispositivos têm, e é criptografado mais uma vez para cada dispositivo.
- Quais notificações existem, e quando uma tarefa fica em silêncio, quem decide é o plugin Hermes Mobile, não este.
- Um dispositivo se registra por rotas protegidas pelo seu login do Hermes. Os registros ficam em `plugin-data/talaria-notify/devices.json` na sua pasta base do Hermes, legíveis só por você. Eles guardam o endpoint de push e a chave pública de cada dispositivo.
- Apagar `relay-token` faz um novo ser criado. Todos os perfis então precisam ser pareados de novo, como depois da atualização descrita em Instalação.
- Os logs citam o host do servidor de push e o resultado, nunca um endpoint, uma chave ou qualquer texto.

## Limites

- **O `ntfy.sh` tem um limite diário de mensagens** no uso gratuito. Cada notificação conta uma vez por dispositivo. Quando o limite é atingido, o plugin não tenta de novo; a verificação do próprio app ainda traz o relatório mais tarde. Para ficar abaixo dele, escolha no app quais tipos de notificação um dispositivo recebe, ou rode seu próprio servidor ntfy.
- **Não testado no Windows.** Lá o listener toma a porta só para si, mas nada foi executado nesse sistema.
- **Um perfil não pode estar pareado com o app oficial Hermes Mobile ao mesmo tempo.** O Hermes guarda um endereço de relay por perfil.
- **Com `plugins.isolation: host` não há notificação push nenhuma**, porque o próprio plugin Hermes Mobile não consegue rodar ali.
- Cada tentativa de envio tem 10 segundos no total para resolver o nome do servidor, conectar, enviar o push e ler a resposta. Falhas temporárias, como falta de conexão, tempo de espera esgotado, `408`, um `5xx` que admite nova tentativa ou a saturação das consultas de nomes, permitem até três novas tentativas se houver espaço na fila. Elas ficam agendadas para 1, 2 e 4 segundos após a falha anterior e rodam separadas das primeiras tentativas, quatro por vez. Com as três novas tentativas e sem espera na fila, erros imediatos levam cerca de 7 segundos e o tempo de espera esgotado em todas as tentativas, cerca de 47. Se o push continuar falhando ao fim das tentativas, a notificação é descartada para aquele dispositivo. A saturação das consultas de nomes deixa o contador de falhas do dispositivo inalterado.
- Quando o Hermes para ou descarrega o plugin, os envios na fila são descartados e os que já estão em andamento podem ser interrompidos. A verificação do próprio Talaria traz o relatório mais tarde.
- O ntfy responde `507` para um dispositivo cujo app ntfy não está conectado a ele (desinstalado, ou ainda não configurado). Isso não é tentado de novo, e o registro é mantido.
- Um dispositivo que cinco notificações seguidas não alcançaram passa a ser tentado uma vez a cada 15 minutos, em vez de todas as vezes, até que um push passe; a rota de status informa isso e o `doctor` anota. Enquanto essa verificação estiver na fila ou em andamento, as outras notificações ignoram esse dispositivo. Depois de 30 dias sem nenhum sucesso, o registro dele é removido, como acontece na hora quando o servidor de push diz que o endpoint não existe mais (`404`, `410`). O app se registra de novo sozinho na próxima sincronização. Envios que não puderam ser criptografados ou foram bloqueados por `allow_http_endpoints` ficam fora desses limites.
- Uma notificação longa demais para um só push (cerca de 4 KB) é substituída por uma nota curta sem o texto. O Talaria não mostra nada para essa nota; a verificação dele traz o relatório mais tarde.
- No máximo 16 dispositivos por perfil, e 64 perfis com dispositivos.
- O `doctor` mostra o último resultado de cada registro ativo desde o início do relay e os motivos das últimas 32 remoções automáticas entre todos os perfis. Registrar o dispositivo novamente apaga o resultado anterior.
- O relay verifica o registro antes da primeira tentativa e de cada nova tentativa. Ele ignora o dispositivo se o registro foi removido ou substituído ou se o envio está em pausa. Se um teste com o mesmo registro der certo, o relay envia a notificação que estava na fila. Após uma atualização, reinicie qualquer painel que ainda use o código antigo antes de registrar o dispositivo novamente. Com esse código, o relay não consegue distinguir dois registros idênticos feitos no mesmo segundo.
- Se `devices.json` for danificado, nada é encaminhado, o log avisa a cada notificação e o `doctor` falha. O próximo dispositivo que se registrar começa um arquivo novo; o plugin guarda o antigo ao lado como `devices.json.corrupt` em vez de escrever por cima dele. Os dispositivos que estavam nele precisam desativar e reativar as notificações em tempo real. Um `devices.json` ou `relay-token` que não pode ser aberto (o dono ou as permissões mudaram) é deixado como está e relatado do mesmo jeito: corrija as permissões, e nada precisa ser pareado de novo. Se o arquivo estiver danificado, excluir um dispositivo retorna um erro e deixa o arquivo no lugar.

## Configurações

No `config.yaml` da pasta base raiz do Hermes, em `plugins.entries.talaria-notify.settings`:

| Chave | Padrão | Significado |
|---|---|---|
| `port` | `8377` | Porta de loopback do relay |
| `private_inbox` | `false` | Permite alertas do `talaria-cli` para a caixa privada do Android, sem texto nem título. Após o pareamento, use `talaria push NAME CODE` para ativar ou `talaria push NAME off` para desativar. |
| `allow_http_endpoints` | `false` | Enviar também para endpoints `http://`: um ntfy auto-hospedado sem TLS |

Com o `ntfy.sh` não há nada para configurar: os endpoints dele já são `https://`, e o Hermes não precisa de certificado para este plugin.

Reinicie o Hermes depois de alterar `port`: o listener só muda de lugar nesse momento, e os apps se pareiam de novo com o novo endereço na próxima sincronização. `allow_http_endpoints` é lido a cada envio: desativado, o plugin para de enviar aos endpoints `http://` que se registraram enquanto ele estava ativado. Uma configuração que não pode ser usada (uma porta fora de 1024 a 65535, uma configuração que não pode ser lida) dá lugar ao padrão, e o `doctor` falha até que ela seja corrigida.

## Seu próprio servidor ntfy no Tailscale

**TL;DR:** rode o ntfy ao lado do Hermes, coloque-o atrás do `tailscale serve` para ter HTTPS e aponte o app ntfy para ele. O plugin não precisa de nenhuma configuração para isso.

Opcional. Com um servidor ntfy dentro da sua tailnet, as notificações nunca saem da sua própria rede, e o `ntfy.sh` e os limites dele saem de cena. Este plugin não precisa de nenhuma mudança para isso: ele envia para qualquer endpoint que o app ntfy entregue ao Talaria.

O que é preciso:

1. **Rode o ntfy** em uma máquina da sua tailnet; a própria máquina do Hermes serve. Veja [o guia de instalação do ntfy](https://docs.ntfy.sh/install/).
2. **Dê HTTPS a ele pelo Tailscale**, para que o padrão do plugin (só endpoints `https://`) continue valendo. Com o MagicDNS e os certificados HTTPS ativados na tailnet, o [`tailscale serve`](https://tailscale.com/kb/1312/serve) coloca a porta do ntfy atrás de `https://<machine>.<tailnet>.ts.net` com um certificado de verdade.
3. **Defina o `base-url` do ntfy** com esse endereço, e `behind-proxy: true`. O endpoint que um dispositivo recebe é montado a partir de `base-url`; um errado manda o Hermes para um endereço que ele não alcança.
4. **Se você ativou o controle de acesso no ntfy**, deixe qualquer um publicar nos tópicos do UnifiedPush: `ntfy access '*' 'up*' write-only`. O nome do tópico é o segredo, como no `ntfy.sh`.
5. **No app ntfy de cada dispositivo**, defina esse endereço como servidor padrão e depois desative e reative as notificações em tempo real no Talaria, para que cada dispositivo registre um endpoint no seu servidor.

### Exemplo: ntfy no Docker atrás do tailscale serve

**TL;DR:** três comandos na máquina do Hermes, duas configurações no celular.

Esta é uma configuração com a qual o plugin já foi usado: Hermes instalado diretamente em um Mac, ntfy no Docker na mesma máquina e o celular na mesma tailnet. Troque `<machine>.<tailnet>.ts.net` pelo nome da máquina na tailnet (o `tailscale status` mostra) e `8447` por qualquer porta HTTPS que o `tailscale serve status` ainda não liste.

```sh
# 1. ntfy, só em loopback, informado do endereço que os dispositivos vão usar
docker run -d --name ntfy --restart unless-stopped \
  -p 127.0.0.1:2586:80 \
  -v ntfy-cache:/var/cache/ntfy \
  -e NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net:8447 \
  -e NTFY_BEHIND_PROXY=true \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  binwiederhier/ntfy serve

# 2. HTTPS só dentro da tailnet, com o certificado do Tailscale
tailscale serve --bg --https=8447 http://127.0.0.1:2586

# 3. Verifique pelo endereço que o celular vai usar
curl https://<machine>.<tailnet>.ts.net:8447/v1/health    # {"healthy":true,...}
```

No celular, com o Tailscale conectado:

1. No app ntfy: o menu no canto superior direito, Configurações (Settings), Servidor padrão (Default server), `https://<machine>.<tailnet>.ts.net:8447`. Não se inscreva em um tópico manualmente: isso não muda o servidor padrão, e o Talaria cria o dele.
2. No Talaria: Configurações, Notificações, Notificações em tempo real. Ative, ou desative e ative de novo se já estava ativado, para que o dispositivo se registre no seu servidor. Uma nova entrada do Talaria aparece então na lista do ntfy.

3. Opcional: o app ntfy sugere WebSocket para um servidor que não seja o `ntfy.sh`, para gastar menos bateria. Aceite a sugestão dele (“Use WebSockets”) ou defina isso em Configurações, Avançado (Advanced), Protocolo de conexão (Connection protocol). Nada muda no servidor: o `tailscale serve` deixa o WebSocket passar (`/<topic>/ws` responde `101 Switching Protocols` pelo endereço da tailnet). Se depois disso o app informar um erro de conexão, volte essa mesma configuração ao que era.

Para ver por onde uma notificação passou, procure a linha do plugin no log do gateway do Hermes: `talaria-notify: sent to <host>: HTTP 200`. Enquanto ela ainda citar `ntfy.sh`, o dispositivo ainda não se registrou no seu servidor.

O servidor não exige login aqui: qualquer dispositivo da tailnet pode publicar e se inscrever, e o nome do tópico é o segredo, como no `ntfy.sh`. Nada pode ser alcançado de fora da tailnet, porque o `tailscale serve` (ao contrário do `tailscale funnel`) fica dentro dela. O `allow_http_endpoints` do plugin continua `false`: o endereço é `https://`.

Para desfazer: `tailscale serve --https=8447 off` e `docker rm -f ntfy`.

Não testado: o Hermes, em um contêiner Docker, alcançar o endereço da tailnet.

### O que vale saber

- **Quem decide qual servidor é usado é o dispositivo, não o plugin.** O plugin envia para o endpoint com que cada dispositivo se registrou. A troca de servidor acontece no app ntfy e com um novo registro a partir do Talaria; atualizar ou reiniciar o plugin não muda nada de lugar.
- **Cada dispositivo precisa continuar conectado ao Tailscale.** Enquanto não estiver, nenhum push chega; a verificação do próprio Talaria ainda traz o relatório mais tarde. O Android roda uma VPN por vez.
- **A máquina do Hermes precisa alcançar o endereço do ntfy.** Com o Hermes em um contêiner Docker, verifique de dentro do contêiner se o nome da tailnet é resolvido e responde.
- O app ntfy mantém sua própria conexão aberta com um servidor que não seja o `ntfy.sh`, e mostra uma notificação permanente enquanto faz isso.
- Sem HTTPS, defina `allow_http_endpoints: true` em vez do passo 2. O Tailscale já criptografa a conexão, e cada notificação também é criptografada para o dispositivo dela.

## Do que este plugin depende

Ele fica atrás do plugin Hermes Mobile do próprio Hermes e depende de duas coisas que esse plugin faz hoje, mas não documenta para terceiros: ele aceita um relay em `http://` de loopback, e o formato do que ele envia para lá. Se uma das duas mudar, as notificações em tempo real param e o Talaria volta às próprias verificações até que este plugin seja atualizado.

O plugin inicia um pequeno listener HTTP de dentro do Hermes. A documentação de plugins do Hermes não oferece nem proíbe isso.

## Para desenvolvedores de apps

Nada neste plugin está preso ao Talaria. Qualquer app que receba UnifiedPush pode receber as mesmas notificações:

1. Registrar-se num distribuidor UnifiedPush, como o ntfy. Ele dá ao app um endpoint e as chaves Web Push.
2. Registrar o dispositivo neste plugin, por uma rota protegida pelo login do Hermes.
3. Parear o perfil com o plugin Hermes Mobile, passando o endereço do relay que a rota de status deste plugin informa. Guardar o `install_id` e o `preview_key` que ele devolve.
4. Descriptografar cada push (Web Push) e depois abrir a parte selada com o `preview_key`. Descartar a mensagem que não tiver parte selada.

As rotas, os passos e o formato das mensagens estão em [docs/protocol.md](protocol.md).

Antes de construir em cima disso:

- **Sem push do navegador.** Os pushes não levam cabeçalho VAPID, que os serviços de push dos navegadores esperam, então uma página web não consegue recebê-los pelo push do próprio navegador.
- **Só o ntfy foi testado** como distribuidor. Existem distribuidores UnifiedPush para Android e Linux; para iOS não existe nenhum.
- **Um relay por perfil.** Um perfil pareado por este plugin deixa de estar pareado com o app oficial Hermes Mobile, e vice-versa.

## Desenvolvimento

```sh
python -m pytest --no-skips    # precisa de pytest, cryptography, fastapi e httpx; sem os dois últimos, os testes de rotas são pulados
```

Todo pull request executa o mesmo no GitHub (`.github/workflows/test.yml`). Antes de abrir um PR com uma mudança de código, execute o pytest e teste no Hermes 0.23.6 e 1.0.0. Em cada versão, instale o plugin, execute `hermes talaria-notify doctor` e envie uma notificação de teste a um dispositivo registrado em um servidor de push local com `hermes send -t push "test"`.

Veja em [AGENTS.md](../AGENTS.md) o que precisa continuar valendo quando o código muda.

## Status

Versão 0.2.0. Os avisos da caixa de entrada privada ficam desativados por padrão. Foi usado em um celular Android, pelo `ntfy.sh` e por um ntfy auto-hospedado atrás do Tailscale ([o exemplo acima](#exemplo-ntfy-no-docker-atrás-do-tailscale-serve)), e com um servidor de push local.

## Agradecimentos

O Talaria se inspira no [hermes-conduit](https://github.com/kaishi00/hermes-conduit), o cliente para iOS de kaishi00. É um projeto independente, escrito do zero sobre a API nativa do Hermes: não compartilha código com o hermes-conduit nem é compatível com o plugin do Conduit ou com o protocolo dele. Seu nome vem das sandálias aladas de Hermes. O [Hermes Agent](https://github.com/NousResearch/hermes-agent) é da Nous Research. Os pushes trafegam por [UnifiedPush](https://unifiedpush.org) e [ntfy](https://ntfy.sh).

## Licença

[MIT](../LICENSE), assim como o [hermes-conduit](https://github.com/kaishi00/hermes-conduit). O plugin não inclui código de terceiros: ele usa os pacotes `cryptography` e FastAPI que vêm com o Hermes.
