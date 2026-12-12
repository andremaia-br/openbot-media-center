# Central de Mídia para o OpenBot

**Um lugar para todos os vídeos e imagens que os seus agentes do [OpenBot](https://github.com/nightly-labs/openbot) entregam, aberto dentro do próprio chat.** Cada projeto é uma pasta. As versões mandadas ao cartão de revisão entram sozinhas, a peça aprovada vai para `final/`, e as versões antigas são limpas depois que você aprova e o original está no Google Drive.

Funciona junto com a [Revisão de vídeo](https://github.com/andremaia-br/openbot-video-review) e a [Revisão de imagem](https://github.com/andremaia-br/openbot-image-review) do OpenBot, e também funciona sem elas.

[Read in English](README.md)

## Por quê

Agentes que fazem vídeo e imagem deixam arquivos por toda parte: versões ao lado de testes, cópias em duas pastas, brutos que ninguém lembra. Para achar a peça aprovada da semana passada, você precisa pedir a um agente. E o disco enche de versões que ninguém vai ver de novo.

A Central resolve isso com uma regra, **um projeto é uma pasta**, e com um cartão no chat onde você vê e limpa tudo.

## O que você tem

| | |
|---|---|
| **Um cartão no chat** | Capa 16:9 com miniaturas e o botão **Acessar Central de Mídia**. O toque abre a página inteira dentro do cartão, e o ✕ volta para a capa. Funciona no app do iPhone, no app do computador e na web. |
| **Abas Vídeos e Imagens** | Cada projeto mostra a peça atual, o status (em produção, em revisão, aprovado), as versões, o material e o link do Drive. |
| **Entrada automática** | Cada versão que um agente manda ao cartão de revisão é copiada para `versoes/`. Quando você aprova no cartão, a última versão vai para `final/`. As revisões de teste de um agente podem ficar de fora. |
| **Arquivos soltos, agrupados** | Vídeos e imagens soltos nas pastas de arte aparecem em "Fora de projeto", agrupados por pasta. Você move cada um para o `material/` de um projeto ou apaga. |
| **Área escondida** | Uma seção fechada com todos os vídeos soltos do servidor, das pastas maiores para as menores, para limpar à mão. |
| **Apagar pasta** | Apaga a pasta inteira de um projeto ou todos os arquivos soltos de um grupo. Os dois pedem dois toques. Projetos em revisão e aprovados sem link do Drive ficam protegidos. |
| **Limpeza** | 7 dias depois da aprovação saem as prévias, as versões antigas e as pastas de trabalho do agente. Depois de 30 dias sai também a última versão, e fica só `final/`. Nada é limpo antes de o projeto ter o link do Drive. |
| **Cópias leves** | Vídeos são servidos como cópias H.264 pequenas e imagens como JPEG de 1600 px, com miniaturas, para a página ficar rápida no celular. |

Tudo o que é movido ou apagado fica registrado num log.

## Como funciona

```
Arte/2026-12/<projeto>/
  projeto.json   título, agente, revisões ligadas, link do Drive, data de aprovação
  material/      assets deste projeto
  versoes/       <projeto>-v01, -v02…   (carrossel: -v02-1, -v02-2…)
  final/         a peça aprovada
```

- `videoteca.py servir` serve a página e uma pequena API JSON em `127.0.0.1`. O seu proxy reverso publica isso num caminho. A página fica atrás de uma chave secreta no endereço, como os cartões de revisão.
- `videoteca.py ciclo` roda a cada 10 minutos. Ele importa dos cartões de revisão, aplica a limpeza e prepara as cópias leves.
- Os agentes usam o comando `centraldemidia`, um link para `videoteca.py`. Veja [docs/GUIA-DO-AGENTE.md](docs/GUIA-DO-AGENTE.md).

## Instalação

Requisitos: Linux, Python 3.8 ou mais novo, `ffmpeg` e `ffprobe`, e um proxy reverso com HTTPS (os exemplos usam o Caddy). O programa usa `/usr/bin/ffmpeg` quando executável; se não existir, procura `ffmpeg` no `PATH`.

1. Clone o repositório em `/opt/openbot-media-center` e dê a pasta ao usuário do OpenBot. A chave secreta é criada ao lado do script na primeira vez que for necessária.
2. Copie `deploy/config.example.json` para `/opt/openbot-media-center/config.json` e ajuste (veja a tabela abaixo). Você também pode apontar `CENTRAL_CONFIG` para outro caminho.
3. Crie o comando dos agentes: `ln -s /opt/openbot-media-center/videoteca.py /usr/local/bin/centraldemidia`.
4. Instale as unidades de `deploy/` e ligue: `systemctl enable --now central-de-midia.service central-de-midia-ciclo.timer`.
5. Ponha a rota de `deploy/Caddyfile` no seu site e recarregue o proxy.
6. Ponha `docs/GUIA-DO-AGENTE.md` na pasta compartilhada dos agentes e peça que o sigam.
7. Peça a um agente para rodar `centraldemidia cartao` e postar o HTML com `openbot.html_render`.

Rode `./teste.sh` para conferir o fluxo inteiro numa pasta descartável. Ele não mexe nos seus arquivos nem no seu `config.json`.

### Configuração

| Chave | O que é |
|---|---|
| `base` | Pasta de dados do OpenBot (tem `Shared/` e `Agents/`). A área escondida procura aqui. |
| `raizes` | Pastas onde ficam os projetos. Revisões cujos arquivos vêm da segunda pasta viram projeto nela; as outras vão para a primeira. |
| `revisao`, `revisao_imagem` | Pastas de dados dos cartões de revisão de vídeo e de imagem. |
| `ignorar_origens` | Revisões cujos arquivos vêm destas pastas são ignoradas. Use para as revisões de teste de um agente. |
| `site` | Onde ficam as cópias leves e as miniaturas. |
| `url` | Endereço público da página, terminado em `/`. A chave secreta entra depois dele. |
| `porta` | Porta local do servidor da página. |
| `dono` | Nome que aparece nos logs quando você move ou apaga algo. |
| `log_limpeza`, `log_movimentos` | Arquivos de log. |
| `fora_da_busca` | Pastas extras que a área escondida deve pular. |

Um `agentes.json` opcional ao lado do script liga o id de cada agente ao nome dele. Assim a área escondida mostra "Videomaker" em vez de `agent-455c…`.

Os caminhos padrão ainda apontam para a estrutura do OpenBot por compatibilidade. Para operar fora dela, use `CENTRAL_CONFIG` para selecionar um JSON com caminhos próprios para `base`, `raizes`, `revisao` e `revisao_imagem`. Exemplo genérico para as duas origens:

```json
{
  "base": "/srv/media-center/data",
  "raizes": ["/srv/media-center/projects", "/srv/media-center/personal-projects"],
  "revisao": "/srv/reviews/video",
  "revisao_imagem": "/srv/reviews/image",
  "site": "/srv/media-center/site",
  "url": "https://media.example/",
  "log_limpeza": "/srv/media-center/logs/cleanup.log",
  "log_movimentos": "/srv/media-center/logs/moves.log"
}
```

`CENTRAL_CONFIG=/etc/media-center/config.json python3 /opt/media-center/videoteca.py importar` executa a importação local pela CLI. `videoteca.py servir` atende a página e sua API HTTP para ações da Central; não é um endpoint de webhook de revisão. O comando `cartao` só gera HTML para o cartão OpenBot, que um agente pode publicar com `openbot.html_render`. Essa entrega do cartão é específica do OpenBot; a CLI e o servidor web da Central podem ser usados sem ela. Eventos de conclusão pertencem aos projetos produtores de revisão.

## Segurança

- A página não tem login. Como os cartões de revisão, ela é protegida só pela chave secreta no endereço, que só aparece dentro do chat. Quem tiver o endereço pode mover e apagar arquivos soltos. Nunca compartilhe fora do OpenBot. Para trocar a chave, apague o arquivo `chave` e reinicie o serviço; o endereço antigo para de funcionar.
- O servidor só move e apaga arquivos que ele mesmo listou, nunca um caminho mandado pela página. Ele recusa apagar uma pasta com outro projeto dentro, um projeto em revisão e um projeto aprovado sem link do Drive.
- As unidades do systemd rodam com o usuário do OpenBot, com o sistema só para leitura e escrita apenas onde ficam os arquivos.

## Limites

- Um servidor, um dono. Não há contas nem permissões por pessoa.
- A página não consegue se prender ao login do OpenBot, porque o OpenBot roda os cartões isolados da sua sessão.
- Arquivos `.MOV` do iPhone na área escondida são servidos como originais. Eles tocam no Safari, mas podem não tocar no Chrome.
- Ainda não há capturas de tela, porque o acervo real é privado.

## Licença

MIT
