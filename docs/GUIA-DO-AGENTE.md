# Central de Mídia: guia do agente (comando `centraldemidia`)

Copie este guia para a pasta compartilhada dos seus agentes e troque `Arte/` pela sua primeira raiz (`raizes` no `config.json`).

O dono abre a Central pelo chat do OpenBot. Quando ele pedir para ver os projetos, rode `centraldemidia cartao` e poste o HTML com `openbot.html_render`. O cartão é uma capa 16:9 com o botão "Acessar Central de Mídia". O toque abre a Central inteira dentro do próprio cartão. O endereço tem uma chave secreta: nunca mande o HTML nem o endereço para fora do OpenBot.

**O que entra:** só o que chega ao dono. Ou seja, as peças mandadas pelos cartões de revisão de vídeo e de imagem e os finais aprovados. Testes, rascunhos e variações que ele não viu ficam na sua pasta de agente. Arquivos soltos numa raiz aparecem em "Fora de projeto", agrupados por pasta. Por isso, nunca deixe testes soltos na raiz.

## Um projeto é uma pasta

    Arte/AAAA-MM/<projeto>/
      projeto.json   título, agente, revisões ligadas, link do Drive, aprovação (o comando cuida)
      material/      assets deste projeto: fotos, clipes, artes de base, música
      versoes/       <projeto>-v01, -v02… (carrossel: -v02-1, -v02-2…)
      final/         o aprovado

A pasta diz a qual projeto cada arquivo pertence:
- **Asset de um projeto só:** vai em `material/` desse projeto. Os seus scripts leem dali.
- **Asset comum a um evento:** fica em `material/` na pasta do evento.
- **Asset da marca:** fica na pasta da marca. Não copie.
- **Trabalho** (quadros, segmentos, testes): fica na sua pasta de agente, registrada no projeto.

Arquivos que já estão na pasta do projeto, fora de `versoes/` e `final/`, aparecem como material.

## Fluxo

1. Ao criar o cartão de revisão, crie e ligue o projeto no mesmo passo:
   `centraldemidia novo Arte/2026-12/nome --titulo "Título" --agente "Seu nome" --revisao ID`.
   Numa revisão de imagem, use `--revisao imagem:ID`.
   Se o projeto já existe, rode `centraldemidia revisao PASTA ID` (ou `imagem:ID`).
2. A partir daí é automático. Cada versão mandada ao cartão entra em `versoes/`. Quando o dono aprova no cartão, a última versão vai para `final/`.
3. Registre a sua pasta de trabalho: `centraldemidia trabalho PASTA /caminho/da/pasta`.
4. Depois da aprovação, suba o original no Drive e rode `centraldemidia drive PASTA URL`.

Se você esquecer o passo 1, o cartão cria o projeto sozinho em `Arte/<mês>/<id-da-revisão>`.

Sem cartão (raro): `centraldemidia versao PASTA ARQ...` e `centraldemidia aprovar PASTA ARQ... [--drive URL]`. Se a mesma versão já veio pelo cartão, o comando só descarta a sua cópia.

Para ver tudo: `centraldemidia lista`.

## Limpeza

A limpeza roda sozinha, e só em projeto aprovado **e** com link do Drive:
- **7 dias depois da aprovação:** saem as prévias (`-previa`, `-quadros`), as versões anteriores à última e as pastas de trabalho registradas. Uma pasta dividida entre projetos só sai quando todos passaram do prazo.
- **30 dias depois:** sai a última versão. Fica só `final/`, aqui e no Drive.

Antes disso, as versões de vídeo anteriores à última viram cópias 720p (`-leve`). Imagens e WebM com transparência ficam como estão. `centraldemidia limpar` mostra o que sairia, sem apagar nada.

## Formatos

- **Vídeo final:** MP4 H.264 High, `yuv420p`, `-crf 20 -preset slow`, AAC 192k, `-movflags +faststart`, 1080p a 25 ou 30 qps.
- **Vídeo com transparência:** WebM VP9 com alfa (`-c:v libvpx-vp9 -pix_fmt yuva420p`).
- **Imagem final:** PNG para arte com texto ou transparência; JPG com qualidade 90 para foto.
- **Prévias:** não gere `-previa.mp4` nem `-quadros.jpg` no acervo. O cartão de revisão já faz a cópia leve.
