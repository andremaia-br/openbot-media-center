#!/usr/bin/env python3
"""centraldemidia: acervo de vídeos e imagens por projeto, página no chat do OpenBot (cartão com chave secreta, como os de revisão) e limpeza combinada.

O que passa pelos cartões de revisão (vídeo e imagem) entra sozinho, a cada 10 min.

  centraldemidia novo PASTA --titulo "T" [--agente NOME] [--revisao ID|imagem:ID]
  centraldemidia revisao PASTA ID|imagem:ID  liga uma revisão (cartão) ao projeto; as versões dela entram sozinhas
  centraldemidia versao PASTA ARQ...         versão sem cartão: move para versoes/ como <projeto>-vNN
  centraldemidia aprovar PASTA ARQ...        aprovação sem cartão: move para final/ e marca a data
  centraldemidia drive PASTA URL             anota o link do Drive do final
  centraldemidia trabalho PASTA CAMINHO      pasta de trabalho a apagar 7 dias depois da aprovação
  centraldemidia cartao                      HTML do cartão para openbot.html_render (abre a Central no chat)
  centraldemidia lista | link | gerar | importar | servir
  centraldemidia limpar [--aplicar]          mostra (ou faz) a limpeza: prévias, versões velhas e trabalho
"""
import argparse, datetime, fcntl, filecmp, hashlib, json, os, re, shutil, subprocess, sys, urllib.error, urllib.request, uuid

AQUI = os.path.dirname(os.path.realpath(__file__))
try:  # config.json ao lado do script (ou em CENTRAL_CONFIG); veja deploy/config.example.json
    CFG = json.load(open(os.environ.get('CENTRAL_CONFIG') or os.path.join(AQUI, 'config.json')))
except FileNotFoundError:
    CFG = {}
BASE = CFG.get('base', '/var/lib/openbot/OpenBot')  # pasta de dados do OpenBot (Shared/ e Agents/)
RAIZES = CFG.get('raizes', [f'{BASE}/Shared/Arte'])  # onde ficam os projetos; a 2ª recebe as revisões feitas nela
REVISAO = CFG.get('revisao', f'{BASE}/Shared/Revisao')
REVISAO_IMG = CFG.get('revisao_imagem', f'{BASE}/Shared/Revisao-Imagem')
IGNORAR = tuple(CFG.get('ignorar_origens', []))  # revisões cujas versões vêm daqui não entram (testes)
SITE = CFG.get('site', '/srv/central-de-midia')  # cópias leves e miniaturas
URL = CFG.get('url', '')  # endereço público da página, terminado em /
PORTA = int(CFG.get('porta', 8097))
DONO = CFG.get('dono', 'o dono')  # quem aparece nos registros de mover e apagar
LOG = CFG.get('log_limpeza', f'{BASE}/Shared/CentralDeMidia/limpeza.log')
MOVS = CFG.get('log_movimentos', f'{BASE}/Shared/CentralDeMidia/movimentos.log')
REVISAO_EVENTO_URL = CFG.get('revisao_evento_url', '')
REVISAO_EVENTO_TOKEN = CFG.get('revisao_evento_token', '')
VIDEO = ('.mp4', '.mov', '.m4v', '.webm', '.mkv')
IMAGEM = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.tif', '.tiff', '.bmp')
LEVE = ['-c:v', 'libx264', '-preset', 'slow', '-crf', '26', '-profile:v', 'high', '-pix_fmt', 'yuv420p',
        '-c:a', 'aac', '-b:a', '96k', '-ac', '2', '-movflags', '+faststart']
ESCALA = "scale='if(gt(iw,ih),-2,720)':'if(gt(iw,ih),720,-2)'"
DIAS_PECAS, DIAS_ULTIMA = 7, 30
PREVIA = re.compile(r'-(previa|quadros)\b', re.I)


class Erro(Exception):
    pass


def hoje():
    return datetime.date.today().isoformat()


def eh_video(n):
    return n.lower().endswith(VIDEO)


def eh_imagem(n):
    return n.lower().endswith(IMAGEM)


def slug(s):
    import unicodedata
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:60] or 'peca'


def tamanho(p):
    if os.path.isdir(p):
        return sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(p) for f in fs
                   if not os.path.islink(os.path.join(d, f)))
    return os.path.getsize(p) if os.path.exists(p) else 0


def mb(n):
    return f'{n / 1e6:,.0f} MB'.replace(',', '.')


def ffmpeg(*a):
    r = subprocess.run(['/usr/bin/ffmpeg', '-nostdin', '-v', 'error', '-y', *a], capture_output=True, text=True)
    if r.returncode:
        raise Erro(f'ffmpeg: {r.stderr.strip()[-300:]}')


def duracao(p):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def copia_leve(origem, destino):
    """720p H.264 (toca em qualquer aparelho); grava em .tmp e só troca se a duração bater."""
    tmp = destino + '.tmp.mp4'
    try:
        ffmpeg('-i', origem, '-map', '0:v:0', '-map', '0:a:0?', '-vf', f'{ESCALA},format=yuv420p', *LEVE, tmp)
        if abs(duracao(tmp) - duracao(origem)) > 1:
            raise Erro(f'cópia leve com duração diferente: {origem}')
        os.replace(tmp, destino)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def igual_a(lista, arq):
    """Arquivo da lista com o mesmo conteúdo, ou None."""
    n = os.path.getsize(arq)
    return next((x for x in lista if os.path.getsize(x) == n and filecmp.cmp(x, arq, shallow=False)), None)


def igual_em(pasta, arq):
    return igual_a(midias(pasta), arq)


def mesmo_conjunto(ultimas, arqs):
    return bool(arqs) and len(arqs) == len(ultimas) and all(igual_a(ultimas, a) for a in arqs)


# ---------- projetos ----------

def ler(pasta):
    f = os.path.join(pasta, 'projeto.json')
    if not os.path.exists(f):
        raise Erro(f'{pasta} não é um projeto (falta projeto.json); crie com `centraldemidia novo`.')
    return json.load(open(f))


def gravar(pasta, d):
    f = os.path.join(pasta, 'projeto.json')
    open(f + '.tmp', 'w').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
    os.replace(f + '.tmp', f)


def midias(pasta):
    if not os.path.isdir(pasta):
        return []
    return sorted(os.path.join(pasta, n) for n in os.listdir(pasta)
                  if (eh_video(n) or eh_imagem(n)) and '.tmp.' not in n)


def num_versao(p):
    m = re.search(r'-v(\d+)(?=[-.])', os.path.basename(p))
    return int(m.group(1)) if m else 0


def arq_revisao(ref):
    if ref.startswith('imagem:'):
        return os.path.join(REVISAO_IMG, ref[7:], 'revisao.json')
    return os.path.join(REVISAO, ref, 'revisao.json')


def revisoes(d):
    out = []
    for ref in d.get('revisoes') or []:
        try:
            r = json.load(open(arq_revisao(ref)))
            out.append({'id': ref, 'status': r.get('status'), 'aprovada_em': (r.get('aprovada_em') or '')[:10]})
        except (OSError, ValueError):
            out.append({'id': ref, 'status': 'sumiu', 'aprovada_em': ''})
    return out


def projeto(pasta):
    d = ler(pasta)
    vs = sorted((v for v in midias(os.path.join(pasta, 'versoes')) if not PREVIA.search(os.path.basename(v))),
                key=lambda v: (num_versao(v), v))
    fin = midias(os.path.join(pasta, 'final'))
    rv = revisoes(d)
    aprov = d.get('aprovado_em') or (max(r['aprovada_em'] for r in rv) if rv and all(r['status'] == 'aprovada' for r in rv) else '')
    if aprov and fin:
        st = 'aprovado'
    elif any(r['status'] == 'aberta' for r in rv):
        st = 'em revisão'
    else:
        st = 'em produção'
    previas = [os.path.join(dp, f) for dp, _, fs in os.walk(pasta) for f in fs
               if PREVIA.search(f) and not dp.startswith(os.path.join(pasta, 'final'))]
    ultima = num_versao(vs[-1]) if vs else 0
    return dict(pasta=pasta, titulo=d.get('titulo') or os.path.basename(pasta), agente=d.get('agente') or '',
                drive=d.get('drive') or '', aprovado_em=aprov, status=st, finais=fin, versoes=vs,
                ultimas=[v for v in vs if num_versao(v) == ultima], previas=sorted(previas),
                trabalho=d.get('trabalho') or [], revisoes=rv,
                mtime=max([os.path.getmtime(p) for p in fin + vs] or [os.path.getmtime(pasta)]))


def material(pasta):
    """Tudo do projeto fora de versoes/ e final/: material/, arquivos na raiz e subpastas de trabalho antigas."""
    out = []
    for dp, ds, fs in os.walk(pasta):
        if dp == pasta:
            ds[:] = [d for d in ds if d not in ('versoes', 'final') and not d.startswith('.')]
        out += [os.path.join(dp, f) for f in sorted(fs) if eh_video(f) or eh_imagem(f)]
    return out


def varrer():
    projs, avulsos = [], []
    for raiz in RAIZES:
        for dp, ds, fs in os.walk(raiz):
            if 'projeto.json' in fs:
                projs.append(projeto(dp))
                ds[:] = []
                continue
            ds[:] = sorted(x for x in ds if not x.startswith('.'))
            avulsos += [os.path.join(dp, f) for f in sorted(fs) if eh_video(f) or eh_imagem(f)]
    projs.sort(key=lambda p: -p['mtime'])
    return projs, avulsos


def mover(origem, pasta, nome):
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, nome)
    if os.path.exists(destino):
        raise Erro(f'já existe: {destino}')
    shutil.move(origem, destino)
    os.chmod(destino, 0o600)
    print(destino)
    return destino


def criar(p, titulo, agente='', revisoes_=()):
    for s in ('final', 'versoes', 'material'):
        os.makedirs(os.path.join(p, s), exist_ok=True)
    gravar(p, {'titulo': titulo, 'agente': agente, 'revisoes': list(revisoes_), 'drive': '',
               'aprovado_em': '', 'trabalho': [], 'importadas': [], 'criado_em': hoje()})


# ---------- comandos ----------

def c_novo(a):
    p = os.path.abspath(a.pasta)
    if not any(p.startswith(r + '/') for r in RAIZES):
        raise Erro(f'o projeto deve ficar dentro de {" ou ".join(RAIZES)} (ex.: {RAIZES[0]}/AAAA-MM/nome-do-projeto)')
    if os.path.exists(os.path.join(p, 'projeto.json')):
        raise Erro('esse projeto já existe')
    for ref in a.revisao or []:
        checar_revisao(ref)
    criar(p, a.titulo, a.agente or '', a.revisao or [])
    print(p)


def c_versao(a):
    p = os.path.abspath(a.pasta)
    ler(p)
    pasta = os.path.join(p, 'versoes')
    if mesmo_conjunto(projeto(p)['ultimas'], a.arquivo):  # já entrou pelo cartão de revisão
        for arq in a.arquivo:
            os.remove(arq)
        print('esta versão já estava no projeto (veio do cartão de revisão)')
        return
    n = max([num_versao(v) for v in midias(pasta)] or [0]) + 1
    for k, arq in enumerate(a.arquivo, 1):
        ext = os.path.splitext(arq)[1].lower()
        mover(os.path.abspath(arq), pasta, f'{os.path.basename(p)}-v{n:02d}{f"-{k}" if len(a.arquivo) > 1 else ""}{ext}')
    reduzir(p)


def reduzir(p):
    """Vídeos de versões anteriores à última viram 720p; imagens e webm (transparência) ficam."""
    vs = projeto(p)['versoes']
    ultima = num_versao(vs[-1]) if vs else 0
    for v in vs:
        if num_versao(v) >= ultima or not eh_video(v) or '-leve.' in v or v.endswith('.webm'):
            continue
        leve = re.sub(r'\.[^.]+$', '-leve.mp4', v)
        antes = os.path.getsize(v)
        copia_leve(v, leve)
        os.remove(v)
        print(f'versão anterior reduzida: {os.path.basename(leve)} ({mb(antes)} → {mb(os.path.getsize(leve))})')


def c_aprovar(a):
    p = os.path.abspath(a.pasta)
    d = ler(p)
    for arq in a.arquivo:
        igual = igual_em(os.path.join(p, 'final'), arq)
        if igual:
            os.remove(arq)
            print(f'já estava no final: {igual}')
        else:
            mover(os.path.abspath(arq), os.path.join(p, 'final'), os.path.basename(arq))
    d = ler(p)
    d['aprovado_em'] = d.get('aprovado_em') or hoje()
    if a.drive:
        d['drive'] = a.drive
    gravar(p, d)
    if not d['drive']:
        print('falta o link do Drive: `centraldemidia drive PASTA URL` (sem ele nada é limpo)')


def c_drive(a):
    p = os.path.abspath(a.pasta)
    d = ler(p)
    d['drive'] = a.url
    gravar(p, d)


def checar_revisao(ref):
    if not os.path.exists(arq_revisao(ref)):
        raise Erro(f'revisão não encontrada: {ref} (de imagem? use imagem:ID)')


def c_revisao(a):
    p = os.path.abspath(a.pasta)
    checar_revisao(a.id)
    for q in varrer()[0]:
        if a.id in (ler(q['pasta']).get('revisoes') or []) and q['pasta'] != p:
            raise Erro(f'essa revisão já está no projeto {q["pasta"]}; junte as pastas ou peça ao DEV')
    d = ler(p)
    if a.id not in d.setdefault('revisoes', []):
        d['revisoes'].append(a.id)
    gravar(p, d)
    importar()


def c_trabalho(a):
    p, t = os.path.abspath(a.pasta), os.path.realpath(a.caminho)
    d = ler(p)
    seguro(t)
    if t not in d['trabalho']:
        d['trabalho'].append(t)
    gravar(p, d)


def seguro(t):
    partes = t.strip('/').split('/')
    if not t.startswith(BASE + '/') or len(partes) < 6 or t in RAIZES or t.startswith((REVISAO, REVISAO_IMG)):
        raise Erro(f'caminho de trabalho não aceito: {t}')


def c_lista(a):
    projs, avulsos = varrer()
    for p in projs:
        extra = f", aprovado em {p['aprovado_em']}" if p['aprovado_em'] else ''
        print(f"- {p['titulo']} [{p['status']}{extra}] {len(p['finais'])} final, {len(p['versoes'])} arquivos de versão — {p['pasta']}")
    if avulsos:
        print(f'{len(avulsos)} arquivos fora de projeto ({mb(sum(map(tamanho, avulsos)))}).')


# ---------- entrada automática pelos cartões de revisão ----------

def arquivos_da_versao(tipo, rid, v):
    """(origem, sufixo) de cada arquivo da versão. Imagem sem origem usa o original guardado pelo cartão;
    vídeo sem origem fica de fora (o agente já o moveu para o projeto)."""
    origens = v.get('origem') or []
    origens = origens if isinstance(origens, list) else [origens]
    out = []
    for k, o in enumerate(origens, 1):
        if not os.path.isfile(o) and tipo == 'imagem':
            q = (v.get('meta', {}).get('quadros') or [{}] * k)[k - 1]
            o = os.path.join(REVISAO_IMG, rid, f"v{v['n']}", f"{k}{q.get('ext', '')}")
        if os.path.isfile(o):
            out.append((o, f'-{k}' if len(origens) > 1 else ''))
    return out


def trava():
    lk = open(os.path.join(AQUI, '.lock'), 'w')
    fcntl.flock(lk, fcntl.LOCK_EX)
    return lk


def importar():
    with trava():
        _importar()


IGNORADAS = os.path.join(AQUI, 'revisoes-ignoradas.json')  # revisões de projetos apagados não recriam o projeto


def ignoradas():
    try:
        return json.load(open(IGNORADAS))
    except (OSError, ValueError):
        return []


def _importar():
    projs = varrer()[0]
    ign = set(ignoradas())
    ligadas = {ref: p['pasta'] for p in projs for ref in (ler(p['pasta']).get('revisoes') or [])}
    for tipo, raiz in (('video', REVISAO), ('imagem', REVISAO_IMG)):
        if not os.path.isdir(raiz):
            continue
        for rid in sorted(os.listdir(raiz)):
            try:
                r = json.load(open(os.path.join(raiz, rid, 'revisao.json')))
            except (OSError, ValueError):
                continue
            origens = [o for v in r.get('versoes', []) for o in (v.get('origem') if isinstance(v.get('origem'), list) else [v.get('origem') or ''])]
            if IGNORAR and any(o.startswith(IGNORAR) for o in origens):
                continue
            ref = rid if tipo == 'video' else f'imagem:{rid}'
            p = ligadas.get(ref)
            if not p and ref in ign:
                continue
            if not p:
                raiz_arte = RAIZES[1] if len(RAIZES) > 1 and any(o.startswith(RAIZES[1] + '/') for o in origens) else RAIZES[0]
                p = os.path.join(raiz_arte, (r.get('criada') or hoje())[:7], slug(rid))
                if os.path.exists(os.path.join(p, 'projeto.json')):
                    p += '-' + tipo
                if os.path.exists(os.path.join(p, 'projeto.json')):
                    continue
                criar(p, r.get('titulo') or rid, r.get('agente_nome') or '', [ref])
                print(f'projeto criado pela revisão {ref}: {p}')
            d = ler(p)
            feitas = set(d.get('importadas') or [])
            antes = set(feitas)
            if f'{ref}:evento-conclusao' not in feitas and notificar_conclusao_revisao(r, rid, tipo):
                feitas.add(f'{ref}:evento-conclusao')
            pasta = os.path.join(p, 'versoes')
            for v in sorted(r.get('versoes', []), key=lambda v: v['n']):
                marca = f"{ref}:v{v['n']}"
                if marca in feitas:
                    continue
                novos = arquivos_da_versao(tipo, rid, v)
                if mesmo_conjunto(projeto(p)['ultimas'], [o for o, _ in novos]):
                    novos = []  # o agente já guardou esta versão com `centraldemidia versao`
                n = max([num_versao(x) for x in midias(pasta)] or [0]) + 1  # segue a numeração do projeto
                for o, suf in novos:
                    dest = os.path.join(pasta, f"{os.path.basename(p)}-v{n:02d}{suf}{os.path.splitext(o)[1].lower()}")
                    os.makedirs(pasta, exist_ok=True)
                    shutil.copyfile(o, dest)
                    os.chmod(dest, 0o600)
                    print(f'entrou: {dest}')
                feitas.add(marca)
            if r.get('status') == 'aprovada' and f'{ref}:final' not in feitas:
                fpasta = os.path.join(p, 'final')
                for o in projeto(p)['ultimas']:  # o aprovado é o último enviado ao cartão
                    if not igual_em(fpasta, o):
                        os.makedirs(fpasta, exist_ok=True)
                        shutil.copyfile(o, os.path.join(fpasta, re.sub(r'-v\d+', '', os.path.basename(o))))
                        print(f'final: {o}')
                feitas.add(f'{ref}:final')
                d = ler(p)
                d['aprovado_em'] = d.get('aprovado_em') or (r.get('aprovada_em') or hoje())[:10]
            if feitas != antes:
                d['importadas'] = sorted(feitas)
                gravar(p, d)
                if tipo == 'video':
                    reduzir(p)


def notificar_conclusao_revisao(revisao, rid, tipo):
    """Notifica conclusão opcional; nunca inclui mídia, URL ou caminho de arquivo."""
    if not REVISAO_EVENTO_URL:
        return False
    status = revisao.get('status')
    outcomes = {'aprovada': 'approved', 'rejeitada': 'rejected'}
    outcome = outcomes.get(status)
    if not outcome or not re.fullmatch(r'[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}', rid):
        return False
    try:
        event_id = str(uuid.UUID(rid))
    except ValueError:
        return False
    occurred = revisao.get('aprovada_em') or revisao.get('rejeitada_em')
    try:
        parsed = datetime.datetime.fromisoformat(occurred.replace('Z', '+00:00')) if occurred else None
        if not parsed or not parsed.tzinfo:
            return False
        occurred_at = parsed.astimezone(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    except (ValueError, AttributeError):
        return False
    payload = {'version': 1, 'id': event_id, 'type': 'review.completed', 'occurred_at': occurred_at,
               'outcome': outcome, 'source': 'image-review' if tipo == 'imagem' else 'video-review'}
    headers = {'Content-Type': 'application/json', 'Idempotency-Key': event_id}
    if REVISAO_EVENTO_TOKEN:
        headers['Authorization'] = f'Bearer {REVISAO_EVENTO_TOKEN}'
    req = urllib.request.Request(REVISAO_EVENTO_URL, data=json.dumps(payload).encode(), headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            if not 200 <= response.status < 300:
                raise Erro('destino de conclusão de revisão recusou o evento')
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise Erro('não foi possível entregar conclusão de revisão ao destino configurado') from exc
    return True


def plano_limpeza():
    hj = datetime.date.today()
    apagar, avisos, trab = [], [], {}
    for p in varrer()[0]:
        dias = -1
        if p['status'] == 'aprovado' and not p['drive']:
            avisos.append(f"{p['titulo']}: aprovado, mas falta o link do Drive; nada é apagado.")
        elif p['status'] == 'aprovado':
            dias = (hj - datetime.date.fromisoformat(p['aprovado_em'][:10])).days
        for x in p['trabalho']:  # pasta dividida entre projetos só sai quando todos passaram do prazo
            trab.setdefault(x, []).append((p['titulo'], dias >= DIAS_PECAS))
        if dias >= DIAS_PECAS:
            apagar += [(x, p['titulo'], 'prévia') for x in p['previas']]
            apagar += [(x, p['titulo'], 'versão antiga') for x in p['versoes'] if x not in p['ultimas']]
        if dias >= DIAS_ULTIMA:
            apagar += [(x, p['titulo'], 'última versão') for x in p['ultimas']]
    apagar += [(x, ', '.join(t for t, _ in ps), 'trabalho') for x, ps in trab.items()
               if all(ok for _, ok in ps) and os.path.exists(x)]
    return apagar, avisos


def c_limpar(a):
    apagar, avisos = plano_limpeza()
    for w in avisos:
        print('aviso:', w)
    total = 0
    for x, t, motivo in apagar:
        n = tamanho(x)
        total += n
        print(f"{'apagado' if a.aplicar else 'sairia'}: {x} ({t}, {motivo}, {mb(n)})")
        if a.aplicar:
            if motivo == 'trabalho':
                seguro(os.path.realpath(x))
                shutil.rmtree(x) if os.path.isdir(x) else os.remove(x)
            else:
                os.remove(x)
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            with open(LOG, 'a') as f:
                f.write(f'{datetime.datetime.now():%Y-%m-%d %H:%M} {x} ({t}, {motivo}, {mb(n)})\n')
    print(f"total: {mb(total)}" if apagar else 'nada a limpar')




# ---------- página: Caddy /centraldemidia/ → 127.0.0.1:PORTA, aberta no chat pelo cartão (chave no caminho) ----------

FORA_DA_BUSCA = (REVISAO, REVISAO_IMG, f'{BASE}/Shared/Transfers', SITE, *CFG.get('fora_da_busca', []))


def chave():
    f = os.path.join(AQUI, 'chave')
    if not os.path.exists(f):
        import secrets
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.write(fd, secrets.token_urlsafe(24).encode())
        os.close(fd)
    return open(f).read().strip()


def endereco():
    if not URL:
        raise Erro('falta "url" no config.json (o endereço público da página, terminado em /)')
    return f'{URL}{chave()}/'


def c_link(a):
    print(endereco())


def c_cartao(a):
    """Cartão 16:9 para openbot.html_render; o toque abre a Central inteira dentro do próprio cartão."""
    print(carregador(endereco()))


def tam_gb(n):
    return f'{n / 1e9:.1f} GB'.replace('.', ',') if n >= 1e9 else mb(n)


def carregador(base):
    return ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Central de Mídia</title></head>'
            '<body><div id="cm">' + ('<div style="width:100%;max-width:480px;aspect-ratio:16/9;border-radius:14px;background:#0d0f14"></div>'
                                     if base else '<p style="opacity:.7">Carregando a Central de Mídia…</p>') + '</div>'
            f"<script>window.CM={{base:'{base}',embutido:{'true' if base else 'false'}}}</script>"
            f'<script src="{base}app.js"></script></body></html>')


def hid(src):
    st = os.stat(src)
    return hashlib.sha1(f'{os.path.realpath(src)}|{st.st_size}|{int(st.st_mtime)}'.encode()).hexdigest()[:16]


def midia(src, mdir, usados, erros):
    """Cópia leve: vídeo → h.mp4 + capa h.jpg; imagem → h.g.jpg (1600 px) + h.jpg (480 px)."""
    try:
        h, st = hid(src), os.stat(src)
    except OSError:
        return None  # saiu do lugar durante a rodada
    grande = os.path.join(mdir, h + ('.mp4' if eh_video(src) else '.g.jpg'))
    capa = os.path.join(mdir, h + '.jpg')
    usados.update({os.path.basename(grande), os.path.basename(capa)})
    try:
        if not os.path.exists(grande):
            if datetime.datetime.now().timestamp() - st.st_mtime < 120:
                return None
            if src.endswith('-leve.mp4'):
                shutil.copyfile(src, grande)
            elif eh_video(src):
                copia_leve(src, grande)
            else:
                ffmpeg('-i', src, '-vf', "scale='min(1600,iw)':-2", '-frames:v', '1', '-q:v', '3', grande)
        if not os.path.exists(capa):
            if eh_video(src):
                ffmpeg('-ss', str(min(2.0, duracao(grande) / 3)), '-i', grande, '-vf', 'thumbnail=n=60,scale=480:-2',
                       '-frames:v', '1', '-q:v', '4', capa)
            else:
                ffmpeg('-i', grande, '-vf', "scale='min(480,iw)':-2", '-frames:v', '1', '-q:v', '4', capa)
    except (Erro, OSError) as e:
        erros.append(f'{src}: {e}')
        return None
    return h


def c_gerar(a):
    with trava():
        _gerar()


def _gerar():
    """Prepara as cópias leves das peças dos projetos e dos vídeos fora de projeto; a página é montada ao vivo."""
    os.umask(0o027)
    mdir = os.path.join(SITE, chave(), 'm')
    os.makedirs(mdir, exist_ok=True)
    projs, avulsos = varrer()
    usados, erros = set(), []
    for x in [x for p in projs for x in p['finais'] + p['versoes'] + material(p['pasta'])] + avulsos:
        midia(x, mdir, usados, erros)
    for f in os.listdir(mdir):
        if f not in usados:
            os.remove(os.path.join(mdir, f))
    for x in erros:
        print('erro:', x, file=sys.stderr)
    print(f'{len(projs)} projetos, {len(avulsos)} arquivos fora de projeto; {mb(tamanho(mdir))} em cópias leves')


def c_ciclo(a):
    importar()
    a.aplicar = True
    c_limpar(a)
    c_gerar(a)


# ----- estado ao vivo -----

ITENS = {}  # id -> (caminho, tipo: peca|material|solto|escondido)


def nomes_agentes():
    try:
        return json.load(open(os.path.join(AQUI, 'agentes.json')))
    except (OSError, ValueError):
        return {}


def rotulo(caminho, nomes):
    rel = os.path.relpath(os.path.dirname(caminho), BASE)
    m = re.match(r'Agents/(agent-[0-9a-f-]+)(.*)', rel)
    if m:
        return nomes.get(m.group(1), m.group(1)[:14]) + m.group(2)
    return re.sub(r'^Shared/?', '', rel) or 'Shared'


def item(caminho, tipo, mdir, nomes, itens):
    st = os.stat(caminho)
    h = hid(caminho)
    itens[h] = (caminho, tipo)
    leve = os.path.join(mdir, h + ('.mp4' if eh_video(caminho) else '.g.jpg'))
    tem_leve = os.path.exists(leve)
    return {'id': h, 'nome': os.path.basename(caminho), 'tipo': 'video' if eh_video(caminho) else 'imagem',
            'tam': st.st_size, 'data': datetime.date.fromtimestamp(st.st_mtime).isoformat(),
            'pasta': rotulo(caminho, nomes),
            'src': f'm/{os.path.basename(leve)}' if tem_leve else f'o/{h}',
            'capa': f'm/{h}.jpg' if os.path.exists(os.path.join(mdir, h + '.jpg')) else f't/{h}.jpg'}


def escondidos():
    achados = []
    for raiz in (f'{BASE}/Shared', f'{BASE}/Agents'):
        for dp, ds, fs in os.walk(raiz):
            if dp.startswith(FORA_DA_BUSCA) or any(dp == r or dp.startswith(r + '/') for r in RAIZES):
                ds[:] = []
                continue
            ds[:] = [d for d in ds if not d.startswith('.') and d != 'node_modules']
            achados += [os.path.join(dp, f) for f in fs if eh_video(f) and '.tmp.' not in f]
    return achados


def estado():
    global ITENS
    mdir = os.path.join(SITE, chave(), 'm')
    nomes, itens = nomes_agentes(), {}
    projs, avulsos = varrer()

    def lista(caminhos, tipo):
        out = []
        for c in caminhos:
            try:
                out.append(item(c, tipo, mdir, nomes, itens))
            except OSError:
                pass
        return out

    projetos = []
    for p in projs:
        mat = material(p['pasta'])
        projetos.append({'id': os.path.relpath(p['pasta'], BASE), 'titulo': p['titulo'], 'status': p['status'],
                         'agente': p['agente'], 'aprovado_em': p['aprovado_em'], 'drive': p['drive'],
                         'arquivos': lista(p['finais'] + sorted(p['ultimas'], key=lambda v: v.endswith('.webm'))
                                           + [v for v in p['versoes'][::-1] if v not in p['ultimas']], 'peca'),
                         'material': lista(mat, 'material')})
    grupos = {}
    for it in lista(escondidos(), 'escondido'):
        grupos.setdefault(it['pasta'], []).append(it)
    ITENS = itens
    return {'projetos': projetos,
            'soltos': sorted(lista(avulsos, 'solto'), key=lambda i: i['data'], reverse=True),
            'escondidos': sorted(({'pasta': k, 'itens': sorted(v, key=lambda i: -i['tam'])} for k, v in grupos.items()),
                                 key=lambda g: -sum(i['tam'] for i in g['itens']))}


def registrar(arquivo, linha):
    os.makedirs(os.path.dirname(arquivo), exist_ok=True)
    with open(arquivo, 'a') as f:
        f.write(f'{datetime.datetime.now():%Y-%m-%d %H:%M} {linha}\n')


def acao_mover(d):
    caminho, tipo = ITENS.get(d.get('id'), (None, None))
    if tipo not in ('solto', 'escondido') or not os.path.isfile(caminho):
        raise Erro('esse arquivo não pode ser movido (atualize a página)')
    alvo = os.path.join(BASE, d.get('projeto') or '')
    if os.path.realpath(alvo) not in [p['pasta'] for p in varrer()[0]]:
        raise Erro('projeto não encontrado')
    pasta = os.path.join(alvo, 'material')
    os.makedirs(pasta, exist_ok=True)
    base, ext = os.path.splitext(os.path.basename(caminho))
    dest, n = os.path.join(pasta, base + ext), 2
    while os.path.exists(dest):
        dest, n = os.path.join(pasta, f'{base}-{n}{ext}'), n + 1
    shutil.move(caminho, dest)
    registrar(MOVS, f'{caminho} -> {dest} ({DONO}, na Central de Mídia)')
    return {'ok': True, 'destino': os.path.relpath(dest, BASE)}


def acao_apagar(d):
    caminho, tipo = ITENS.get(d.get('id'), (None, None))
    if tipo not in ('solto', 'escondido', 'material') or not os.path.isfile(caminho):
        raise Erro('esse arquivo não pode ser apagado daqui (atualize a página)')
    n = os.path.getsize(caminho)
    os.remove(caminho)
    registrar(LOG, f'{caminho} (apagado por {DONO} na Central de Mídia, {mb(n)})')
    return {'ok': True}


def acao_apagar_lote(d):
    ids = d.get('ids') or []
    if not isinstance(ids, list) or not ids:
        raise Erro('nada para apagar')
    ok, falhas = 0, 0
    for i in ids:
        try:
            acao_apagar({'id': i})
            ok += 1
        except (Erro, OSError):
            falhas += 1
    return {'ok': True, 'msg': f'{ok} arquivos apagados' + (f'; {falhas} não deram (atualize a página).' if falhas else '.')}


def acao_apagar_pasta(d):
    alvo = os.path.realpath(os.path.join(BASE, d.get('projeto') or ''))
    p = next((q for q in varrer()[0] if q['pasta'] == alvo), None)
    if not p:
        raise Erro('projeto não encontrado (atualize a página)')
    if p['status'] == 'em revisão':
        raise Erro('o projeto está em revisão; termine a revisão antes')
    if p['status'] == 'aprovado' and not p['drive']:
        raise Erro('projeto aprovado sem o original no Drive; suba o original antes')
    arqs = []
    for dp, _, fs in os.walk(alvo):
        if dp != alvo and 'projeto.json' in fs:
            raise Erro('a pasta tem outro projeto dentro')
        arqs += [os.path.join(dp, f) for f in fs if f != 'projeto.json']
    n = sum(os.path.getsize(x) for x in arqs)
    refs = ler(alvo).get('revisoes') or []
    if refs:
        open(IGNORADAS + '.tmp', 'w').write(json.dumps(sorted(set(ignoradas()) | set(refs))))
        os.replace(IGNORADAS + '.tmp', IGNORADAS)
    shutil.rmtree(alvo)
    registrar(LOG, f'{alvo}/ (pasta do projeto "{p["titulo"]}" apagada por {DONO} na Central de Mídia, {len(arqs)} arquivos, {mb(n)})')
    return {'ok': True, 'msg': f'Pasta apagada: {p["titulo"]} ({len(arqs)} arquivos, {mb(n)}).'}


# ----- servidor -----

def c_servir(a):
    import mimetypes, threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    k = chave()
    raiz = os.path.join(SITE, k)
    tdir = os.path.join(raiz, 't')
    os.makedirs(tdir, exist_ok=True)
    vagas = threading.Semaphore(2)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass

        def cabecalhos(self, codigo, tipo, tam, extra=()):
            self.send_response(codigo)
            self.send_header('Content-Type', tipo)
            self.send_header('Content-Length', str(tam))
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('X-Robots-Tag', 'noindex')
            for kv in extra:
                self.send_header(*kv)
            self.end_headers()

        def corpo(self, codigo, dados, tipo='application/json; charset=utf-8', cache='no-store'):
            self.cabecalhos(codigo, tipo, len(dados), [('Cache-Control', cache)])
            if self.command != 'HEAD':
                self.wfile.write(dados)

        def json(self, codigo, d):
            self.corpo(codigo, json.dumps(d, ensure_ascii=False).encode())

        def arquivo(self, caminho, cache):
            try:
                f = open(caminho, 'rb')
            except OSError:
                return self.corpo(404, b'')
            with f:
                tam = os.fstat(f.fileno()).st_size
                tipo = mimetypes.guess_type(caminho)[0] or 'application/octet-stream'
                m = re.fullmatch(r'bytes=(\d*)-(\d*)', (self.headers.get('Range') or '').strip())
                ini, fim = 0, tam - 1
                if m and (m.group(1) or m.group(2)):
                    if m.group(1):
                        ini, fim = int(m.group(1)), min(int(m.group(2) or tam - 1), tam - 1)
                    else:
                        ini = max(0, tam - int(m.group(2)))
                    if ini > fim:
                        return self.cabecalhos(416, tipo, 0, [('Content-Range', f'bytes */{tam}')])
                    self.cabecalhos(206, tipo, fim - ini + 1, [('Content-Range', f'bytes {ini}-{fim}/{tam}'),
                                                               ('Accept-Ranges', 'bytes'), ('Cache-Control', cache)])
                else:
                    self.cabecalhos(200, tipo, tam, [('Accept-Ranges', 'bytes'), ('Cache-Control', cache)])
                if self.command == 'HEAD':
                    return
                f.seek(ini)
                falta = fim - ini + 1
                try:
                    while falta > 0:
                        b = f.read(min(1 << 20, falta))
                        if not b:
                            break
                        self.wfile.write(b)
                        falta -= len(b)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        def rota(self):
            partes = self.path.split('?')[0].lstrip('/').split('/', 1)
            if partes[0] != k:
                self.corpo(404, b'')
                return None
            return partes[1] if len(partes) > 1 else ''

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.end_headers()

        def do_GET(self):
            p = self.rota()
            if p is None:
                return
            if p in ('', 'index.html'):
                return self.corpo(200, carregador('').encode(), 'text/html; charset=utf-8')
            if p == 'app.js':
                return self.arquivo(os.path.join(AQUI, 'app.js'), 'no-cache')
            if p == 'api/estado':
                return self.json(200, estado())
            m = re.fullmatch(r'm/([0-9a-f]{16}(?:\.g)?\.(?:mp4|jpg))', p)
            if m:
                return self.arquivo(os.path.join(raiz, 'm', m.group(1)), 'private, max-age=31536000, immutable')
            m = re.fullmatch(r'([ot])/([0-9a-f]{16})(\.jpg)?', p)
            if m:
                if m.group(2) not in ITENS:
                    estado()
                caminho = ITENS.get(m.group(2), (None,))[0]
                if not caminho:
                    return self.corpo(404, b'')
                if m.group(1) == 'o':
                    return self.arquivo(caminho, 'private, max-age=86400')
                capa = os.path.join(tdir, m.group(2) + '.jpg')
                if not os.path.exists(capa):
                    with vagas:
                        try:
                            ffmpeg(*(['-ss', '1'] if eh_video(caminho) else []), '-i', caminho, '-vf', 'scale=320:-2',
                                   '-frames:v', '1', '-q:v', '5', capa)
                        except Erro:
                            if eh_video(caminho):
                                try:
                                    ffmpeg('-i', caminho, '-vf', 'scale=320:-2', '-frames:v', '1', '-q:v', '5', capa)
                                except Erro:
                                    pass
                return self.arquivo(capa, 'private, max-age=31536000, immutable')
            self.corpo(404, b'')

        do_HEAD = do_GET

        def do_POST(self):
            p = self.rota()
            if p is None:
                return
            acoes = {'api/mover': acao_mover, 'api/apagar': acao_apagar, 'api/apagar-lote': acao_apagar_lote, 'api/apagar-pasta': acao_apagar_pasta}
            if p not in acoes:
                return self.corpo(404, b'')
            try:
                d = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length') or 0), 10000)) or b'{}')
                self.json(200, acoes[p](d))
            except (Erro, ValueError, OSError) as e:
                self.json(400, {'erro': str(e)})

    os.umask(0o027)
    ThreadingHTTPServer(('127.0.0.1', PORTA), H).serve_forever()


def main():
    ap = argparse.ArgumentParser(prog='centraldemidia', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('novo'); x.add_argument('pasta'); x.add_argument('--titulo', required=True)
    x.add_argument('--agente'); x.add_argument('--revisao', action='append'); x.set_defaults(f=c_novo)
    x = s.add_parser('versao'); x.add_argument('pasta'); x.add_argument('arquivo', nargs='+'); x.set_defaults(f=c_versao)
    x = s.add_parser('aprovar'); x.add_argument('pasta'); x.add_argument('arquivo', nargs='+'); x.add_argument('--drive')
    x.set_defaults(f=c_aprovar)
    x = s.add_parser('drive'); x.add_argument('pasta'); x.add_argument('url'); x.set_defaults(f=c_drive)
    x = s.add_parser('reduzir'); x.add_argument('pasta'); x.set_defaults(f=lambda a: reduzir(os.path.abspath(a.pasta)))
    x = s.add_parser('revisao'); x.add_argument('pasta'); x.add_argument('id'); x.set_defaults(f=c_revisao)
    x = s.add_parser('trabalho'); x.add_argument('pasta'); x.add_argument('caminho'); x.set_defaults(f=c_trabalho)
    s.add_parser('lista').set_defaults(f=c_lista)
    s.add_parser('importar').set_defaults(f=lambda a: importar())
    s.add_parser('gerar').set_defaults(f=c_gerar)
    x = s.add_parser('limpar'); x.add_argument('--aplicar', action='store_true'); x.set_defaults(f=c_limpar)
    s.add_parser('link').set_defaults(f=c_link)
    s.add_parser('cartao').set_defaults(f=c_cartao)
    s.add_parser('ciclo').set_defaults(f=c_ciclo)
    s.add_parser('servir').set_defaults(f=c_servir)
    a = ap.parse_args()
    try:
        a.f(a)
    except Erro as err:
        sys.exit(f'erro: {err}')


if __name__ == '__main__':
    main()
