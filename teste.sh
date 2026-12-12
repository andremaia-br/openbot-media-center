#!/bin/bash
# Teste ponta a ponta numa área descartável (mktemp). Não toca no acervo real nem no config.json.
set -eu
V=$(dirname "$(realpath "$0")")/videoteca.py
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
B=$T/base; S=$B/Shared; A=$B/Agents/agente-x/saida
mkdir -p $S/arte $S/pessoal $S/rv $S/ri $A $B/Agents/dev $T/site
cat > $T/config.json <<EOF
{"base":"$B","raizes":["$S/arte","$S/pessoal"],"revisao":"$S/rv","revisao_imagem":"$S/ri",
 "ignorar_origens":["$B/Agents/dev/"],"site":"$T/site","url":"http://localhost/central/","dono":"Teste",
 "log_limpeza":"$T/limpeza.log","log_movimentos":"$T/movimentos.log"}
EOF
export CENTRAL_CONFIG=$T/config.json
vt() { python3 -I $V "$@"; }
for i in 1 2; do ffmpeg -nostdin -v error -y -f lavfi -i testsrc=d=3:s=640x360:r=25 -f lavfi -i sine=d=3 -vf "hue=h=$((i*90))" -shortest $A/v$i.mp4; done
for i in 1 2 3; do ffmpeg -nostdin -v error -y -f lavfi -i color=c=0x22$i$i$i$i:s=1080x1350 -frames:v 1 $A/img$i.png; done
# revisão de imagem (carrossel de 2) com v1 cuja origem sumiu -> usa o original guardado pelo cartão
mkdir -p $S/ri/carrossel-x/v1; cp $A/img1.png $S/ri/carrossel-x/v1/1.png; cp $A/img2.png $S/ri/carrossel-x/v1/2.png
cat > $S/ri/carrossel-x/revisao.json <<EOF
{"id":"carrossel-x","titulo":"Carrossel X","agente_nome":"Diretor de Arte","status":"aberta","criada":"2026-12-07T10:00:00-0300",
 "versoes":[{"n":1,"origem":["$A/sumiu1.png","$A/sumiu2.png"],"meta":{"quadros":[{"ext":".png"},{"ext":".png"}]}}]}
EOF
# revisão de vídeo pessoal ligada depois a um projeto já existente
mkdir -p $S/rv/video-y
cat > $S/rv/video-y/revisao.json <<EOF
{"id":"video-y","titulo":"Vídeo Y","agente_nome":"Videomaker","status":"aberta","criada":"2026-12-07T10:00:00-0300",
 "versoes":[{"n":1,"origem":"$A/v1.mp4"}]}
EOF
# revisão de teste (origem em ignorar_origens): não pode entrar
mkdir -p $S/rv/teste-dev
echo "{\"id\":\"teste-dev\",\"status\":\"aberta\",\"versoes\":[{\"n\":1,\"origem\":\"$B/Agents/dev/x.mp4\"}]}" > $S/rv/teste-dev/revisao.json

echo "== projeto existente com v08 do agente; liga a revisão de vídeo"
vt novo $S/pessoal/2026-12/y --titulo "Y" >/dev/null
cp $A/v2.mp4 $B/Agents/agente-x/v8.mp4; vt versao $S/pessoal/2026-12/y $B/Agents/agente-x/v8.mp4 >/dev/null
vt revisao $S/pessoal/2026-12/y video-y
echo "== importar (carrossel vira projeto sozinho)"; vt importar
echo "== segunda rodada não repete"; vt importar; echo "(nada acima = ok)"
echo "== nova versão do carrossel; o agente também roda versao do mesmo arquivo"
python3 - $S/ri/carrossel-x/revisao.json "$A" <<'EOF'
import json,sys; f,a=sys.argv[1:]; d=json.load(open(f))
d['versoes'].append({"n":2,"origem":[f"{a}/img3.png",f"{a}/img2.png"],"meta":{}}); json.dump(d,open(f,'w'))
EOF
vt importar
P=$(dirname "$(find $S/arte -name projeto.json)"); cp $A/img3.png $T/d1.png; cp $A/img2.png $T/d2.png; vt versao $P $T/d1.png $T/d2.png
[ -e $T/d1.png ] && { echo "ERRO: origem não descartada"; exit 1; }
echo "== aprovação no cartão vira final"
python3 - $S/ri/carrossel-x/revisao.json <<'EOF'
import json,sys; f=sys.argv[1]; d=json.load(open(f)); d.update(status='aprovada',aprovada_em='2026-12-07T11:00:00-0300'); json.dump(d,open(f,'w'))
EOF
vt importar; vt lista
find $S/arte $S/pessoal -type f | sed "s#$S/##" | sort
[ -z "$(find $S -path '*teste-dev*' -name projeto.json)" ] || { echo "ERRO: revisão ignorada entrou"; exit 1; }
echo "== cópias leves e estado da página"
find "$S/arte" "$S/pessoal" -type f ! -name projeto.json -exec touch -t 202001010000 {} +
vt gerar
python3 -I - "$V" <<'EOF'
import sys, importlib.util
spec = importlib.util.spec_from_file_location('v', sys.argv[1]); v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
e = v.estado()
for p in e['projetos']:
    print(f"{p['titulo']}: {p['status']}, {len(p['arquivos'])} arquivos, {len(p['material'])} de material")
assert len(e['projetos']) == 2, 'esperava 2 projetos'
import os; m = os.listdir(os.path.join(v.SITE, v.chave(), 'm')); print(len(m), 'cópias leves e capas'); assert len(m) >= 8
assert v.carregador(v.endereco()).count('embutido:true') == 1
print('ok')
EOF
