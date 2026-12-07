(() => {
  const CFG = window.CM || {};
  const B = CFG.base || '';
  const raiz = document.getElementById('cm');
  const st = { aba: 'video', foto: '', compacto: !!CFG.embutido && innerHeight < 600, dados: null, escondidaAberta: false, gruposAbertos: new Set(), aviso: '' };

  const css = `
  #cm{--fg:var(--foreground,#eee);--mu:var(--muted-foreground,#9a9a9a);--cd:var(--card,#1c1c1c);--bd:var(--border,#333);
      --ok:#3fb950;--no:#ff6b6b;--ac:rgba(255,255,255,.08);--r:var(--radius,10px);
      color:var(--fg);font:14px/1.4 var(--font-sans,-apple-system,system-ui,sans-serif)}
  #cm.solto{background:#111;min-height:100vh;padding:16px}
  #cm h3{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--mu);margin:18px 0 8px}
  #cm .topo{display:flex;gap:10px;align-items:center;justify-content:space-between;color:var(--mu)}
  #cm .g{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
  #cm .c{background:var(--cd);border:1px solid var(--bd);border-radius:var(--r);overflow:hidden}
  #cm video,#cm .im{width:100%;aspect-ratio:16/9;background:#000;display:block;object-fit:contain;border:0}
  #cm .i{padding:8px 10px 10px}#cm .t{font-weight:600;word-break:break-word}
  #cm .m{color:var(--mu);font-size:12px;margin-top:2px;word-break:break-word}
  #cm .b{display:inline-block;font-size:11px;padding:1px 7px;border-radius:99px;margin-right:5px}
  #cm .aprovado{background:#1f4d2b;color:#8fe0a5}#cm .em-revisao{background:#5a4512;color:#f5cf6b}#cm .em-producao{background:#2b3550;color:#a9bdf0}
  #cm a{color:#e8e8ea;text-decoration-color:rgba(255,255,255,.3);text-underline-offset:3px}#cm details{margin-top:6px;font-size:12px}#cm summary{cursor:pointer;color:var(--mu)}
  #cm ul{list-style:none;padding:0;margin:4px 0}#cm li{display:flex;gap:6px;align-items:center;margin:3px 0;flex-wrap:wrap}
  #cm button,#cm select{-webkit-appearance:none;appearance:none;font:inherit;font-size:13px;font-weight:600;color:#e8e8ea;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.1);border-radius:9px;height:34px;padding:0 12px;cursor:pointer;max-width:100%}
  #cm button:active,#cm select:active{background:rgba(255,255,255,.14)}#cm button:disabled{opacity:.45}
  #cm select{font-weight:500;color:#a8a8ad;padding-right:30px;text-overflow:ellipsis;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%23a8a8ad' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 11px center}
  #cm select:valid{color:#e8e8ea}
  #cm .acoes:has(select:valid) [data-mover]{background:#f2f2f4;color:#111;border-color:#f2f2f4}
  #cm button.lnk,#cm li button.lnk{height:auto;background:none;border:0;padding:0;font-size:inherit;font-weight:500;color:#e8e8ea;text-decoration:underline;text-decoration-color:rgba(255,255,255,.3);text-underline-offset:3px;text-align:left}
  #cm button.perigo{background:transparent;border-color:transparent;color:var(--no)}#cm button.perigo:active{background:rgba(255,107,107,.12)}
  #cm button.conf{background:var(--no);border-color:var(--no);color:#fff}
  #cm .acoes{display:flex;gap:6px;align-items:center;margin-top:8px}#cm .acoes select{flex:1;min-width:0}
  #cm li button,#cm li select{height:28px;font-size:12px;padding:0 9px}
  #cm .linha{display:grid;grid-template-columns:88px 1fr;gap:8px;padding:6px 0;border-top:1px solid var(--bd)}
  #cm .linha img{width:88px;height:50px;object-fit:cover;background:#000;border-radius:4px}
  #cm .aviso{margin:8px 0;padding:6px 10px;border-radius:6px;background:var(--ac)}
  #cm .esc{margin-top:22px;border-top:1px dashed var(--bd);padding-top:6px}
  #cm .abas{display:flex;background:rgba(255,255,255,.06);border-radius:10px;padding:3px;margin:12px 0 4px}
  #cm .abas button{flex:1;height:32px;border:0;background:none;color:#a8a8ad}#cm .abas button.on{background:rgba(255,255,255,.14);color:#fff}
  #cm .gp{margin-top:8px;border-top:1px solid var(--bd);padding-top:4px}#cm .gp>summary{padding:8px 0;font-size:13px}
  #cm .gp>.g{margin:4px 0 10px}#cm .g.img{grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
  #cm .g.img .acoes{flex-wrap:wrap}#cm .g.img .acoes select{flex:1 1 100%}#cm .g.img .t{font-size:12px}
  #cm .ft{display:block;width:100%;height:auto;padding:0;border:0;border-radius:0;background:#000}#cm .ft img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block}
  #cm .lb{position:fixed;inset:0;z-index:9;background:rgba(0,0,0,.92);display:grid;place-items:center;padding:12px}#cm .lb img{max-width:100%;max-height:100%;object-fit:contain}
  #cm .mini{display:grid;grid-template-columns:repeat(auto-fill,minmax(72px,1fr));gap:6px;margin:6px 0}
  #cm .mini .ft img{border-radius:6px}#cm .mini .perigo{height:24px;font-size:11px;padding:0;width:100%}
  #cm .topo>span{flex:1;font-weight:600;color:var(--fg)}
  @media (pointer:fine){#cm .topo{padding-right:150px;min-height:44px}}
  #cm .fechar{font-size:16px;padding:4px 11px}
  #cm .atalho{position:relative;display:block;width:100%;max-width:480px;height:auto;aspect-ratio:16/9;padding:0;border:0;border-radius:14px;overflow:hidden;background:#0d0f14;color:#fff;text-align:left;cursor:pointer}
  #cm .atalho .mos{position:absolute;inset:0;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:2px}
  #cm .atalho .mos img{width:100%;height:100%;object-fit:cover;display:block}
  #cm .atalho .grad{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.25),rgba(0,0,0,.8))}
  #cm .atalho .cta{position:absolute;left:50%;top:44%;transform:translate(-50%,-50%);padding:12px 20px;border-radius:999px;background:rgba(255,255,255,.94);color:#111;font-weight:700;font-size:16px;white-space:nowrap;box-shadow:0 6px 24px rgba(0,0,0,.35)}
  #cm .atalho .info{position:absolute;left:14px;right:14px;bottom:10px;display:flex;flex-direction:column}
  #cm .atalho .info b{font-size:16px}#cm .atalho .info small{font-size:12px;opacity:.85}`;

  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const tam = n => n >= 1e9 ? (n / 1e9).toFixed(1).replace('.', ',') + ' GB' : Math.max(1, Math.round(n / 1e6)) + ' MB';
  const data = d => d ? d.slice(8, 10) + '/' + d.slice(5, 7) + '/' + d.slice(0, 4) : '';
  const soma = l => l.reduce((a, i) => a + i.tam, 0);

  function midia(it, cls) {
    if (!it) return '<video></video>';
    if (it.tipo === 'imagem') return `<img class="im ${cls || ''}" loading="lazy" src="${B + it.src}" alt="">`;
    return `<video controls preload="none" playsinline poster="${B + it.capa}" src="${B + it.src}"></video>`;
  }

  function controles(it, comApagar) {
    const opts = st.dados.projetos.map(p => `<option value="${esc(p.id)}">${esc(p.titulo)}</option>`).join('');
    const mover = it.mover === false ? '' :
      `<select required data-sel="${it.id}"><option value="">Mover para…</option>${opts}</select>` +
      `<button data-mover="${it.id}">Mover</button>`;
    return `<div class="acoes">${mover}${comApagar ? `<button class="perigo" data-apagar="${it.id}">Apagar</button>` : ''}</div>`;
  }

  function cartaoProjeto(p) {
    const prin = p.arquivos[0] || p.material.find(a => a.tipo === st.aba) || p.material[0];
    const meta = [p.agente, prin && prin.nome, p.aprovado_em && 'aprovado em ' + data(p.aprovado_em)].filter(Boolean).map(esc).join(' · ');
    const drive = p.drive ? ` · <a href="${esc(p.drive)}" target="_blank" rel="noopener">Original no Drive</a>` : '';
    const outros = p.arquivos.length > 1 ? `<details><summary>Arquivos (${p.arquivos.length})</summary><ul>` +
      p.arquivos.map(a => `<li><button class="lnk" data-ver="${a.id}">${esc(a.nome)}</button></li>`).join('') + '</ul></details>' : '';
    const fotos = p.material.filter(a => a.tipo === 'imagem'), vids = p.material.filter(a => a.tipo !== 'imagem');
    const mat = !p.material.length ? '' : `<details><summary>Material (${p.material.length} · ${tam(soma(p.material))})</summary>` +
      (fotos.length ? `<div class="mini">${fotos.map(a => `<div><button class="ft" data-foto="${a.id}"><img loading="lazy" src="${B + a.capa}" alt=""></button>` +
        `<button class="perigo" data-apagar="${a.id}">Apagar</button></div>`).join('')}</div>` : '') +
      (vids.length ? '<ul>' + vids.map(a => `<li><button class="lnk" data-ver="${a.id}">${esc(a.nome)}</button>` +
        `<button class="perigo" data-apagar="${a.id}">Apagar</button></li>`).join('') + '</ul>' : '') + '</details>';
    const qtd = p.arquivos.length + p.material.length, peso = soma(p.arquivos) + soma(p.material);
    const apagar = p.status === 'em revisão' || (p.status === 'aprovado' && !p.drive) ? '' :
      `<div class="acoes"><button class="perigo" data-apagarpasta="${esc(p.id)}" data-confirma="Confirmar: apagar ${qtd} arquivos (${tam(peso)})">Apagar pasta</button></div>`;
    const sl = p.status.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/\s+/g, '-');
    return `<div class="c" data-proj="${esc(p.id)}"><div data-palco>${midia(prin)}</div><div class="i"><div class="t">${esc(p.titulo)}</div>` +
      `<div class="m"><span class="b ${sl}">${esc(p.status)}</span>${meta}${drive}</div>${outros}${mat}${apagar}</div></div>`;
  }

  function cartaoSolto(it) {
    if (it.tipo === 'imagem')
      return `<div class="c"><button class="ft" data-foto="${it.id}"><img loading="lazy" src="${B + it.capa}" alt=""></button>` +
        `<div class="i"><div class="t">${esc(it.nome)}</div><div class="m">${data(it.data)} · ${tam(it.tam)}</div>${controles(it, true)}</div></div>`;
    return `<div class="c">${midia(it)}<div class="i"><div class="t">${esc(it.nome)}</div>` +
      `<div class="m">${data(it.data)} · ${tam(it.tam)}</div>${controles(it, true)}</div></div>`;
  }

  function soltosPorPasta(itens) {
    const gs = new Map();
    for (const it of itens) { if (!gs.has(it.pasta)) gs.set(it.pasta, []); gs.get(it.pasta).push(it); }
    return [...gs].map(([pasta, l]) => { const k = st.aba + ':' + pasta, ab = st.gruposAbertos.has(k);
      return `<details class="gp" data-grupo="${esc(k)}" ${ab ? 'open' : ''}><summary>${esc(pasta)} (${l.length} · ${tam(soma(l))})</summary>` +
        (ab ? lote(l) + `<div class="g ${st.aba === 'imagem' ? 'img' : ''}">${l.map(cartaoSolto).join('')}</div>` : '') + '</details>'; }).join('');
  }

  function lote(l) {
    return `<div class="acoes"><button class="perigo" data-lote="${l.map(i => i.id).join(',')}" ` +
      `data-confirma="Confirmar: apagar ${l.length} arquivos (${tam(soma(l))})">Apagar os ${l.length} desta pasta</button></div>`;
  }

  function linhaEscondida(it) {
    return `<div class="linha"><img loading="lazy" src="${B + it.capa}" alt=""><div><div class="t">${esc(it.nome)}</div>` +
      `<div class="m">${data(it.data)} · ${tam(it.tam)} · <button class="lnk" data-tocar="${it.id}">assistir</button></div>` +
      `<div data-player="${it.id}"></div>${controles(it, true)}</div></div>`;
  }

  function areaEscondida() {
    const gs = st.dados.escondidos, n = gs.reduce((a, g) => a + g.itens.length, 0);
    const total = gs.reduce((a, g) => a + soma(g.itens), 0);
    let dentro = '';
    if (st.escondidaAberta) {
      dentro = gs.map(g => `<details data-grupo="${esc(g.pasta)}" ${st.gruposAbertos.has(g.pasta) ? 'open' : ''}>` +
        `<summary>${esc(g.pasta)} (${g.itens.length} · ${tam(soma(g.itens))})</summary>` +
        (st.gruposAbertos.has(g.pasta) ? lote(g.itens) + g.itens.map(linhaEscondida).join('') : '') + '</details>').join('');
    }
    return `<details class="esc" data-escondida ${st.escondidaAberta ? 'open' : ''}><summary>Área escondida: vídeos soltos no servidor (${n} · ${tam(total)})</summary>${dentro}</details>`;
  }

  function atalho(d) {
    const capas = d.projetos.map(p => p.arquivos[0]).filter(Boolean).slice(0, 4)
      .map(a => `<img alt="" src="${B + (a.capa || a.src)}">`).join('');
    const rev = d.projetos.filter(p => p.status === 'em revisão').length;
    const nv = d.soltos.filter(i => i.tipo === 'video').length;
    const info = `${d.projetos.length} projetos` + (rev ? ` (${rev} em revisão)` : '') + ` · ${nv} vídeos e ${d.soltos.length - nv} imagens fora de projeto`;
    return `<style>${css}</style><button class="atalho" data-abrir><span class="mos">${capas}</span><span class="grad"></span>` +
      `<span class="cta">Acessar Central de Mídia</span><span class="info"><b>Central de Mídia</b><small>${esc(info)}</small></span></button>`;
  }

  function desenhar() {
    const d = st.dados;
    if (st.compacto) { raiz.innerHTML = atalho(d); return; }
    const tem = (p, k) => p.arquivos.concat(p.material).some(a => a.tipo === k);
    const projs = d.projetos.filter(p => tem(p, st.aba)), sol = d.soltos.filter(i => i.tipo === st.aba);
    const aba = (k, nome) => `<button class="${st.aba === k ? 'on' : ''}" data-aba="${k}">${nome}</button>`;
    const foto = st.foto && achar(st.foto);
    raiz.innerHTML = `<style>${css}</style>` +
      `<div class="topo">${CFG.embutido ? '<button class="fechar" data-fechar aria-label="Fechar">✕</button>' : ''}<span>Central de Mídia</span><button data-atualizar>Atualizar</button></div>` +
      `<div class="abas">${aba('video', 'Vídeos')}${aba('imagem', 'Imagens')}</div>` +
      (st.aviso ? `<div class="aviso">${esc(st.aviso)}</div>` : '') +
      (projs.length ? `<h3>Projetos (${projs.length})</h3><div class="g">${projs.map(cartaoProjeto).join('')}</div>` : '') +
      (sol.length ? `<h3>Fora de projeto (${sol.length})</h3>${soltosPorPasta(sol)}` : '') +
      (!projs.length && !sol.length ? '<p class="m">Nada aqui ainda.</p>' : '') +
      (st.aba === 'video' ? areaEscondida() : '') +
      (foto ? `<div class="lb" data-fecharfoto><img src="${B + foto.src}" alt=""></div>` : '');
  }

  function achar(id) {
    const d = st.dados;
    for (const p of d.projetos) for (const a of p.arquivos.concat(p.material)) if (a.id === id) return a;
    for (const a of d.soltos) if (a.id === id) return a;
    for (const g of d.escondidos) for (const a of g.itens) if (a.id === id) return a;
  }

  async function carregar() {
    const r = await fetch(B + 'api/estado', { cache: 'no-store' });
    st.dados = await r.json();
    desenhar();
  }

  async function acao(nome, corpo) {
    const r = await fetch(B + 'api/' + nome, { method: 'POST', body: JSON.stringify(corpo) });
    const j = await r.json().catch(() => ({ erro: 'resposta inválida' }));
    st.aviso = j.erro ? 'Não deu: ' + j.erro : (j.msg || (nome === 'mover' ? 'Movido para ' + j.destino : 'Apagado.'));
    await carregar();
  }

  raiz.addEventListener('click', ev => {
    if (ev.target.closest('[data-fecharfoto]')) { st.foto = ''; desenhar(); return; }
    const el = ev.target.closest('button,summary');
    if (!el) return;
    const ds = el.dataset;
    if (ds.aba) { st.aba = ds.aba; st.aviso = ''; desenhar(); }
    else if (ds.foto) { st.foto = ds.foto; desenhar(); }
    else if ('abrir' in ds) { st.compacto = false; desenhar(); raiz.scrollIntoView({ block: 'start' }); }
    else if ('fechar' in ds) { st.compacto = true; desenhar(); }
    else if ('atualizar' in ds) { st.aviso = ''; carregar(); }
    else if (ds.ver) {
      const palco = el.closest('[data-proj]').querySelector('[data-palco]');
      palco.innerHTML = midia(achar(ds.ver));
      const v = palco.querySelector('video'); if (v) v.play().catch(() => {});
    } else if (ds.tocar) {
      const box = raiz.querySelector(`[data-player="${ds.tocar}"]`), it = achar(ds.tocar);
      box.innerHTML = box.innerHTML ? '' : `<video controls autoplay playsinline src="${B}o/${it.id}"></video>`;
    } else if (ds.mover) {
      const sel = raiz.querySelector(`[data-sel="${ds.mover}"]`);
      if (!sel.value) { sel.focus(); return; }
      el.disabled = true; acao('mover', { id: ds.mover, projeto: sel.value });
    } else if (ds.confirma) {
      if (!el.classList.contains('conf')) {
        const antes = el.textContent;
        el.classList.add('conf'); el.textContent = ds.confirma;
        setTimeout(() => { el.classList.remove('conf'); el.textContent = antes; }, 5000);
        return;
      }
      el.disabled = true;
      if (ds.apagarpasta) acao('apagar-pasta', { projeto: ds.apagarpasta });
      else acao('apagar-lote', { ids: ds.lote.split(',') });
    } else if (ds.apagar) {
      if (!el.classList.contains('conf')) {
        el.classList.add('conf'); el.textContent = 'Confirmar: apagar';
        setTimeout(() => { el.classList.remove('conf'); el.textContent = 'Apagar'; }, 5000);
        return;
      }
      el.disabled = true; acao('apagar', { id: ds.apagar });
    }
  });

  raiz.addEventListener('toggle', ev => {
    const d = ev.target;
    if ('escondida' in d.dataset) {
      if (st.escondidaAberta !== d.open) { st.escondidaAberta = d.open; desenhar(); }
    } else if (d.dataset.grupo !== undefined) {
      const g = d.dataset.grupo, antes = st.gruposAbertos.has(g);
      d.open ? st.gruposAbertos.add(g) : st.gruposAbertos.delete(g);
      if (antes !== d.open) desenhar();
    }
  }, true);

  if (!CFG.embutido) raiz.classList.add('solto');
  carregar().catch(() => { raiz.innerHTML = '<p>Não consegui falar com a Central de Mídia. Tente de novo em instantes.</p>'; });
})();
