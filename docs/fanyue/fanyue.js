/* 一孔录 · 同一份静态章页。先让站内脚本绑定原节点，再按屏宽排版。 */
(() => {
  'use strict';
  const d = document, $ = (s, root = d) => root.querySelector(s);
  const body = d.body, path = location.pathname;
  const home = body.matches('.pg-home.kjsy') && $('#kjshu');
  if (!home && !body.matches('.pg-chapter')) return;
  // 与两份 CSS 使用同一分界，横屏侧栏也适用于横放的小手机。
  const small = matchMedia('(max-width:1100px), (max-width:1400px) and (pointer:coarse)');
  const landscape = matchMedia('(orientation:landscape)');
  const glyphs = {
    prev:'M15 4l-8 8 8 8', next:'M9 4l8 8-8 8', down:'M5 9l7 7 7-7',
    arrow:'M2 12h19m-7-7 7 7-7 7', search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6',
    play:'M7 4l12 8-12 8Z', list:'M3 5h.5M3 12h.5M3 19h.5M7 5h14M7 12h14M7 19h14',
    speaker:'M2 9h4l5-5v16l-5-5H2zM15 8q4 4 0 8M18 5q7 7 0 14',
    mark:'M5 3h14v19l-7-5-7 5z', note:'M3 3h18v18H3zM7 8h10M7 12h10M7 16h6',
    expand:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6', close:'M5 5l14 14M19 5 5 19',
    copy:'M10 10h11v11H10zM6 15H3V3h12v3'
  };
  function icon(name) {
    const svg = d.createElementNS('http://www.w3.org/2000/svg','svg');
    const p = d.createElementNS(svg.namespaceURI,'path');
    svg.setAttribute('viewBox','0 0 24 24');
    svg.setAttribute('class','fy-icon');
    svg.setAttribute('aria-hidden','true');
    p.setAttribute('d',glyphs[name]);
    svg.append(p);
    return svg;
  }
  const read = /^\/lunyu\/xue-er\/(?:[1-9]|1[0-6])\.html$/.test(path);
  // 受控导航中，SW 可能先于 defer 收到 SVG 图片请求。只阻止已暂存且
  // 页面中没有其他使用者的图片。原页大图和引文弹层均直接放行。
  const parked = new Map();
  const all = (s, base = d) => Array.from(base.querySelectorAll(s));
  if (read && navigator.serviceWorker) {
    navigator.serviceWorker.addEventListener('message', e => {
      if (e.data?.type !== 'fy-image' || !e.ports[0]) return;
      const url = e.data.url;
      const deferred = Array.from(parked.values()).includes(url);
      const visible = !deferred || Array.from(d.querySelectorAll('image[href], img[src]')).some(img =>
        (img.src || img.getAttribute('href')) === url);
      e.ports[0].postMessage(visible);
    });
  }
  function create(tag, cls = '', label = '') {
    const el = d.createElement(tag);
    el.className = cls;
    if (label) el.textContent = label;
    if (tag === 'button') el.type = 'button';
    return el;
  }
  function link(label, url) {
    const el = create('a', '', label);
    el.href = url;
    return el;
  }
  function get(key) {
    try { return JSON.parse(localStorage.getItem(key)) || {}; } catch { return {}; }
  }
  function put(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); return true; } catch { return false; }
  }
  function valid(p) { return typeof p === 'string' && /^\/(?!\/)[\w/-]+\.html$/.test(p); }
  function resume() {
    const last = get('yk_fy');
    const old = Object.values(get('yk_xd').b || {}).map(x => x?.cur || x?.last)
      .filter(x => valid(x?.p)).sort((a,b) => b.ts - a.ts)[0];
    if (valid(last.last) && (!old || last.at >= old.ts)) return last.last;
    return old?.p || '/lunyu/xue-er/1.html';
  }
  function prime() {
    const sw = navigator.serviceWorker;
    if (!sw || sw.controller) return;
    const urls = Array.from(d.querySelectorAll('link[rel=stylesheet],script[src],link[rel=manifest]'),
      n => n.src || n.href).filter(s => new URL(s).origin === location.origin);
    sw.ready.then(reg => reg.active?.postMessage({type:'fy-prime',urls})).catch(() => {});
  }

  let stop;
  function mount() {
    const desk = !small.matches;
    const undo = [];
    stop = () => { while (undo.length) undo.pop()(); stop = null; };
    function on(el, event, fn, options) {
      el.addEventListener(event,fn,options);
      undo.push(() => el.removeEventListener(event,fn,options));
    }
    function move(el, to) {
      if (!el) return;
      const slot = d.createComment('fy');
      el.before(slot);
      to.append(el);
      undo.push(() => slot.replaceWith(el));
    }
    function attr(el, name, value) {
      const before = el.getAttribute(name);
      if (value == null) el.removeAttribute(name); else el.setAttribute(name, value);
      undo.push(() => before == null ? el.removeAttribute(name) : el.setAttribute(name, before));
    }
    function add(el, parent = body) {
      parent.append(el);
      undo.push(() => el.remove());
      return el;
    }
    body.classList.add('fy');
    body.classList.toggle('fy-desk',desk);
    body.classList.toggle('fy-home',!!home);
    undo.push(() => body.classList.remove('fy','fy-home','fy-read','fy-desk','fy-side','fy-quiet','fy-drawn','fy-high'));
    const player = $('.ykdb');
    if (player && window.ResizeObserver) {
      const ro = new ResizeObserver(() => {
        if (player.offsetHeight) body.style.setProperty('--fy-player',player.offsetHeight+'px');
      });
      ro.observe(player);
      undo.push(() => { ro.disconnect(); body.style.removeProperty('--fy-player'); });
    }
    const top = $('.top .wrap'), more = $('.top nav .more div');
    if (more && !desk && !home) d.querySelectorAll('.top nav > a:not(.nvss)').forEach(a => move(a,more));
    const login = home ? '/zhanghao/' : '/zhanghao/?r=' + encodeURIComponent(path);
    const account = add(link('登录',login), top);
    account.className = 'fy-login';
    const me = add(create('dialog','fy-me'));
    me.setAttribute('aria-label','我的');
    const close = create('button','','关闭'), status = link('登录',login);
    const marks = create('div','fy-marks');
    me.append(close,create('h2','','我的'),status,link('全部批注','/zhanghao/#zhanghao'));
    if ($('#pizhu')) me.append(link('本章批注','#pizhu'));
    me.append(create('h3','','本机书签'),marks);
    close.onclick = () => me.close();
    me.onclick = e => { if (e.target.closest('a')) me.close(); };
    function bookmarks() {
      const data = get('yk_fy_marks');
      marks.replaceChildren();
      if (!home) {
        const toggle = create('button','',data[path] ? '移除本章书签' : '收藏本章');
        toggle.onclick = () => {
          if (data[path]) delete data[path]; else data[path] = d.title;
          if (put('yk_fy_marks',data)) bookmarks();
          else toggle.textContent = '未能保存书签';
        };
        marks.append(toggle);
      }
      const keys = Object.keys(data).filter(valid);
      if (!keys.length) marks.append(create('p','','暂无书签'));
      keys.reverse().forEach(k => marks.append(link(String(data[k]),k)));
    }
    function session() {
      fetch('/api/zh/me',{credentials:'same-origin',cache:'no-store'})
        .then(r => r.json()).then(j => {
          for (const a of [account,status]) {
            a.textContent = j.ok ? '已登录' : '登录';
            a.href = j.ok ? '/zhanghao/' : login;
          }
        }).catch(() => { account.textContent = status.textContent = '账号'; });
    }
    const nav = add(create('nav','fy-nav'));
    nav.setAttribute('aria-label','主菜单');
    const keep = link('接着读',resume()), mine = create('button','','我的');
    nav.append(link('书架','/shumu/'),link('检索','/search.html'),keep,mine);
    const paths = ['M3 3h5v18H3z M8 6h5v15H8z M14 5l4-1 4 16-4 1z',
      'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6',
      'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5Q17 3 12 6v14',
      'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M4 21a8 7 0 0 1 16 0'];
    Array.from(nav.children).forEach((a,i) => {
      const svg = d.createElementNS('http://www.w3.org/2000/svg','svg');
      const p = d.createElementNS(svg.namespaceURI,'path');
      svg.setAttribute('viewBox','0 0 24 24');
      svg.setAttribute('aria-hidden','true');
      svg.setAttribute('class','fy-icon');
      p.setAttribute('d',paths[i]);
      svg.append(p);
      a.prepend(svg);
    });
    if (home) nav.firstChild.setAttribute('aria-current','page');
    mine.onclick = () => { bookmarks(); me.showModal(); };
    on(window,'pageshow',e => { if (e.persisted) { session(); keep.href = resume(); } });
    if (home) lobby();
    else if (read && $('main.chapter > article') && $('.yypane .yyp') && $('.zjdata')) reader();
    session();
    prime();

    function lobby() {
      const shell = add(create('main','fy-lobby'));
      home.before(shell);
      const first = create('section','fy-resume'), today = create('section','fy-lesson');
      const shelf = create('section','fy-shelf'), sample = create('details','fy-fold');
      const moreTools = create('details','fy-fold');
      shell.append(first,today,shelf,sample,moreTools);
      sample.append(create('summary','','开卷试读'));
      moreTools.append(create('summary','','更多工具与站点信息'));
      const tools = create('div','fy-tools');
      moreTools.append(tools);
      const search = $('.top nav .nvss'), menu = $('.top nav'), form = $('#kj .kjqm');
      move(search,top);
      const glyph = add(icon('search'),search);
      attr(search,'aria-label','检索');
      glyph.setAttribute('aria-hidden','true');
      move(form,top);
      move(menu,tools);
      move(home,sample);
      move($('#kj'),sample);
      for (const s of ['.kjhero','#kjriver','.kjbelow','.follow','footer']) move($('body > '+s),moreTools);
      on(window,'hashchange',reveal);
      function reveal() {
        const el = d.getElementById(location.hash.slice(1));
        const fold = el?.closest('.fy-fold');
        if (fold) fold.open = true;
      }
      reveal();

      // 首次使用开卷原有的预载图。只有进度与图属同一章时才使用记录中的图。
      const data = JSON.parse($('#kjd').textContent).d;
      const books = all('a[data-i]',home);
      const updateReading = desk ? desktopShelf() : null;
      function progress() {
        const recent = updateReading?.();
        const url = desk ? recent?.p || data.u : resume();
        const saved = get('yk_fy'), current = saved.last === url ? saved : {};
        const record = Object.values(get('yk_xd').b || {}).flatMap(b => [b?.cur,b?.last]).find(r => r?.p === url);
        const book = books.find(a => url.startsWith(a.pathname));
        const initial = data.u === url;
        const original = initial ? data.s : '';
        const edition = original.match(/（《([^》]+)》本）/)?.[1];
        const title = current.book || original.match(/《([^》]+)》/)?.[1] || (book && $('b',book).textContent);
        const page = current.page || original.match(/第\s*(\d+)\s*页/)?.[1];
        const chapter = current.title || recent?.title || record?.no || (initial ? data.r.replace(/^.+ 1\.1 · (.+)$/,'$1第一章') : record?.ti || url);
        const info = create('div'), go = link('接着读',url);
        go.append(icon('arrow'));
        info.append(create('small','',current.edition || (edition ? edition+'本' : '接着读')),
          create('h1','',title || record?.ti || '继续阅读'),
          create('p','',[chapter,page && '第 '+page+' 页'].filter(Boolean).join(' · ')), go);
        first.replaceChildren(info);
        const src = /^https:\/\/img\.yikonglu\.com\/yuanye\/[\w.-]+(?:\?v=[\da-f]+)?$/.test(current.image)
          ? current.image : initial ? data.g : '';
        if (src) {
          const preview = link('',url), img = create('img');
          img.alt = [title,chapter].join(' ');
          img.loading = 'lazy';
          img.src = src;
          preview.append(img);
          first.append(preview);
        } else if (book) first.append(cover(book));
      }
      progress();
      on(window,'pageshow',e => { if (e.persisted) progress(); });

      // kj.js 仍负责 #kjtd 的链接和章号；从同一份年历取其摘句，不拼造日课正文。
      const daily = $('#kjtd'), heading = create('div','fy-row'), date = create('time');
      const line = create('div','fy-verse'), excerpt = link('',daily.href), play = create('button');
      const status = create('span','fy-audio-status');
      status.setAttribute('role','status');
      heading.append(create('h2','','今日一课'),date);
      line.append(excerpt,play);
      today.append(heading,line);
      move(daily,today);
      today.append(status);
      const now = new Date(Date.now()+28800000), month = now.getUTCMonth()+1, day = now.getUTCDate();
      date.dateTime = now.toISOString().slice(0,10);
      date.append(create('b','',String(month)),' 月 ',create('b','',String(day)),' 日');
      excerpt.textContent = '查看年历';
      play.hidden = true;
      function playing(active) {
        play.setAttribute('aria-label',active ? '暂停朗读' : '朗读今日首章');
        play.setAttribute('aria-pressed',String(active));
        play.replaceChildren(active ? 'Ⅱ' : icon('play'));
      }
      playing(false);
      fetch('/data/nianli-zh-Hans.json',{cache:'force-cache'}).then(r => r.json()).then(rows => {
        const lesson = rows[month+'-'+day];
        if (!lesson?.[3] || !valid(lesson[2]) || !today.isConnected) return;
        excerpt.href = lesson[2];
        excerpt.textContent = lesson[3];
        excerpt.classList.toggle('fy-long',lesson[3].length > 18);
        play.hidden = false;
      }).catch(() => {});
      // 按需从当日章页读取已有朗读地址，template 保持惰性，避免解析时拉取原页。
      let audio;
      play.onclick = async () => {
        if (audio && !audio.paused) { audio.pause(); return; }
        status.textContent = '';
        play.disabled = true;
        try {
          if (!audio) {
            const response = await fetch(excerpt.href);
            if (!response.ok) throw Error();
            const template = create('template');
            template.innerHTML = await response.text();
            const src = $('.ldbtn[data-src]',template.content)?.dataset.src;
            if (!src || !today.isConnected) throw Error();
            audio = new Audio(src);
            audio.onplaying = () => playing(true);
            audio.onpause = audio.onended = () => playing(false);
          }
          await audio.play();
        } catch {
          playing(false);
          status.textContent = '暂时无法朗读';
        } finally { play.disabled = false; }
      };
      on(window,'pagehide',() => audio?.pause());
      on($('#kjplay'),'click',() => audio?.pause(),true);
      undo.push(() => audio?.pause());

      function cover(a) {
        const dest = link('',a.href);
        dest.className = 'fy-cover';
        dest.append(create('b','',$('b',a).textContent),create('small','',$('small',a).textContent));
        return dest;
      }
      // 桌面保留开卷试读的书目和事件委托，另外从原链接取出表格各列。
      function desktopShelf() {
        const bar = create('div','fy-index-head'), heading = create('h2','','书目');
        const table = create('table','fy-index'), head = create('thead'), rows = create('tbody');
        const columns = create('tr');
        heading.id = 'fy-index-title';
        table.setAttribute('aria-labelledby',heading.id);
        bar.append(heading);
        move($('.kjsj',home),bar);
        for (const title of ['书名','章数','底本','在读入口']) {
          const th = create('th','',title);
          th.scope = 'col';
          columns.append(th);
        }
        head.append(columns);
        table.append(head,rows);
        shelf.append(bar,table);
        shell.prepend(shelf);
        const entries = books.map(a => {
          const tr = create('tr'), name = create('th'), count = create('td','',$('small',a).textContent);
          const edition = create('td'), readCell = create('td'), go = link('开始读',a.href);
          const label = $('b',a).textContent;
          name.scope = 'row';
          name.append(link(label,a.href));
          readCell.append(go);
          tr.append(name,count,edition,readCell);
          rows.append(tr);
          return {a,label,edition,go};
        });

        // 版本参数来自本页开卷配置。底本数据不可用时，书名与在读链接照常可用。
        const url = JSON.parse($('#kjd').textContent).j;
        if (url) fetch(url).then(r => r.ok ? r.json() : null).then(data => {
          if (!table.isConnected || !Array.isArray(data)) return;
          for (const {a,edition} of entries) {
            const source = data.find(item => item?.i === a.dataset.i)?.s;
            if (typeof source !== 'string') continue;
            const comma = source.lastIndexOf('，');
            edition.textContent = comma < 0 ? source : source.slice(0,comma);
          }
        }).catch(() => {});

        const talk = create('section','fy-bulletin'), corrections = create('section','fy-bulletin');
        sample.before(talk,corrections);
        talk.setAttribute('aria-label','最近公开讲读');
        corrections.setAttribute('aria-label','勘误');
        move($('.kjjr a:not(#kjtd):not(#kjxd):not(.kjrc)',sample),talk);
        move($('.kwline',sample),corrections);

        // xudu.js 按路径首段存书名键，例如 /tongjian/ 的书目编号却是 zizhi。
        // 同时支持 /mengzi/12.15.html 和 /sunzi/01-01/，不把默认试读当作进度。
        return function updateReading() {
          const fy = get('yk_fy'), xd = get('yk_xd').b || {};
          let newest;
          for (const {a,label,go} of entries) {
            const root = a.pathname;
            const belongs = p => typeof p === 'string' && p.startsWith(root) && p !== root &&
              /^\/(?:[\w-]+\/)+(?:[\w-]+(?:\.[\w-]+)*\.html)?$/.test(p);
            const book = xd[root.split('/')[1]] || xd[a.dataset.i];
            let record = [book?.cur,book?.last].find(r => belongs(r?.p));
            if (belongs(fy.last) && (!record || Number(fy.at) >= (Number(record.ts) || 0))) {
              const title = fy.title || (record?.p === fy.last && (record.no || record.ti || record.c));
              record = {p:fy.last,no:title,ts:fy.at};
            }
            const position = record && (record.no || record.c || record.ti ||
              record.p.slice(root.length).replace(/(?:\.html|\/)$/,'').split('/').pop());
            go.textContent = position || '开始读';
            go.href = record ? record.p : a.href;
            go.setAttribute('aria-label',label+' · '+go.textContent);
            if (record && (!newest || Number(record.ts) > (Number(newest.ts) || 0))) {
              newest = {p:record.p,title:position,ts:record.ts};
            }
          }
          return newest;
        };
      }
      if (desk) return;
      const row = create('div','fy-row'), list = create('div','fy-covers');
      const allBooks = link('全部',$('.kjsj',home).href);
      allBooks.append(icon('next'));
      row.append(create('h2','','书架'),allBooks);
      list.append(...books.map(cover));
      shelf.append(row,list);
    }
    function reader() {
      const side=()=>desk || landscape.matches;
      const main = $('main.chapter'), article = $('article',main);
      const figure = $('figure.yuanwen'), quote = $('blockquote',figure);
      const sentences = all('.ju[data-n]',quote);
      const data = JSON.parse($('.zjdata',figure).textContent);
      const raw = all('.yypane > .yyp',figure);
      const original = Array.from(article.children);
      const hit = $('main .hit,main .hitx'), search = new URLSearchParams(location.search);
      const nextLink = $('.pncard.next'), cite = $('.citeit.yy');
      const entries = all('.cites tbody tr').filter(row => $('a.pg',row));
      const box = add(create('div','fy-book'),main);
      main.prepend(box);
      const track = create('div','fy-track');
      track.setAttribute('aria-label','底本原页');
      track.setAttribute('role','region');
      box.append(track);
      body.classList.add('fy-read');
      const tool = (label,cls,fn,title) => {
        const b = create('button',cls,label);
        if (title) b.setAttribute('aria-label',title);
        b.onclick = fn;
        return b;
      };
      const watch = (el,fn,options) => {
        const obs = new MutationObserver(fn);
        obs.observe(el,options);
        undo.push(() => obs.disconnect());
      };
      let index = 0, chosen = 0, tab = 1, full = false, state = 'closed';
      let magnified = false, dx = 0, dy = 0, lastWidth = 0;
      const restore = tool('显示工具','fy-back',() => quiet(false));
      const reset = tool('整页','fy-reset',() => zoom(false),'恢复整页');
      box.append(restore,reset);

      // 页内沿用同一组 SVG、句框和朗读时间轴生成的逐字框。
      // 同页下章起笔列左缘，来自该章第一条 rect.hl。整列留给本章及注文。
      const following = {3:[15,544],5:[16,46],6:[17,528],8:[18,32],9:[19,908],
        11:[20,407],12:[21,562],13:[21,77],14:[22,651],15:[23,545]};
      const chapter = Number(path.match(/(\d+)\.html$/)[1]);
      function shade(sheet,w,page,i,right) {
        const start = following[chapter];
        const left = i === raw.length-1 && start?.[0] === page ? start[1]-20 : 0;
        for (const [side,amount] of [['left',left],['right',i === 0 ? w-right-20 : 0]]) {
          if (amount <= 0) continue;
          const veil = create('i','fy-shade');
          veil.setAttribute('aria-hidden','true');
          veil.style[side] = '0';
          veil.style.width = 100*amount/w+'%';
          sheet.append(veil);
        }
      }
      const pages = raw.map((a,i) => {
        const leaf = create('div','fy-leaf'), paper = create('div','fy-paper');
        const svg = $('svg',a), img = $('image',svg);
        const view = svg.getAttribute('viewBox'), [,,w,h] = view.split(/\s+/).map(Number);
        const page = Number(a.dataset.p.slice(1)), frames = all('rect.hl[data-s]',svg);
        const parts = new Map();
        track.append(leaf);
        leaf.append(paper);
        paper.style.setProperty('--ratio',String(w/h));
        move(a,paper);
        attr(a,'tabindex','-1');
        attr(a,'draggable','false');
        attr(svg,'style',svg.getAttribute('style') || '');
        shade(paper,w,page,i,Math.max(...frames.map(r=>r.x.baseVal.value+r.width.baseVal.value)));
        for (const r of frames) {
          const n = Number(r.dataset.s), more = parts.has(n);
          const btn = create('button','fy-target');
          btn.dataset.s = n;
          btn.setAttribute('aria-label','第 '+n+' 句，查看白话和注');
          if (more) { btn.tabIndex = -1; btn.setAttribute('aria-hidden','true'); }
          else parts.set(n,btn);
          const v = k => Number(r.getAttribute(k));
          Object.assign(btn.style,{left:v('x')/w*100+'%',top:v('y')/h*100+'%',
            width:v('width')/w*100+'%',height:v('height')/h*100+'%'});
          paper.append(btn);
          attr(r,'class',r.getAttribute('class'));
        }
        // 旧站朗读会推近 viewBox。保持页幅，只接收原时间轴的逐字标记。
        watch(svg,() => {
          if (svg.getAttribute('viewBox') !== view) svg.setAttribute('viewBox',view);
        },{attributes:true,attributeFilter:['viewBox']});
        undo.push(() => svg.setAttribute('viewBox',view));
        return {a,svg,img,leaf,paper,page,frames,parts,w,h};
      });
      const end = create('div','fy-leaf fy-end');
      track.append(end);
      if (nextLink) move(nextLink,end);
      else move($('#nextread'),end);

      const book = $('svg',raw[0]).getAttribute('aria-label').match(/《([^》]+)》([^第]+)/);
      const bookName = book?.[1] || $('.qian').textContent, edition=book?.[2].trim() || '';
      const cn = '一二三四五六七八九十';
      const ordinal = (chapter>10 ? '十' : '')+cn[(chapter-1)%10];
      const title = $('.crumb a:last-child').textContent.split('第')[0]+'第'+ordinal+'章';
      const source = $('.yyf code',cite)?.textContent || cite.dataset.cp;
      const volume = source.match(/卷[一二三四五六七八九十]+/)?.[0] || '';
      const where = source.match(/卷[^[]+?(?=\[|$)/)?.[0] || '';
      const section = $('.no').textContent, canonical=quote.dataset.url;
      const pageTitle=[volume,title].filter(Boolean).join(' · ');
      function pict(name,label,fn,cls='') {
        const b=tool('',cls,fn,label);
        b.append(icon(name));
        b.title=label;
        return b;
      }
      const header=add(create('div','fy-reader-head'),main);
      const back=link('','/');
      back.setAttribute('aria-label','返回书架');
      back.append(icon('prev'));
      const caption=create('div','fy-title');
      caption.append(create('b','',bookName),create('small','',pageTitle));
      const mark=pict('mark','本章书签',()=>mine.click(),'fy-mark');
      const refreshMark=()=>mark.setAttribute('aria-pressed',String(!!get('yk_fy_marks')[path]));
      refreshMark();
      on(me,'close',refreshMark);
      const menu=()=>{ open(4); reveal(contents); };
      const hide=()=>{ if (magnified) zoom(false); quiet(true); };
      header.append(back,pict('list','目录',menu,'fy-menu'),caption,mark,pict('expand','全屏',hide,'fy-expand'));
      const controls=add(create('div','fy-pages'),main);
      const before=pict('prev','上一页',()=>turn(index-1),'fy-prev');
      const detail=tool('','fy-detail',()=>picker.showModal(),'选择原页');
      const after=pict('next','下一页',()=>turn(index+1),'fy-next');
      const picker=add(create('dialog','fy-me fy-picker'));
      picker.setAttribute('aria-label','选择原页');
      picker.append(tool('关闭','',()=>picker.close()),create('h2','','原页'));
      pages.forEach((p,i)=>picker.append(tool('第 '+p.page+' 页','',()=>{picker.close();turn(i);})));
      if (nextLink) picker.append(link('下一章',nextLink.href));
      picker.append(tool('目录','',()=>{picker.close();menu();}));
      const promptLine=create('div','fy-prompt','轻点原句，查看释读');
      controls.append(promptLine,before,detail,after);
      const audio=$('.dztools .ldbtn:not(.kjslow)',figure);
      const playButtons=[];
      function playButton() {
        const b=pict('speaker','朗读',()=>audio?.click(),'fy-play');
        b.append('朗读');
        b.disabled=!audio;
        playButtons.push(b);
        return b;
      }
      function syncPlay() {
        const active=audio?.getAttribute('aria-pressed')==='true';
        playButtons.forEach(b=>{
          b.lastChild.data=active?'暂停':'朗读';
          b.setAttribute('aria-pressed',String(active));
          b.setAttribute('aria-label',b.lastChild.data);
        });
      }
      const dock=add(create('nav','fy-nav fy-read-nav'));
      dock.setAttribute('aria-label','阅读工具');
      const readMenu=pict('list','目录',menu), explain=pict('note','释读',()=>open(1)), expand=pict('expand','全屏',hide);
      readMenu.append('目录'); explain.append('释读'); expand.append('全屏');
      dock.append(readMenu,playButton(),explain,expand);

      // 移动原 article 内的节点。手机按栏切换，横屏和查证台共用一份连续的正文。
      const grip=add(tool('','fy-grip',()=>resizeDrawer(state==='high'?'low':'high'),'拉高或降低抽屉'),article);
      const meta=add(create('div','fy-meta'),article);
      const current=create('span');
      const dismiss=pict('close','关闭抽屉',()=>close(),'fy-close');
      const scope=tool('全章','fy-scope',()=>{full=!full;render();});
      meta.append(current,playButton(),scope,dismiss);
      const bar=add(create('div','fy-tabs'),article);
      const tabs=['录文与读音','白话','注家','引用','更多'];
      const options=add(create('div','fy-tools'),article);
      const panes=tabs.map((name,i)=>{
        const p=add(create('section','fy-panel'),article);
        p.id='fy-panel-'+i;
        p.setAttribute('aria-label',name);
        const btn=tool(name,'',()=>open(i));
        btn.setAttribute('aria-controls',p.id);
        bar.append(btn);
        return p;
      });
      const previous=pict('prev','上一句',()=>choose(chosen-1,tab));
      previous.append('上一句');
      const sentenceNo=create('span','fy-counter');
      sentenceNo.setAttribute('aria-live','polite');
      const followingBtn=pict('next','下一句',()=>choose(chosen+1,tab));
      followingBtn.prepend('下一句');
      options.append(previous,sentenceNo,followingBtn);
      const intro=add(tool('点原页上的句子看白话与注','fy-guide',()=>open(1)),article);
      const hint=create('output','fy-pron');
      const translation=create('p','fy-single');
      const notes=create('div','fy-quotes');
      const chapterNotes=create('div','fy-all');
      const specials=create('details','fy-related');
      const citeInfo=create('div','fy-cite');
      const contents=$('main.chapter > aside');
      function heading(text,sub) {
        const h=create('h2','fy-label',text);
        if (sub) h.append(create('small','',sub));
        return h;
      }
      const record=heading(desk?'全文录文':'录文与读音','text');
      record.append(playButton());
      if (audio) watch(audio,syncPlay,{attributes:true,attributeFilter:['aria-pressed']});
      syncPlay();
      panes[0].append(record);
      move(figure,panes[0]);
      panes[0].append(hint);
      const pronunciations=add(create('div','fy-sounds'),article);
      panes[0].after(pronunciations);
      const sounds=create('div');
      pronunciations.append(heading('读音','readings'),sounds);
      const readings=JSON.parse(quote.dataset.reads || '[]');
      sounds.textContent=readings.map(([word,,py])=>word+' '+py).join('、');
      const moreSounds=tool('逐句拼音','fy-source',()=>locate($('#zhuyin')));
      sounds.append(moreSounds);
      panes[1].append(heading('白话','vernacular'),translation);
      move($('.sec-白',article),panes[1]);
      panes[2].append(heading('注家','commentary'),notes,chapterNotes);
      for (const el of all('.deep .sec-注,.deep .sec-说,.deep .zhuben,.deep .cites',article)) {
        if (!chapterNotes.contains(el)) move(el,chapterNotes);
      }
      const credit=tool('复制出处','fy-copy',()=>copy('source'));
      const result=create('output','fy-result');
      const sourceText=create('p','fy-source-text');
      const sourceLink=link('','');
      sourceLink.target='_blank';
      sourceLink.rel='noopener';
      sourceText.append(sourceLink);
      citeInfo.append(sourceText,credit,tool('复制当前句与出处','fy-copy',()=>copy('sentence')),
        tool('复制全章录文与出处','fy-copy',()=>copy('chapter')),tool('复制本页链接','fy-copy',()=>copy('url')),result);
      const formats=create('details','fy-formats');
      formats.append(create('summary','','其他引用格式'));
      panes[3].append(heading('出处与复制'),citeInfo,formats);
      move(cite,formats);
      const extras=create('details','fy-extras');
      extras.append(create('summary','','更多 · 目录与批注'));
      panes[4].append(extras);
      if (!desk) move($('.top'),extras);
      move(contents,extras);
      extras.append(specials);
      move($('.chhead'),extras);
      for (const el of original) {
        if (el.parentNode===article && !el.matches('script,style,template,#zipop,#ywk,#zjcard')) move(el,extras);
      }
      for (const s of ['body > .follow','body > footer']) move($(s),extras);
      for (const s of ['#zipop','#ywk']) move($(s),body);
      const tabletTitle=add(create('div','fy-chapter-title'),article);
      tabletTitle.append(create('strong','',title),create('small','',[edition,volume].filter(Boolean).join(' · ')));
      const duplicate=tool('复制出处','fy-tablet-copy',()=>copy('source'));
      duplicate.prepend(icon('copy'));
      controls.append(duplicate);
      const viewOriginal=tool('原页大图','fy-original',()=>{
        const p=pages[index] || pages[pages.length-1];
        wake(p.img);
        const a=all('figcaption a.pg',figure).find(a=>a.href===p.a.href);
        (a || p.a).click();
      });
      const fullNotes=create('details','fy-library');
      fullNotes.append(create('summary','','全章注家与查证'));
      panes[2].append(fullNotes);
      fullNotes.append(chapterNotes);
      const toMore=tool('更多 · 目录与批注','fy-source',menu);
      const readingTools=create('details','fy-reading-tools');
      readingTools.append(create('summary','','读音工具与原页'));
      figure.append(readingTools);
      undo.push(()=>readingTools.remove());
      move($('.dztools',figure),readingTools);
      move($('figcaption',figure),readingTools);
      // 保留原查证区入口，全部逐句注家均可直接展开。
      const allNotes=create('details','fy-sources');
      allNotes.append(create('summary','','逐句注家引文'));
      fullNotes.prepend(allNotes);
      const library=create('div','fy-library-links');
      library.append(toMore,viewOriginal);
      panes[2].append(library);

      // 章页没有十本书的数字。仅查证台读取同站首页的书目，模板里的图和脚本不执行。
      const addresses=create('div','fy-addresses'), imageName=create('span'), focusLabel=create('span','fy-active');
      const originalLink=link('原图直链','');
      originalLink.target='_blank';
      originalLink.rel='noopener';
      if (desk) {
        const logo=add(create('span','fy-badge','查证台'),top);
        $('.brand',top).after(logo);
        const form=add(create('form','fy-search'),top), input=create('input');
        form.action='/search.html';
        form.setAttribute('role','search');
        input.name='q';
        input.setAttribute('aria-label','检索');
        input.placeholder='经文 / 字词 / 章号';
        input.value=search.get('k') || '';
        const submit=create('button','','检索');
        submit.type='submit';
        form.append(input,submit);
        const shelf=add(create('div','fy-books'),top);
        fetch('/',{cache:'force-cache'}).then(r=>r.text()).then(s=>{
          if (!shelf.isConnected) return;
          const template=create('template');
          template.innerHTML=s;
          for (const a of all('#kjshu a[data-i]',template.content).slice(0,6)) {
            const url=a.getAttribute('href');
            if (!/^\/(?!\/)/.test(url)) continue;
            const b=link('',url);
            b.append(create('b','',$('b',a).textContent),create('span','',$('small',a).textContent));
            if (path.startsWith(url)) b.setAttribute('aria-current','true');
            shelf.append(b);
          }
        }).catch(()=>{});
        for (const a of all('nav > a:not(.nvbk):not([href="/kaifang.html"])',top)) move(a,more);
        const group=add(create('div','fy-work-title'),article);
        group.append(create('b','','引文核对 · '+section+' · '+title),create('span','',where));
        add(addresses,article);
        controls.prepend(imageName,focusLabel,originalLink);
      }
      const machine=add(create('script'),main);
      machine.type='application/json';
      machine.id='fy-coordinates';
      const images=pages.map(p=>({src:p.a.href,page:p.page,width:p.w,height:p.h}));
      const lines=sentences.map(s=>({
        id:s.id,n:Number(s.dataset.n),text:s.textContent,
        boxes:pages.flatMap(p=>p.frames.filter(r=>r.dataset.s===s.dataset.n).map(r=>({
          page:p.page,bbox:['x','y','width','height'].map(k=>Number(r.getAttribute(k)))
        })))
      }));
      function describe() {
        const p=pages[index] || pages[pages.length-1];
        machine.textContent=JSON.stringify({url:canonical,source,images,sentences:lines,
          active_page:p.page,active_sentence:state==='closed'||!pages[index]?null:chosen});
        if (desk) {
          addresses.replaceChildren(link('URL: '+canonical,canonical),link('IMG: '+p.a.href,p.a.href));
          imageName.textContent='原页大图 · '+p.a.dataset.p+'.jpg（'+p.w+' × '+p.h+' px）';
          focusLabel.textContent=pages[index]?'当前朱框 · 第 '+chosen+' 句':'下一章';
          originalLink.href=p.a.href;
        }
      }
      const longSource=()=>$('.yyf code',cite)?.textContent || source;
      async function copy(type) {
        const text=type==='sentence'?lines[chosen-1].text:type==='chapter'?lines.map(x=>x.text).join(''):'';
        const value=type==='url'?canonical:(text?text+'\n':'')+longSource();
        try {
          await navigator.clipboard.writeText(value);
          result.textContent='已复制';
          if (side() && !desk) {
            duplicate.lastChild.data='已复制';
            setTimeout(()=>{duplicate.lastChild.data='复制出处';},1500);
          }
        } catch { window.prompt('请复制',value); }
      }
      function reveal(el) {
        if (!el) return;
        for (let node=el; node && node!==article; node=node.parentElement) {
          if (node.tagName==='DETAILS') node.open=true;
        }
        el.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'});
      }

      const normalized = x => String(x || '').replace(/转述|[\s\p{P}\p{S}]/gu,'');
      function score(a,b) {
        a=normalized(a); b=normalized(b);
        if (!a || !b) return 0;
        if (a===b) return 10000;
        if (a.includes(b)||b.includes(a)) return 100+Math.min(a.length,b.length);
        let i=0;
        while (i<a.length && a[i]===b[i]) i++;
        return i>=5 ? i : 0;
      }
      const items = item => [...(item?.zhu || []),...(item?.jj || [])];
      function findRow(line) {
        let best=0, row;
        for (const tr of entries) {
          const value=score(tr.cells[0].textContent,line);
          if (value>best) { best=value; row=tr; }
        }
        return row;
      }
      function renderNotes(item,container=notes) {
        container.replaceChildren();
        if (!items(item).length) container.append(create('p','note','本句未收注家原话，可查看全章。'));
        for (const [line,source,extra] of items(item)) {
          const p = create('p','',line);
          if (source) p.append(create('small','',source));
          if (extra) p.append(create('small','',extra));
          const row = findRow(line);
          const number = source?.match(/第\s*(\d+)\s*页/)?.[1];
          const a = row ? $('a.pg',row) : all('a.pg',article).find(el=>Number(el.href.match(/p(\d+)\.jpg/)?.[1])===Number(number));
          if (a) p.append(tool(a.dataset.k?'看原行':'看原页','fy-source',()=>a.click()));
          container.append(p);
        }
      }

      on(allNotes,'toggle',()=>{
        if (!allNotes.open || allNotes.childElementCount>1) return;
        data.forEach((item,i)=>{
          const group=create('div');
          renderNotes(item,group);
          allNotes.append(tool('第 '+(i+1)+' 句','fy-source',()=>choose(i+1,2)),group);
        });
      });
      function render() {
        const item=data[chosen-1], parallel=side();
        article.dataset.level=state;
        article.dataset.tab=String(tab);
        article.classList.toggle('fy-single-mode',!full && !parallel);
        body.classList.toggle('fy-drawn',!parallel && (state==='high'||state==='low'));
        body.classList.toggle('fy-high',state==='high');
        if (!parallel && tab===4) all('img',panes[4]).forEach(wake);
        if (!parallel && tab===4) extras.open=true;
        if (!parallel) fullNotes.open=full && tab===2;
        if (!parallel && tab===0) readingTools.open=true;
        for (let i=0;i<panes.length;i++) {
          const preview=i===0 && tab!==0 && tab!==4 && !full && state!=='intro';
          panes[i].hidden=!parallel && i!==tab && !preview;
          bar.children[i].setAttribute('aria-pressed',String(i===tab));
        }
        panes[tab].scrollTop=0;
        hint.textContent='';
        result.textContent='';
        previous.disabled=chosen<=1;
        followingBtn.disabled=chosen>=sentences.length;
        sentenceNo.textContent=chosen+'  /  '+sentences.length;
        current.textContent='第 '+chosen+' 句';
        scope.textContent=full?'本句':'全章';
        scope.hidden=tab>2;
        sentences.forEach((s,i)=>s.classList.toggle('fy-line',i+1===chosen));
        translation.textContent=item?.bh || '';
        if (parallel || (tab===2 && !full)) renderNotes(item);
        sourceLink.textContent=longSource();
        sourceLink.href=canonical;
        if (parallel || tab===4) {
          specials.replaceChildren(create('summary','','本句的一孔读法与互见'));
          if (item?.yk) specials.append(create('p','',item.yk));
          for (const [text,source] of item?.hj || []) {
            const p=create('p','',text);
            if (source) p.append(create('small','',source));
            specials.append(p);
          }
          specials.hidden=specials.childElementCount<2;
        }
        for (const page of pages) {
          for (const r of page.frames) r.classList.toggle('fy-focus',Number(r.dataset.s)===chosen && state!=='closed' && !!pages[index]);
          for (const [n,b] of page.parts) b.setAttribute('aria-pressed',String(n===chosen && state!=='closed'));
        }
        describe();
      }

      undo.push(()=>{
        sentences.forEach(s=>s.classList.remove('fy-line'));
        article.classList.remove('fy-single-mode');
        if (!article.className) article.removeAttribute('class');
        delete article.dataset.level;
        delete article.dataset.tab;
      });
      // 录文首次打开即标拼音，用户切换后交还站内三态按钮。
      const zy=$('.zybtn',figure);
      if (zy && zy.getAttribute('aria-pressed')==='false') {
        figure.classList.add('fy-pinyin');
        on(zy,'click',()=>figure.classList.remove('fy-pinyin'));
        undo.push(()=>figure.classList.remove('fy-pinyin'));
      }
      function quiet(value) {
        body.classList.toggle('fy-quiet',value);
        restore.hidden=!value;
        if (lastWidth && track.clientWidth!==lastWidth) {
          lastWidth=track.clientWidth;
          track.scrollLeft=index*lastWidth;
        }
      }
      function resizeDrawer(level) {
        state=side()?'side':level;
        render();
      }
      function open(i) {
        intro.hidden=true;
        if (!pages[index] && i!==4) turn(pages.length-1);
        zoom(false);
        quiet(false);
        tab=i;
        resizeDrawer(state==='high'?'high':'low');
        if (side() && pages[index] && i!==4) reveal(sentences[chosen-1]);
      }
      function close() {
        $('#zipop:not([hidden]) .zx')?.click();
        intro.hidden=true;
        if (side()) { full=true; tab=0; }
        resizeDrawer('closed');
      }
      function choose(n,t=1,preferred=index,whole=false) {
        if (!sentences[n-1]) return;
        const p=pages[preferred]?.parts.has(n) ? preferred : pages.findIndex(o=>o.parts.has(n));
        if (p<0) return;
        turn(p);
        chosen=n;
        full=whole;
        open(t);
      }
      function park(img,attrName) {
        const url=img.getAttribute(attrName);
        if (url) {
          parked.set(img,url);
          img.removeAttribute(attrName);
        }
      }
      function wake(img) {
        const url=parked.get(img);
        if (!url) return;
        parked.delete(img);
        img.setAttribute(img.localName==='image'?'href':'src',url);
      }
      undo.push(()=>Array.from(parked.keys()).forEach(wake));
      for (const el of all('img[loading=lazy][src*="https://img.yikonglu.com/yuanye/"]',article)) park(el,'src');
      on(d,'click',e=>{
        const a=e.target.closest?.('a.pg:not([data-k])');
        if (!a) return;
        const p=pages.find(o=>o.a.href.split('?')[0]===a.href.split('?')[0]);
        if (p) wake(p.img);
      },true);

      function remember() {
        const storage=get('yk_fy');
        const saved=storage.v===2 ? storage.pages : {};
        const real=Math.min(index,pages.length-1);
        put('yk_fy',{v:2,last:path,at:Date.now(),title,edition,book:bookName,
          image:pages[real].a.href,page:pages[real].page,pages:{...saved,[path]:real}});
        keep.href=path;
      }
      function turn(i,scroll=true,fromSwipe=false) {
        i=Math.max(0,Math.min(pages.length,i));
        const changed=i!==index;
        if (changed) { zoom(false); intro.hidden=true; }
        index=i;
        const p=pages[i];
        if (p) {
          wake(p.img);
          if (!p.parts.has(chosen)) chosen=p.parts.keys().next().value;
        }
        before.disabled=!i;
        after.disabled=!p;
        after.setAttribute('aria-label',i===pages.length-1?'下一章入口':'下一页');
        detail.replaceChildren(create('span','',p?'第 '+p.page+' 页':'返回原页'),icon('down'));
        if (pages.length>1 && p) detail.append(create('small','',(i+1)+' / '+pages.length));
        if (!p) quiet(false);
        for (const [k,v] of pages.entries()) v.leaf.inert=k!==index;
        end.inert=!!p;
        if (p) end.setAttribute('aria-hidden','true'); else end.removeAttribute('aria-hidden');
        if (scroll) track.scrollLeft=i*track.clientWidth;
        if (changed) {
          if (!p || state==='intro' || (fromSwipe && state==='high')) close();
          else render();
        }
        remember();
      }
      on(track,'scroll',()=>{
        if (!track.clientWidth || magnified || track.clientWidth!==lastWidth) return;
        const i=Math.round(track.scrollLeft/track.clientWidth);
        if (i!==index && i>=0 && i<=pages.length) turn(i,false,true);
      },{passive:true});

      // 双击在原位放大。浏览器仍负责双指缩放，放大时不允许轨道滚动。
      function pan() {
        const paper=pages[index]?.paper;
        if (!paper) return;
        const xLimit=Math.max(0,(paper.offsetWidth*2.6-track.clientWidth)/2);
        const yLimit=Math.max(0,(paper.offsetHeight*2.6-track.clientHeight)/2);
        dx=Math.min(xLimit,Math.max(-xLimit,dx));
        dy=Math.min(yLimit,Math.max(-yLimit,dy));
        paper.style.transform=magnified?'translate('+dx+'px,'+dy+'px) scale(2.6)':'';
      }
      function zoom(value,x,y) {
        magnified=!!value && !!pages[index];
        box.classList.toggle('fy-zoom',magnified);
        reset.hidden=!magnified;
        dx=dy=0;
        if (magnified) {
          if (!side()) close();
          const r=pages[index].paper.getBoundingClientRect();
          dx=(r.left+r.width/2-x)*2.6;
          dy=(r.top+r.height/2-y)*2.6;
        }
        pan();
      }
      let drag, moved=false, tap=0, timer, tx,ty;
      on(box,'pointerdown',e=>{
        moved=false;
        if (!magnified || e.target.closest('.fy-reset,.fy-back') || !e.isPrimary) return;
        drag=[e.clientX,e.clientY,dx,dy];
        box.setPointerCapture(e.pointerId);
      });
      on(box,'pointermove',e=>{
        if (!drag || !magnified || !e.isPrimary) return;
        const x=e.clientX-drag[0],y=e.clientY-drag[1];
        if (Math.hypot(x,y)>5) moved=true;
        if (moved) {dx=drag[2]+x;dy=drag[3]+y;pan();}
      });
      on(box,'pointerup',()=>{drag=null;});
      on(box,'pointercancel',()=>{drag=null;tap=0;});
      function touchSentence(e) {
        const t=e.target.closest('[data-s]');
        if (t) return Number(t.dataset.s);
        // 边缘的透明手势区仍允许点中首末栏。
        if (e.target.closest('.fy-edge') && pages[index]) {
          const hit=all('.fy-target',pages[index].paper).find(b=>{
            const r=b.getBoundingClientRect();
            return e.clientX>=r.left && e.clientX<=r.right && e.clientY>=r.top && e.clientY<=r.bottom;
          });
          if (hit) return Number(hit.dataset.s);
        }
        return 0;
      }
      function tapPage(e) {
        if (e.target.closest('.fy-reset,.fy-back,.fy-end')) return;
        e.preventDefault();
        e.stopPropagation();
        if (moved) {moved=false;return;}
        const x=e.clientX,y=e.clientY,now=performance.now();
        const n=touchSentence(e);
        const which=pages.findIndex(p=>p.leaf.contains(e.target));
        if (e.detail && tap && now-tap<300 && Math.hypot(x-tx,y-ty)<32) {
          clearTimeout(timer);
          tap=0;
          zoom(!magnified,x,y);
          return;
        }
        function act() {
          if (magnified) zoom(false);
          else if (n) choose(n,1,which<0?index:which);
          else if (!side() && state!=='closed') close();
          else quiet(!body.classList.contains('fy-quiet'));
        }
        if (!e.detail) {act();return;}
        clearTimeout(timer);
        tx=x;ty=y;tap=now;
        timer=setTimeout(act,310);
      }
      undo.push(()=>clearTimeout(timer));
      on(box,'click',tapPage,true);
      on(box,'dblclick',e=>{e.preventDefault();e.stopPropagation();});
      for (const side of ['left','right']) {
        const edge=create('div','fy-edge fy-'+side);
        edge.setAttribute('aria-hidden','true');
        box.append(edge);
      }
      // 抽屉：按钮或拖动把手改变高度。下拉收起不拦截内容本身的纵滚。
      let startY,gripMoved=false;
      on(grip,'pointerdown',e=>{
        startY=e.clientY;
        gripMoved=false;
        grip.setPointerCapture(e.pointerId);
      });
      on(grip,'pointerup',e=>{
        if (startY==null) return;
        const delta=e.clientY-startY;
        startY=null;
        if (Math.abs(delta)<22) return;
        gripMoved=true;
        if (delta<0) resizeDrawer('high');
        else if (state==='high' && delta<innerHeight*.3) resizeDrawer('low');
        else close();
      });
      on(grip,'click',e=>{if(gripMoved && e.detail){e.stopImmediatePropagation();gripMoved=false;}},true);
      on(grip,'pointercancel',()=>{startY=null;});

      on(translation,'click',()=>{if(state==='intro') open(1);});

      // 保留原站 document 捕获阶段的 .nz 字注和 blockquote 的 copy。
      function readText(e) {
        const line=e.target.closest('.ju');
        if (!line || (e.type==='keydown' && e.key!=='Enter')) return;
        e.stopImmediatePropagation();
        if (String(getSelection()).trim()) return;
        const ch=e.target.closest('[data-py]');
        if (ch && line.classList.contains('fy-line') && !desk) {
          hint.textContent=[ch.textContent,ch.dataset.py,ch.dataset.bp].filter(Boolean).join('　');
          return;
        }
        choose(+line.dataset.n,0,index,full);
        if (ch) hint.textContent=[ch.textContent,ch.dataset.py,ch.dataset.bp].filter(Boolean).join('　');
      }
      on(quote,'click',readText,true);
      on(quote,'keydown',readText,true);
      on(window,'selectionchange',e=>{
        if (quote.contains(getSelection()?.anchorNode)) {
          clearTimeout(window._zjt);
          e.stopPropagation();
        }
      },true);
      on(window,'keydown',e=>{
        if (e.defaultPrevented || e.altKey || e.metaKey || e.ctrlKey || e.isComposing) return;
        if (e.target.isContentEditable || e.target.closest?.('input,textarea,select,[role=slider]')) return;
        const modal=$('dialog[open],#zipop:not([hidden]),#ywk:not([hidden]),#yylb:not([hidden]),.top details[open],[role=dialog]:not([hidden]):not(.a2hs)');
        if (modal) {
          if (e.key==='ArrowLeft'||e.key==='ArrowRight') e.stopPropagation();
          return;
        }
        if (e.key==='Escape') {
          if (magnified) zoom(false);
          else if (body.classList.contains('fy-quiet')) quiet(false);
          else close();
        }
        if (e.key==='ArrowLeft'||e.key==='ArrowRight') {
          e.preventDefault();
          if (!magnified) turn(index+(e.key==='ArrowRight'?1:-1));
        }
      },true);
      // 原站逐字 paint 在 .zcb 上更新 now。只跟随真实字框所在页。
      for (const [i,p] of pages.entries()) {
        watch(p.svg,records=>{
          if (records.some(r=>r.target.matches('.zcb.now')) && index!==i) turn(i);
        },{subtree:true,attributes:true,attributeFilter:['class']});
      }
      function destination() {
        if (location.hash) {
          try { return d.getElementById(decodeURIComponent(location.hash.slice(1))); } catch { return null; }
        }
        if (search.get('k')) return hit || (search.get('w')==='x'?$('.cites'):quote);
        return null;
      }
      function matchSentence(el) {
        if (el.closest('.ju')) return +el.closest('.ju').dataset.n;
        if (el.matches('.yi')) return +el.previousElementSibling?.dataset.n || 1;
        const line=el.closest('.zyju');
        if (line) return all('.zyju',article).indexOf(line)+1;
        const row=el.closest('tr'), key=search.get('k');
        let best=0, n=0;
        data.forEach((item,i)=>{
          const words = row ? items(item).map(x=>x[0]) : [item.bh,sentences[i].textContent,item.yk];
          for (const word of words) {
            const value=score(key,word)+(row ? score(row.cells[0]?.textContent,word) : 0);
            if (value>best) { best=value; n=i+1; }
          }
        });
        return n || 1;
      }
      function locate(el) {
        if (!el) return;
        if (end.contains(el)) {turn(pages.length);return;}
        const t=panes.findIndex(p=>p.contains(el));
        if (t<0) return;
        const n=matchSentence(el);
        const img=$('a.pg',el.closest('tr') || el);
        const preferred=img?pages.findIndex(p=>p.a.href.split('?')[0]===img.href.split('?')[0]):-1;
        choose(n,t,preferred,!el.closest('.ju'));
        reveal(el);
      }
      const target=destination(), saved=get('yk_fy');
      const savedIndex=saved.v===2 ? saved.pages?.[path] : 0;
      const guide=!desk && !location.hash && !search.has('k') && get('yk_fy_intro')!==1;
      const initial=target ? matchSentence(target) : 1;
      const start=target || guide ? pages.findIndex(p=>p.parts.has(initial)) : savedIndex;
      index=Number.isInteger(start) && pages[start] ? start : 0;
      pages.forEach((p,i)=>{if(i!==index) park(p.img,'href');});
      chosen=pages[index].parts.keys().next().value;
      quiet(false);
      zoom(false);
      body.classList.toggle('fy-side',side());
      state=side()?'side':guide?'intro':'closed';
      tab=guide?1:0;
      if (guide) put('yk_fy_intro',1);
      intro.hidden=!guide;
      render();
      turn(index);
      if (target) locate(target);
      on(extras,'toggle',()=>{if(extras.open) all('img',extras).forEach(wake);});
      lastWidth=track.clientWidth;
      function resize() {
        if (desk===small.matches) return;
        if (side()!==body.classList.contains('fy-side')) {
          body.classList.toggle('fy-side',side());
          intro.hidden=true;
          quiet(false);
          resizeDrawer(side()?'side':'closed');
        }
        if (lastWidth!==track.clientWidth) {
          lastWidth=track.clientWidth;
          track.scrollLeft=index*lastWidth;
        }
        pan();
      }
      on(window,'resize',resize);
      on(landscape,'change',resize);
      on(window,'hashchange',()=>locate(destination()));
      on(d,'click',e=>{
        const a=e.target.closest?.('a[href^="#"]');
        if (a?.hash && a.hash===location.hash) locate(destination());
      });
    }
  }
  let desktop;
  function sync() {
    if (stop && desktop===small.matches) stop();
    if (!stop && (small.matches || home || read)) {
      desktop=!small.matches;
      try { mount(); } catch (e) { stop?.(); console.error(e); }
    }
  }
  small.addEventListener('change',sync);
  window.addEventListener('resize',sync);
  sync();
})();
