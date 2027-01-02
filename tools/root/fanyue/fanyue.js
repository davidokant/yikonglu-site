/* 一孔录 · 同一份静态章页。静态页原位绑定。旧缓存页保留动态建壳。 */
(() => {
  'use strict';
  // 日夜：手选记在 localStorage 的 yk_theme（light 或 dark，没有就跟随系统）。新页 head 里有一段小脚本
  // 抢在首帧前给 html 写 data-theme（window.ykTheme）；这里兜住还没有那段脚本的旧缓存页，并管日夜键。
  const theme=(()=>{
    const key='yk_theme', media=window.matchMedia ? matchMedia('(prefers-color-scheme:dark)') : null;
    const choice=()=>{
      try {const v=localStorage.getItem(key);return v==='light' || v==='dark' ? v : 'auto';}
      catch {return 'auto';}
    };
    const now=()=>{const v=choice();return v==='auto' ? (media?.matches ? 'dark' : 'light') : v;};
    function apply() {
      const t=now(), v=choice();
      if (window.ykTheme) window.ykTheme();
      else {
        document.documentElement.setAttribute('data-theme',t);
        const metas=document.querySelectorAll('meta[name="theme-color"]');
        if (metas.length>1) {
          for (const m of metas) if (!m.dataset.c) m.dataset.c=m.content;
          const c=metas[t==='dark'?1:0].dataset.c;
          for (const m of metas) m.content=c;
        }
      }
      const label=t==='dark' ? '切换到日间模式' : '切换到夜间模式';
      for (const b of document.querySelectorAll('.fy-theme')) {b.setAttribute('aria-label',label);b.title=label;}
      for (const b of document.querySelectorAll('.fy-theme-set button')) b.setAttribute('aria-pressed',String(b.dataset.v===v));
    }
    function set(v) {
      try {if (v==='light' || v==='dark') localStorage.setItem(key,v); else localStorage.removeItem(key);} catch {}
      apply();
    }
    media?.addEventListener?.('change',apply);
    window.addEventListener('storage',e=>{if (!e.key || e.key===key) apply();});
    apply();
    return {apply,set,toggle:()=>set(now()==='dark' ? 'light' : 'dark')};
  })();
  if (window.frameElement?.classList.contains('fy-source-frame')) {
    document.body.classList.add('fy-embedded');
    window.frameElement.dispatchEvent(new Event('fy-ready'));
    return;
  }
  const d = document, $ = (s, root = d) => root.querySelector(s);
  const body = d.body, path = location.pathname;
  if (!body) return;
  const html=d.documentElement, stamped=body.hasAttribute('data-fy-shell'), bound=body.matches('.fy-bound');
  const home = body.matches('.pg-home.kjsy') && $('#kjshu');
  if (window.self!==window.top || !body || !$('.top .wrap') ||
      (d.documentElement.lang && !/^zh(?:-Hans|-CN)?$/i.test(d.documentElement.lang)) ||
      /^\/(?:[a-z]{2}(?:-[a-z]+)?\/|404(?:\.html|\/)|offline\.html)/i.test(path) ||
      $('meta[http-equiv="refresh" i]') || /^(这一页不在了|现在没有网络)｜/.test(d.title)) return;
  // 与两份 CSS 使用同一分界，横屏侧栏也适用于横放的小手机。
  if (!stamped && !$('link[href*="/fanyue/desk.css"]')) {
    // 未转换的缓存页只有旧主样式引用。
    const link=d.createElement('link');
    link.rel='stylesheet';
    link.href='/fanyue/desk.css';
    d.head.append(link);
  }
  const small = matchMedia('(max-width:1100px), (max-width:1400px) and (pointer:coarse)');
  const landscape = matchMedia('(orientation:landscape)');
  const horizontalDesk=matchMedia('(orientation:landscape) and (min-width:900px)');
  const glyphs = {
    prev:'M15 4l-8 8 8 8', next:'M9 4l8 8-8 8', down:'M5 9l7 7 7-7',
    arrow:'M2 12h19m-7-7 7 7-7 7', search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6',
    play:'M7 4l12 8-12 8Z', list:'M3 5h.5M3 12h.5M3 19h.5M7 5h14M7 12h14M7 19h14',
    speaker:'M2 9h4l5-5v16l-5-5H2zM15 8q4 4 0 8M18 5q7 7 0 14',
    mark:'M5 3h14v19l-7-5-7 5z', note:'M3 3h18v18H3zM7 8h10M7 12h10M7 16h6',
    expand:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6', close:'M5 5l14 14M19 5 5 19',
    copy:'M10 10h11v11H10zM6 15H3V3h12v3',
    moon:'M20.5 14.3A8.5 8.5 0 0 1 9.7 3.5a8.5 8.5 0 1 0 10.8 10.8z',
    sun:'M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4'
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
  // 右上角的日夜键：日间画月亮，夜间画太阳，画的是“点了会去哪”。新页由建站器静态写好，旧缓存页由脚本补一个。
  function themeButton() {
    const b=d.createElement('button'), moon=icon('moon'), sun=icon('sun');
    const label=html.getAttribute('data-theme')==='dark' ? '切换到日间模式' : '切换到夜间模式';
    b.type='button';
    b.className='fy-theme';
    b.setAttribute('aria-label',label);
    b.title=label;
    moon.classList.add('fy-moon');
    sun.classList.add('fy-sun');
    b.append(moon,sun);
    return b;
  }
  function themeSet() {
    const box=d.createElement('div');
    box.className='fy-theme-set';
    box.setAttribute('role','group');
    box.setAttribute('aria-label','显示模式');
    for (const [v,label] of [['auto','跟随系统'],['light','日间'],['dark','夜间']]) {
      const b=d.createElement('button');
      b.type='button';
      b.dataset.v=v;
      b.textContent=label;
      box.append(b);
    }
    return box;
  }
  d.addEventListener('click',e=>{
    const t=e.target.closest?.('.fy-theme,.fy-theme-set button');
    if (!t) return;
    e.preventDefault();
    if (t.matches('.fy-theme')) theme.toggle();
    else theme.set(t.dataset.v);
  });
  // 只在本站简体章页取本书索引。加载或校验失败时保留整页和外壳。
  const bookKey=path.split('/')[1];
  const candidate=!!(body.matches('.pg-chapter') && $('main.chapter > article') &&
    /^[a-z][a-z0-9-]*$/.test(bookKey) && valid(path));
  let volume, read=false;
  const scanURL=s=>typeof s==='string' && /^https:\/\/img\.yikonglu\.com\/[\w./-]+(?:\?v=[\da-f]+)?$/i.test(s);
  const baseOf=url=>url.split('/')[1];
  const json=(el,fallback)=>el ? JSON.parse(el.textContent) : fallback;
  const leafNames={};
  const sheetLabel=pid=>/^p\d+$/.test(pid)?'第 '+Number(pid.slice(1))+' 页':leafNames[pid]||pid;
  function catalogue(data) {
    const {book,name,pians,seq,scans}=data;
    if (book!==bookKey || !name || typeof name!=='string' || !Array.isArray(pians) ||
        !Array.isArray(seq) || !scans || !pians.length) throw Error();
    // 章序和阅读位置各自从 1 起。页键只作标识，半叶次序完全取自 seq。
    const chapters=[null], pages=[null], urls=new Map(), byKey=new Map(), inserts=new Map();
    const root='/'+book+'/';
    for (const key of seq) {
      const s=scans[key];
      if (!s || byKey.has(key) || !scanURL(s.src) || !s.pid || typeof s.pid!=='string' ||
          !Number.isFinite(s.w) || !Number.isFinite(s.h) || s.w<=0 || s.h<=0 ||
          new URL(s.src).pathname.replace(/^\//,'').replace(/\.\w+$/,'')!==key.split('@')[0]) throw Error();
      // 周易一叶可在两卦各出现一次，键作“图址@卦号”；叶名随索引给。
      if (typeof s.lb==='string') leafNames[s.pid]=s.lb;
      byKey.set(key,{...s,key,order:byKey.size,group:[]});
    }
    const ids=new Set();
    let last=-1, end=-1;
    pians.forEach((p,i)=>{
      if (!Array.isArray(p.chapters) || typeof p.url!=='string' || !p.url.startsWith(root) ||
          new URL(p.url,location.href).pathname!==p.url) throw Error();
      for (const c of p.chapters) {
        if (!valid(c.url) || !c.url.startsWith(root) || urls.has(c.url) || !Array.isArray(c.pages) ||
            typeof c.id!=='string' || !c.id || ids.has(c.id) || typeof c.title!=='string' ||
            typeof c.z!=='boolean' || typeof c.t!=='boolean') throw Error();
        ids.add(c.id);
        const ch=chapters.length, leaves=c.pages.map(k=>byKey.get(k));
        if (leaves.length) {
          if (leaves[0].order<last || new Set(leaves.map(s=>s.pid)).size!==leaves.length) throw Error();
          last=leaves[0].order;
          leaves.forEach((s,j)=>{
            if (s.gap || j && s.order<=leaves[j-1].order) throw Error();
            s.group.push(ch);
          });
          end=Math.max(end,leaves.at(-1).order);
        } else {
          const leaf={key:'text/'+c.id,text:true,group:[ch]};
          if (!inserts.has(end+1)) inserts.set(end+1,[]);
          inserts.get(end+1).push(leaf);
          leaves.push(leaf);
        }
        urls.set(c.url,ch);
        chapters.push({...c,ch,leaves,pian:i+1});
      }
    });
    for (let i=0;i<=seq.length;i++) {
      pages.push(...(inserts.get(i)||[]));
      if (i<seq.length) pages.push(byKey.get(seq[i]));
    }
    let previous;
    for (let pos=1;pos<pages.length;pos++) {
      const s=pages[pos];
      s.pos=pos;
      if (s.gap) {
        if (!previous) throw Error();
        s.group=[previous];
      }
      if (!s.group.length) throw Error();
      previous=s.group.at(-1);
    }
    if (!urls.has(path)) throw Error();
    return {name,root,entry:pians[0].url,chapters,pages,urls,byKey};
  }
  function chapterLabel(c,doc) {
    const no=$('.chhead .no',doc)?.textContent.trim() || '';
    const prog=$('.dztools .prog',doc)?.textContent || '';
    const num=no.match(/\d+(?:\.\d+)?/)?.[0];
    if (/^\/zhouyi\//.test(c.url)) return c.title.replace(/（.*|全篇/g,'');
    if (/^\d{3}$/.test(c.id) && /^\/(tangshi300|qianjiashi|guwenguanzhi)\//.test(c.url)) return no.split('·').pop().trim()+' '+$('.chhead h1',doc).lastChild.textContent.trim();
    if (/^\d{3}$/.test(c.id)) return no.split('·')[1].split('第')[0].trim()+' '+$('.chhead h1',doc).lastChild.textContent.trim();
    if (c.id.includes('/')) {
      const part=no.split('·')[1]?.trim() || prog.split('第')[0].trim() || volume.name;
      return part+' '+(num || c.pian+'.'+c.id.split('/').at(-1));
    }
    if (/^\d+-\d+$/.test(c.id)) return volume.name+' '+(num || c.id.replace('-','.')).split('.').map(Number).join('.');
    if (c.id.includes('.')) return volume.name+' '+(num || c.id);
    if (/组|讲/.test(prog) || $('.nextread[href]',doc)?.textContent.includes('下一讲') || !c.pages.length)
      return volume.name+' 第 '+(num || c.id)+' 讲';
    if (/^传之|^经一章/.test(prog)) return volume.name+' '+prog.split(' · ')[0];
    return volume.name+' 第 '+(num || c.id)+' 章';
  }
  function readChapter(ch,doc) {
    const c=volume.chapters[ch], main=$('main.chapter',doc);
    const canonical=$('link[rel="canonical"]',doc)?.getAttribute('href');
    if (!canonical || new URL(canonical,location.href).pathname!==c.url || !main) throw Error('章址不符');
    const figure=$('figure.yuanwen',main), quote=figure && $('blockquote',figure);
    const info=json($('.zjdata',main),[]), readings=json($('.zjzy',main),[]);
    const timeline=json($('.zjkj',main),{}), byPid=new Map();
    const originals=new Map(all('.yypane .yyp[data-p]',main).map(el=>[el.dataset.p,el]));
    const scans=c.leaves.map(leaf=>{
      const {pos:num,w,h,pid,src}=leaf;
      const a=!leaf.text && originals.get(pid);
      const svg=a && $('svg',a);
      if (!leaf.text && (!svg || new URL(a.getAttribute('href'),location.href).pathname!==new URL(src).pathname)) throw Error('页址不符');
      const [ox,oy,vw,vh]=svg ? svg.getAttribute('viewBox').trim().split(/[\s,]+/).map(Number) : [0,0,1,1];
      if (!(vw>0 && vh>0)) throw Error();
      const transform=(x,y,bw,bh)=>[(x-ox)*w/vw,(y-oy)*h/vh,bw*w/vw,bh*h/vh];
      const parts=svg ? all('rect.hl[data-s]',svg).map(r=>{
        const [x,y,width,height]=transform(...['x','y','width','height'].map(k=>+r.getAttribute(k)));
        return {ch,n:+r.dataset.s,anchor:r.dataset.s,x,y,w:width,h:height};
      }) : [];
      const scan={num,w,h,src,pid,parts:parts.filter(q=>q.n>0),a,svg,transform,chars:[],
        notes:parts.filter(q=>/^[a-z]+\d+$/.test(q.anchor))};
      byPid.set(pid,scan);
      return scan;
    });
    const z=[];
    if (c.z) for (const entry of timeline.z || []) {
      if (!entry) {z.push(null);continue;}
      const [pid,...box]=entry;
      const scan=byPid.get(String(pid));
      if (!scan) {z.length=0;break;}
      const rect=scan.transform(...box);
      z.push([scan.num,...rect]);
      scan.chars.push(rect);
    }
    const nodes=quote ? all('[data-n]',quote).filter(el=>el.matches('.ju,[id^="s"]')) : [];
    const texts=nodes.map(el=>el.textContent);
    // 少数底本没有逐句 span。优先取原分句，其次按真实句框内的字数切分录文。
    if (!texts.length && quote) {
      const raw=quote.textContent.trim(), parts=scans.flatMap(s=>s.parts);
      const count=Math.max(info.length,1,...parts.map(q=>q.n));
      const chunks=raw.match(/[^。！？]+[。！？][」』”’]*|[^。！？]+$/gu) || [];
      const sizes=Array(count).fill(0);
      for (const s of scans) for (const [x,y,w,h] of s.chars) {
        const q=s.parts.find(p=>x+w/2>=p.x && x+w/2<=p.x+p.w && y+h/2>=p.y && y+h/2<=p.y+p.h);
        if (q) sizes[q.n-1]++;
      }
      if (sizes.every(Boolean) && sizes.reduce((a,b)=>a+b,0)===(raw.match(/\p{Unified_Ideograph}/gu)||[]).length) {
        let i=0;
        texts.push('');
        for (const letter of raw) {
          if (/\p{Unified_Ideograph}/u.test(letter)) {
            if (!sizes[i]) {i++;texts.push('');}
            sizes[i]--;
          }
          texts[i]+=letter;
        }
      } else if (chunks.length===count) texts.push(...chunks);
      else if (count===1) texts.push(raw);
      else throw Error('无可靠分句');
    }
    const translations=all('#zhuyin .zyju',main);
    const han=/\p{Unified_Ideograph}|[豈-﫿]/gu;
    // “𤣥（玄）”等括注与底本共用一字。仅在去注后与实际读音、字框数都吻合时跳过括注。
    const plain=texts.join(''), variant=/(\p{Unified_Ideograph})（\p{Unified_Ideograph}）/gu;
    const skipVariant=readings.length && z.length===readings.length &&
      plain.match(han)?.length>z.length && plain.replace(variant,'$1').match(han)?.length===z.length;
    let start=0;
    const lines=texts.map((text,i)=>{
      const source=skipVariant?text.replace(variant,'$1'):text;
      const end=start+(source.match(han)||[]).length, py=readings.slice(start,end);
      if (skipVariant) for (const m of text.matchAll(variant)) {
        py.splice(text.slice(0,m.index+m[1].length).match(han).length,0,null);
      }
      const line={ch,n:i+1,text,start,end,py,info:info[i]||{}};
      const row=translations[i];
      if (!line.info.bh && row && $('h3',row)?.textContent===text) {
        const meaning=all('p > b',row).find(el=>el.textContent==='意思：');
        const bh=meaning?.parentElement.textContent.slice(meaning.textContent.length).trim();
        if (bh) line.info={...line.info,bh};
      }
      start=end;
      return line;
    });
    const endings=all('.fju[data-s]',main);
    if (endings.length && lines.length) {
      const line=lines.at(-1);
      line.info={...line.info,jj:[...(line.info.jj||[]),...endings.map(el=>[el.textContent,
        $('h2',el.closest('section'))?.textContent.replace(/^[补章]/,'') || ''])]};
    }
    if (c.pages.length && (!lines.length || scans.some(s=>s.parts.some(q=>!lines[q.n-1])))) throw Error('句号不符');
    const cite=$('.citeit.yy',main);
    const label=chapterLabel(c,doc);
    const edition=$('svg[aria-label]',figure||main)?.getAttribute('aria-label').match(/《[^》]+》([^第]+)/)?.[1]?.trim();
    const gloss=all('.sec-白 p[lang]',main).map(p=>p.textContent).join('\n');
    const book={ch,main,lines,scans,z,t:c.t ? timeline.t : null,label,edition,gloss,
      printed:!!$('.ju.wxno',main) || /组/.test($('.dztools .prog',main)?.textContent||''),
      src:figure && $('.ldbtn[data-src]',figure)?.dataset.src,
      title:doc===d?d.title:$('title',doc).textContent,canonical,
      citation:$('.yyf code',cite||main)?.textContent || cite?.dataset.cp || canonical,
      notes:all('.cites tbody tr',main),chars:json($('#zidata',doc),{}).i || {},
      excerpt:all('article > p.note,.gist.ykan p',main).map(p=>p.textContent)};
    if (!lines.length && !book.excerpt.length) throw Error('无录文');
    // template 内资源惰性，导入隐藏的当前章前去掉活动内容。原站交互交给同源面板。
    if (doc!==d) {
      for (const node of all('script:not([type="application/json"]),iframe,object,embed',main)) node.remove();
      for (const node of all('img,source,video,audio,image',main)) {
        for (const k of ['src','srcset','poster','href']) node.removeAttribute(k);
      }
    }
    return book;
  }
  // 受控导航中，SW 可能先于 defer 收到 SVG 图片请求。只阻止已暂存且
  // 页面中没有其他使用者的图片。原页大图和引文弹层均直接放行。
  const parked = new Map();
  const all = (s, base = d) => Array.from(base.querySelectorAll(s));
  if (candidate && navigator.serviceWorker) {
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
  function valid(p) {
    return typeof p==='string' && /^\/[a-z][a-z0-9-]*\/(?:(?:[\w-]+\/)*[\w-]+(?:\.[\w-]+)*\.html|[\w-]+\/)$/.test(p);
  }
  function records() {
    const old=get('yk_fy'), books={...old.books};
    if (valid(old.last)) {
      const {books:unused,pages,keys,...entry}=old;
      const id=baseOf(old.last);
      if (!books[id] || old.at>=books[id].at) books[id]=entry;
    }
    return books;
  }
  function saveProgress(url,book,leaf,index) {
    const old=get('yk_fy'), books=records(), pages={...old.pages}, keys={...old.keys};
    const entry={last:url,at:Date.now(),title:book.label,book:volume.name,edition:book.edition,
      image:leaf.src,page:leaf.pid && (/^p\d+$/.test(leaf.pid)?+leaf.pid.slice(1):leaf.pid)};
    books[baseOf(url)]=entry;
    pages[url]=index;
    if (!leaf.text && !volume.chapters[book.ch].leaves.includes(leaf)) keys[url]=leaf.key;
    else delete keys[url];
    put('yk_fy',{v:3,...entry,books,pages,keys});
  }
  function savedPage(ch) {
    const c=volume.chapters[ch], saved=get('yk_fy');
    const key=saved.keys?.[c.url], scan=volume.byKey.get(key);
    if (scan && (scan.group.includes(ch) || scan.group.includes(ch+1) && scan.pos===c.leaves.at(-1).pos+1)) return scan;
    const index=saved.pages?.[c.url];
    if (!Number.isInteger(index)) return c.leaves[0];
    return c.leaves[index] || c.leaves[0];
  }
  function resume() {
    const old=Object.values(get('yk_xd').b||{}).flatMap(x=>[x?.cur,x?.last]);
    const progress=Object.values(records()).map(x=>({p:x?.last,ts:x?.at}));
    return [...progress,...old].filter(x=>valid(x?.p)).sort((a,b)=>(b.ts||0)-(a.ts||0))[0]?.p ||
      json($('#kjd'),{})?.d?.u || '/shumu/';
  }
  function prime() {
    const sw = navigator.serviceWorker;
    if (!sw || sw.controller) return;
    const urls = Array.from(d.querySelectorAll('link[rel=stylesheet],script[src],link[rel=manifest]'),
      n => n.src || n.href).filter(s => new URL(s).origin === location.origin);
    sw.ready.then(reg => reg.active?.postMessage({type:'fy-prime',urls})).catch(() => {});
  }

  function text(el,value) {
    value=String(value ?? '');
    if (el.textContent===value) return;
    if (el.firstChild && el.firstChild===el.lastChild && el.firstChild.nodeType===3) el.firstChild.data=value;
    else el.textContent=value;
  }
  let stop, syncParallel;
  function mount() {
    const desk = desktop();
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
    // 竖屏阅读页（stream）没有底栏四格，“我的”从释读面板顶条进，所以对话框照样要装好。
    // 旧缓存页（没套静态外壳）在竖屏下整页被搬走重排，没有这份对话框，不给入口。
    const streaming = portrait();
    if (streaming && !stamped) {stream();return;}
    if (!streaming) {
      if (!stamped) {
        body.classList.add('fy');
        body.classList.toggle('fy-home',!!home);
        body.classList.toggle('fy-shell',!home && !read);
        undo.push(() => body.classList.remove('fy','fy-home','fy-shell'));
      }
      if (read || !stamped) {
        body.classList.toggle('fy-desk',desk);
        if (stamped && $('.fy-stage .yyp')) body.classList.remove('fy-shell');
        undo.push(() => {
          body.classList.remove('fy-read','fy-desk','fy-side','fy-quiet','fy-drawn','fy-high');
          if (stamped) body.classList.add('fy-shell');
        });
      }
      const player = $('.ykdb');
      if (player && window.ResizeObserver) {
        const ro = new ResizeObserver(() => {
          if (player.offsetHeight) body.style.setProperty('--fy-player',player.offsetHeight+'px');
        });
        ro.observe(player);
        undo.push(() => { ro.disconnect(); body.style.removeProperty('--fy-player'); });
      }
    }
    const top = $('.top .wrap'), more = $('.top nav .more div');
    if (more && !desk && read && !streaming) d.querySelectorAll('.top nav > a:not(.nvss)').forEach(a => move(a,more));
    const login = home ? '/zhanghao/' : '/zhanghao/?r=' + encodeURIComponent(path);
    const {account,me,status,marks,nav}=stamped ? {
      account:$('.fy-login',top),me:$('dialog.fy-me'),status:$('.fy-me a'),
      marks:$('.fy-marks'),nav:$('body > .fy-nav')
    } : legacyMenu();
    on($('button',me),'click',()=>me.close());
    on(me,'click',e=>{if (e.target.closest('a')) me.close();});
    if (!$('.fy-theme',top)) add(themeButton(),top);
    if (!$('.fy-theme-set',me)) {
      const extra=[create('h3','','显示'),themeSet()];
      // 加到桌面的提示条只在首页自己出，别处从这里手动叫出来（a2hs.js 只在手机浏览器里给出这个入口）
      // a2hs.js 和本脚本都是 defer，谁先跑不一定：先按现状定，页面装载完再看一次
      const install=create('button','fy-a2hs','把一孔录加到桌面');
      const offer=()=>{install.hidden=!window.ykA2hs;};
      install.onclick=()=>{me.close();window.ykA2hs?.();};
      offer();
      window.addEventListener('load',offer,{once:true});
      undo.push(()=>window.removeEventListener('load',offer));
      extra.push(install);
      // 语言：阅读页的“全章释读”下拉不再列语言，入口收在这里。点了就去点顶栏里原来那条链接（它带着记语言、带锚点的逻辑）；
      // 翻读层原地换过章的，先把链接里的旧章路径换成眼下这一章。
      const tongues=all('.top .lang:not(.more) a[href]');
      if (tongues.length>1) {
        const box=create('div','fy-langs');
        let shown=path;
        for (const a of tongues) {
          const b=create('button','',a.textContent.trim());
          b.type='button';
          if (a.dataset.lang) b.lang=a.dataset.lang;
          if (a.classList.contains('cur')) b.setAttribute('aria-current','true');
          b.onclick=()=>{
            const here=location.pathname;
            if (here!==shown) {
              const swap=u=>u && u.endsWith(shown) ? u.slice(0,-shown.length)+here : u;
              for (const x of tongues) {
                if (x.dataset.to) x.dataset.to=swap(x.dataset.to);
                x.setAttribute('href',swap(x.getAttribute('href')));
              }
              shown=here;
            }
            me.close();
            a.click();
          };
          box.append(b);
        }
        extra.push(create('h3','','语言'),box);
      }
      me.append(...extra);
      undo.push(()=>{for (const el of extra) el.remove();});
    }
    theme.apply();
    function bookmarks(toggleable = true) {
      const data = get('yk_fy_marks');
      marks.replaceChildren();
      if (candidate && toggleable) {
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
          const back = home ? login : '/zhanghao/?r=' + encodeURIComponent(location.pathname);
          for (const a of [account,status]) {
            text(a,j.ok ? '已登录' : '登录');
            a.href = j.ok ? '/zhanghao/' : back;
          }
        }).catch(() => { text(account,'账号'); text(status,'账号'); });
    }
    function legacyMenu() {
      const account = add(link('登录',login), top);
      account.className = 'fy-login';
      const me = add(create('dialog','fy-me'));
      me.setAttribute('aria-label','我的');
      const close = create('button','','关闭'), status = link('登录',login);
      const marks = create('div','fy-marks');
      me.append(close,create('h2','','我的'),status,link('全部批注','/zhanghao/#zhanghao'));
      if ($('#pizhu')) me.append(link('本章批注','#pizhu'));
      me.append(create('h3','','本机书签'),marks);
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
      if (home || path==='/shumu/') nav.firstChild.setAttribute('aria-current','page');
      else if (path==='/search.html') nav.children[1].setAttribute('aria-current','page');
      else if (path.startsWith('/zhanghao/')) mine.setAttribute('aria-current','page');
      return {account,me,status,marks,nav};
    }
    const keep=nav.children[2], mine=nav.children[3];
    keep.href=resume();
    on(window,'storage',()=>{keep.href=resume();});
    on(mine,'click',e=>{
      if (!me.showModal) return;
      e.preventDefault();
      bookmarks();
      me.showModal();
    });
    if (streaming) {
      stream({me,open() {
        const to = '/zhanghao/?r=' + encodeURIComponent(location.pathname);
        if (!me.showModal) {location.assign(to);return;}
        // 翻读层原地换过章的，登录后回到眼下这一章（已登录时链接是 /zhanghao/，不动）
        if (status.getAttribute('href') !== '/zhanghao/') status.href = to;
        bookmarks(false);
        session();
        me.showModal();
      }});
      return;
    }
    on(window,'pageshow',e => { if (e.persisted) { session(); keep.href = resume(); } });
    if (home) lobby();
    else if (read) reader();
    if (!candidate || read || (stamped && !bound)) session();
    else on(mine,'click',session);

    function lobby() {
      const shell = stamped ? $('.fy-lobby') : add(create('main','fy-lobby'));
      const first = stamped ? $('.fy-resume',shell) : create('section','fy-resume');
      const today = stamped ? $('.fy-lesson',shell) : create('section','fy-lesson');
      const shelf = stamped ? $('.fy-shelf',shell) : create('section','fy-shelf');
      const sample = stamped ? $('.fy-fold',shell) : create('details','fy-fold');
      if (!stamped) {
        home.before(shell);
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
      }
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
      const updateReading = stamped || desk ? desktopShelf() : null;
      function progress() {
        const recent = updateReading?.();
        const last=resume(), url=recent?.p || (last==='/shumu/' ? data.u : last);
        const saved = records()[baseOf(url)]||{}, current = saved.last === url ? saved : {};
        const record = Object.values(get('yk_xd').b || {}).flatMap(b => [b?.cur,b?.last]).find(r => r?.p === url);
        const book = books.find(a => url.startsWith(a.pathname));
        const initial = data.u === url;
        const original = initial ? data.s : '';
        const edition = original.match(/（《([^》]+)》本）/)?.[1];
        const title = current.book || original.match(/《([^》]+)》/)?.[1] || (book && $('b',book).textContent);
        const page = current.page || original.match(/第\s*(\d+)\s*页/)?.[1];
        const chapter = current.title || recent?.title || record?.no || (initial ? data.r.replace(/^.+ \d+\.1 · (.+)$/,'$1第一章') : record?.ti || url);
        const src = scanURL(current.image) ? current.image : initial ? data.g : '';
        if (stamped) {
          const [info,preview]=first.children, img=$('img',preview), cover=$('.fy-cover',preview);
          const fresh=initial && !current.last && !record && !recent;
          text($('small',info),fresh?'从这里读起':current.edition || (edition ? edition+'本' : '接着读'));
          text($('h1',info),fresh?'论语':title || record?.ti || '继续阅读');
          text($('p',info),fresh?'学而第一章':[chapter,page && (/^\d+$/.test(page)?'第 '+page+' 页':page)].filter(Boolean).join(' · '));
          $('a',info).href=preview.href=url;
          {const a=$('a',info), t=[...a.childNodes].find(x=>x.nodeType===3), no=(record?.no||'').match(/\d+\.\d+/)?.[0]; if (t) t.data=fresh?'从第一章读':'接着读'+(no?' · '+no:'');}  // 12-18 访客走查
          img.hidden=!src;
          cover.hidden=!!src;
          if (src) {
            img.alt=fresh?'论语 学而第一章':[title,chapter].join(' ');
            if (img.getAttribute('src')!==src) img.src=src;
          } else {
            text($('b',cover),title || '续读');
            text($('small',cover),book ? $('small',book).textContent : '接着读');
          }
          return;
        }
        const info = create('div'), go = link('接着读',url);
        go.append(icon('arrow'));
        info.append(create('small','',current.edition || (edition ? edition+'本' : '接着读')),
          create('h1','',title || record?.ti || '继续阅读'),
          create('p','',[chapter,page && (/^\d+$/.test(page)?'第 '+page+' 页':page)].filter(Boolean).join(' · ')), go);
        first.replaceChildren(info);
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
      const daily = $('#kjtd');
      const date = stamped ? $('time',today) : create('time');
      const excerpt = stamped ? $('.fy-verse a',today) : link('查看年历',daily.href);
      const play = stamped ? $('.fy-verse button',today) : create('button');
      const status = stamped ? $('.fy-audio-status',today) : create('span','fy-audio-status');
      const now = new Date(Date.now()+28800000), month = now.getUTCMonth()+1, day = now.getUTCDate();
      date.dateTime = now.toISOString().slice(0,10);
      if (stamped) {
        text(date.children[0],month);
        text(date.children[1],day);
      } else {
        const heading = create('div','fy-row'), line = create('div','fy-verse');
        status.setAttribute('role','status');
        heading.append(create('h2','','今日一课'),date);
        line.append(excerpt,play);
        today.append(heading,line);
        move(daily,today);
        today.append(status);
        date.append(create('b','',String(month)),' 月 ',create('b','',String(day)),' 日');
        play.hidden = true;
        playing(false);
      }
      function playing(active) {
        play.setAttribute('aria-label',active ? '暂停朗读' : '朗读今日首章');
        play.setAttribute('aria-pressed',String(active));
        play.replaceChildren(active ? 'Ⅱ' : icon('play'));
      }
      fetch('/data/nianli-zh-Hans.json',{cache:'force-cache'}).then(r => r.json()).then(rows => {
        const lesson = rows[month+'-'+day];
        if (!lesson?.[3] || !valid(lesson[2]) || !today.isConnected) return;
        excerpt.href = lesson[2];
        text(excerpt,lesson[3]);
        if (stamped) {
          excerpt.dataset.long=String(lesson[3].length>18);
          play.disabled=false;
        } else {
          excerpt.classList.toggle('fy-long',lesson[3].length>18);
          play.hidden=false;
        }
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
        let entries;
        if (stamped) {
          const rows=all('.fy-index tbody tr',shelf);
          entries=books.map((a,i)=>({a,label:$('b',a).textContent,go:$('td a',rows[i])}));
        } else {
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
          entries = books.map(a => {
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
  
        }
        // xudu.js 按路径首段存书名键，例如 /tongjian/ 的书目编号却是 zizhi。
        // 同时支持 /mengzi/12.15.html 和 /sunzi/01-01/，不把默认试读当作进度。
        return function updateReading() {
          const progress = records(), xd = get('yk_xd').b || {};
          let newest;
          for (const {a,label,go} of entries) {
            const root = a.pathname, fy=progress[baseOf(root)]||{};
            const belongs = p => typeof p === 'string' && p.startsWith(root) && p !== root &&
              /^\/(?:[\w-]+\/)+(?:[\w-]+(?:\.[\w-]+)*\.html)?$/.test(p);
            const book = xd[root.split('/')[1]] || xd[a.dataset.i];
            let record = [book?.cur,book?.last].filter(r=>belongs(r?.p)).sort((a,b)=>b.ts-a.ts)[0];
            if (belongs(fy.last) && (!record || Number(fy.at) >= (Number(record.ts) || 0))) {
              const title = fy.title || (record?.p === fy.last && (record.no || record.ti || record.c));
              record = {p:fy.last,no:title,ts:fy.at};
            }
            const position = record && (record.no || record.c || record.ti ||
              record.p.slice(root.length).replace(/(?:\.html|\/)$/,'').split('/').pop());
            text(go,position || '开始读');
            go.href = record ? record.p : a.href;
            go.setAttribute('aria-label',label+' · '+go.textContent);
            if (record && (!newest || Number(record.ts) > (Number(newest.ts) || 0))) {
              newest = {p:record.p,title:position,ts:record.ts};
            }
          }
          return newest;
        };
      }
      if (stamped || desk) return;
      const row = create('div','fy-row'), list = create('div','fy-covers');
      const allBooks = link('全部',$('.kjsj',home).href);
      allBooks.append(icon('next'));
      row.append(create('h2','','书架'),allBooks);
      list.append(...books.map(cover));
      shelf.append(row,list);
    }
    // 只用一个音频元素。每次换章或停止都会使旧的加载、播放回调与定时器失效。
    function recital({load,paint,status,notice,exclusive}) {
      let audio, book, timeline, cursor, startLine, basePage, cue;
      let phase='idle', generation=0, frame, timer, away=false;
      const active=()=>phase==='loading' || phase==='playing' || phase==='gap';
      let loading;
      const pageOf=z=>z?.[0];
      function cancel() {
        ++generation;
        loading=null;
        clearTimeout(timer);
        cancelAnimationFrame(frame);
        if (audio) {
          audio.onended=audio.onpause=audio.onerror=audio.onloadedmetadata=null;
          audio.ontimeupdate=audio.onseeked=audio.onplaying=null;
          audio.pause();
        }
      }
      function stop(next) {
        cancel();
        phase=next;
        paint(null);
        status(false,false);
      }
      function pause() {
        if (active()) stop(phase==='playing' && !audio.ended?'paused':'idle');
      }
      function show(force=false) {
        if (!book || !active()) return;
        const {ch,lines,z}=book;
        let index=-1, n=startLine, page=basePage;
        if (timeline) {
          // 锁屏、后台或跳播后仍以音频的当前时间为准。字间停顿只保留句框。
          const now=cue ?? audio.currentTime;
          let i=0;
          while (i+1<timeline.length && now>=timeline[i+1][0]) ++i;
          n=lines.find(line=>i>=line.start && i<line.end).n;
          page=pageOf(z[i]);
          index=now>=timeline[i][0] && now<timeline[i][1] ? i : null;
        }
        if (!force && cursor && cursor.index===index && cursor.n===n && cursor.page===page) return;
        cursor={ch,n,page,index};
        paint(ch,n,page,index,!away,book);
      }
      function play() {
        const ticket=++generation;
        phase='playing';
        status(true,away);
        const valid=()=>ticket===generation && phase==='playing';
        function tick() {
          if (!valid()) return;
          show();
          if (timeline && !audio.paused && !document.hidden) frame=requestAnimationFrame(tick);
        }
        function refresh() {
          if (!valid()) return;
          cancelAnimationFrame(frame);
          tick();
        }
        function failed(err) {
          if (!valid()) return;
          const blocked=err?.name==='NotAllowedError';
          stop(blocked?'blocked':'idle');
          notice(blocked?'请再点一次“动读”继续。':'音频暂时无法播放，请稍后重试。');
        }
        audio.onplaying=refresh;
        audio.ontimeupdate=audio.onseeked=()=>{if (valid()) show();};
        audio.onloadedmetadata=()=>{
          if (!valid() || cue==null) return;
          if (cue>0 && audio.currentTime<cue) audio.currentTime=cue;
          cue=null;
          refresh();
        };
        audio.onpause=()=>{if (valid() && audio.paused && !audio.ended) pause();};
        audio.onerror=failed;
        audio.onended=()=>{
          if (!valid()) return;
          show(true);
          if (!volume.chapters[book.ch+1]) {stop('idle');return;}
          phase='gap';
          cancelAnimationFrame(frame);
          timer=setTimeout(()=>{if (ticket===generation) begin(book.ch+1,1);},1000);
        };
        try {
          if (cue!=null) {
            if (cue>0) audio.currentTime=cue;
            if (audio.readyState>=1 || !cue) cue=null;
          }
          const started=audio.play();
          show(true);
          started?.then(refresh,failed);
        } catch (err) { failed(err); }
      }
      async function begin(ch,n,page) {
        cancel();
        const ticket=generation;
        book=cursor=null;
        phase='loading';
        status(true,away);
        try {
          // 已缓存的章不经 await，让首次 play 仍在点按事件内发生。
          loading=ch;
          const request=load(ch);
          const data=request?.then ? await request : request;
          if (generation!==ticket) return;
          loading=null;
          if (!data?.src || !data.lines.length) {
            stop('idle');
            notice('本章暂无朗读');
            return;
          }
          const {lines,z,t}=data;
          book=data;
          timeline=z.length && z.every(Boolean) && t?.length===z.length && lines.at(-1).end===z.length ? t : null;
          const onPage=page ? z.findIndex(p=>pageOf(p)===page) : -1;
          const line=lines.find(s=>s.n===n) || lines[0];
          const offset=onPage>=0 ? onPage : line.start;
          startLine=line.n;
          basePage=timeline ? pageOf(z[offset]) : page || data.scans.find(s=>s.parts.length)?.num || data.scans[0].num;
          cue=timeline ? timeline[offset][0] : 0;
          if (!timeline && (offset || n>1)) notice('本章暂无逐字时间，从章首动读。');
          if (!audio) audio=new Audio();
          audio.src=data.src;
          play();
        } catch {
          if (ticket!==generation) return;
          stop('idle');
          notice('暂时无法载入本章，请稍后重试。');
        }
      }
      function start(ch,n=1,page) {
        if (phase==='destroyed') return;
        exclusive();
        away=false;
        return begin(ch,n,page);
      }
      function toggle(ch,n,page) {
        if (active()) {pause();return;}
        const same=cursor && cursor.ch===ch && (page ? page===cursor.page :
          !n || n===cursor.n || n===startLine);
        if (phase==='blocked' || (phase==='paused' && !away && same)) {
          exclusive();
          play();
        } else return start(ch,n,page);
      }
      function realign() {
        if (phase==='playing' && !document.hidden) {
          show(true);
          audio.onplaying?.();
        }
      }
      on(document,'visibilitychange',realign);
      on(window,'pageshow',realign);
      on(window,'pagehide',pause);
      return {
        start,toggle,pause,active,away:()=>active() && away,loading:()=>loading,
        manual(){if (active()) {away=true;status(true,true);}},
        follow(){if (active()) {away=false;status(true,false);show(true);}},
        destroy(){
          cancel();
          phase='destroyed';
          if (audio) {audio.removeAttribute('src');audio.load();}
        }
      };
    }

    function median(values) {
      values.sort((a,b)=>a-b);
      const n=values.length;
      return n ? (values[(n-1)>>1]+values[n>>1])/2 : 0;
    }
    function gridFor(chars,parts) {
      // 先用同列连续字心估斜率，消斜后合并同一列。跨多列的间距按字宽折算。
      const width=median(chars.map(q=>q[2])) || median(parts.map(q=>q.w));
      const height=median(chars.map(q=>q[3])) || width;
      const shifts=[];
      let last;
      for (const [x,y,bw,bh] of chars) {
        const u=x+bw/2,v=y+bh/2;
        if (last) {
          const dy=v-last.v,dx=u-last.u;
          if (dy>height*.5 && dy<height*2 && Math.abs(dx)<dy*.18) shifts.push(dx/dy);
        }
        last={u,v};
      }
      const skew=median(shifts), centers=[], steps=[];
      const samples=(chars.length ? chars : parts.map(q=>[q.x,q.y,q.w,q.h]))
        .map(([x,y,bw,bh])=>x+bw/2-skew*(y+bh/2)).sort((a,b)=>a-b);
      for (const x of samples) {
        if (!centers.length || x-centers.at(-1)[0]>width*.55) centers.push([]);
        centers.at(-1).push(x);
      }
      const axes=centers.map(median);
      for (let i=1;i<axes.length;i++) {
        const gap=axes[i]-axes[i-1];
        steps.push(gap/Math.max(1,Math.round(gap/width)));
      }
      const pitch=median(steps);
      const center=q=>q.x+q.w/2-skew*(q.y+q.h/2);
      const origin=median(axes.map(a=>a-(pitch?Math.round((a-axes[0])/pitch)*pitch:0)));
      const column=x=>pitch?Math.round((x-origin)/pitch):x;
      return {skew,pitch,width,height,column,center};
    }
    function noteAt(sheet,previous,x,y) {
      const {parts,w,h}=sheet;
      if (sheet.printed || x<w*.025 || x>w*.975 || y<h*.025 || y>h*.965) return null;
      if (!parts.length) return previous;
      const {skew,pitch,width,height,column,center}=sheet.grid ||= gridFor(sheet.chars,parts);
      const u=x-skew*y;
      // 半叶各列不一定等距，靠近实测列心时优先用该列。
      const nearest=parts.reduce((a,b)=>Math.abs(center(a)-u)<=Math.abs(center(b)-u)?a:b);
      const axis=center(nearest);
      const hit=column(pitch && Math.abs(u-axis)<width*.45?axis:u);
      if (pitch) {
        const axis=column(0), end=column(w);
        // 外侧不足半栏的余白不算注文。
        if (hit===axis && u<width*.47 || hit===end && u>w-width*.47) return null;
      }
      let owner=previous, start=h*.025, end=Math.min(h*.965,h-height);
      // 同列的校勘移句可能与图上先后相反。只在判注时按原图列位和纵坐标读。
      const ordered=pitch ? parts.slice().sort((a,b)=>column(center(b))-column(center(a)) || a.y-b.y) : parts;
      for (const part of ordered) {
        const col=column(center(part)), delta=col-hit;
        const same=pitch ? !delta : Math.abs(delta)<width*.55;
        if (!same && delta<0) break;
        if (same) {
          if (y<part.y) {end=part.y;break;}
          start=part.y+part.h;
          if (y<=start) return null;
        }
        owner=part;
      }
      return end-start>=height*.5 ? owner : null;
    }

    // 相邻章共用原页。只有本页和前后两页持有图与交互节点。
    function stream(mine) {
      const {chapters,pages,urls,name}=volume;
      const group=p=>pages[p]?.group || [];
      const chapterURL=ch=>chapters[ch].url;
      const chapterNo=url=>urls.get(url);
      const initial=chapterNo(path), cache=new Map(), pending=new Map(), sheets=new Map();
      const titleStart=d.title, canonical=$('link[rel="canonical"]'), initialURL=canonical.href;
      let disposed=false, revision=0, current, page, wanted, selected, reading=null, coord, hint=null;
      let zoomed=false, dx=0, dy=0, quiet=false, frame, toastTimer, introTimer;
      const first=readChapter(initial,d);
      first.main.querySelector('.ldbtn[data-src]')?.ykA?.pause();
      for (const media of all('audio,video')) media.pause?.();
      const stash=create('template').content, original=create('template').content;
      const hit=$('main .hit,main .hitx');
      const stage=bound && $('.fy-stage',first.main);
      const root=stage ? $('.fy-volume',stage) : add(create('div','fy-volume'));
      const strip=stage ? $('.fy-strip',root) : create('div','fy-strip');
      const seeds=new Map(all('.fy-sheet',strip).map(el=>[el.dataset.page,el]));
      // 入口 SVG 保持原父子关系和 href。离开五页窗口才卸图，退出时还原所有原节点。
      if (!stage) {
        for (const s of first.scans) if (s.svg) {
          const image=$('image',s.svg);
          if (image) attr(image,'href',null);
        }
        move($('.yypane',first.main),stash);
        for (const el of Array.from(body.children)) {
          if (el!==root && !el.matches('script,style,link,template')) move(el,original);
        }
        body.classList.add('fy');
      } else {
        body.classList.remove('fy-shell');
        undo.push(()=>{
          for (const el of Array.from(strip.children)) if (!seeds.has(el.dataset.page)) el.remove();
          for (const el of seeds.values()) {
            el.inert=false;
            const img=$('image',el);
            if (img) {
              img.onload=img.onerror=null;
              if (!img.hasAttribute('href')) img.setAttribute('href',$('a.yyp',el).getAttribute('href'));
            }
            for (const extra of all('.fy-point,.fy-overlay,.fy-page-link',el)) extra.remove();
            const paper=$('.fy-paper',el);
            paper.style.transform='';
            paper.classList.remove('fy-missing');
            strip.append(el);
          }
          body.classList.add('fy-shell');
        });
      }
      for (const s of first.scans) {delete s.svg;delete s.a;}
      cache.set(initial,first);
      body.classList.add('fy-stream');
      undo.push(()=>{
        disposed=true;
        ++revision;
        clearTimeout(toastTimer);
        clearTimeout(introTimer);
        body.classList.remove('fy-stream','fy-quiet');
        if (!stamped) body.classList.remove('fy');
        d.title=titleStart;
        canonical.href=initialURL;
      });
      const top=stage ? $('.fy-stream-top',root) : create('div','fy-stream-top');
      const dock=stage ? $('.fy-stream-nav',root) : create('nav','fy-stream-nav');
      const card=create('section','fy-note-card');
      const context=create('div','fy-chapter-context');
      context.hidden=true;
      context.inert=true;
      const machine=create('script');
      machine.type='application/json';
      machine.id='fy-coordinates';
      const tip=create('div','fy-stream-tip'), toast=create('div','fy-stream-toast');
      toast.setAttribute('role','status');
      function notice(msg) {
        clearTimeout(toastTimer);
        toast.textContent=msg;
        toast.hidden=false;
        toastTimer=setTimeout(()=>{toast.hidden=true;},3400);
      }
      const button=(cls,label,fn,symbol)=>{
        const b=create('button',cls,label);
        if (symbol) b.prepend(icon(symbol));
        b.onclick=fn;
        return b;
      };
      function bind(cls,label,fn,symbol) {
        if (!stage) return button(cls,label,fn,symbol);
        const b=$('.'+cls,root);
        on(b,'click',fn);
        return b;
      }
      const label=stage ? $('.fy-chapter-number',root) : create('span','fy-chapter-number');
      label.setAttribute('aria-live','polite');
      const prev=bind('fy-prev','',()=>step(-1),'prev'), next=bind('fy-next','',()=>step(1),'next');
      prev.setAttribute('aria-label','上一页');
      next.setAttribute('aria-label','下一页');
      const pageButton=bind('fy-sheet-index','',()=>openPanel('目录'));
      const mark=bind('fy-mark','',()=>{
        const marks=get('yk_fy_marks'), key=chapterURL(current.ch);
        if (marks[key]) delete marks[key]; else marks[key]=current.title;
        if (!put('yk_fy_marks',marks)) {notice('未能保存书签');return;}
        mark.setAttribute('aria-pressed',String(!!marks[key]));
        notice(marks[key]?'已加入本机书签':'已移除本章书签');
      },'mark');
      mark.setAttribute('aria-label','本章书签');
      if (!stage) {
        const back=link('','/');
        back.setAttribute('aria-label','返回书架');
        back.append(icon('prev'));
        top.append(back,create('strong','',name),prev,pageButton,next,mark);
      }
      if (!$('.fy-theme',top)) {
        const night=themeButton();
        top.append(night);
        undo.push(()=>night.remove());
        theme.apply();
      }
      if (!stage) {
        strip.setAttribute('role','region');
        strip.setAttribute('aria-label',name+'原页');
        dock.setAttribute('aria-label','阅读工具');
      }
      const play=bind('fy-voice','动读',listen,'speaker');
      const recite=button('fy-recite','动读',listen);
      const follow=button('fy-follow-audio','回到正在读的地方',()=>voice.follow());
      const expand=bind('fy-full','全屏',()=>{setQuiet(true);notice('轻点页边空白，退出全屏');},'expand');
      const reset=button('fy-whole','回整页',()=>zoom(false));
      const list=bind('fy-list','目录',()=>openPanel('目录'),'list');
      const explanation=bind('fy-text','释读',()=>openPanel('录文'),'note');
      if (!stage) dock.append(list,play,explanation,expand);
      const panel=create('section','fy-reading-panel');
      panel.setAttribute('aria-label','全章释读');
      card.setAttribute('aria-label','句子释读');
      for (const el of [card,toast,tip,reset,follow,panel]) el.hidden=true;
      if (!stage) root.append(top,strip,label,dock);
      for (const el of [recite,reset,follow,tip,toast,card,panel,context,machine]) add(el,root);
      function previousLine(p) {
        // 相邻空叶可多于两张。用已解析章内的句末，跨章时只取相邻章。
        const here=group(p)[0];
        for (const ch of [here,here-1]) {
          const book=ch===current.ch ? current : ch===initial?first:cache.get(ch);
          if (!book) continue;
          for (let i=book.scans.length-1;i>=0;i--) {
            const s=book.scans[i];
            if (s.num<p && s.parts.length) return s.parts.at(-1);
          }
        }
        return sheets.get(p-1)?.parts.at(-1);
      }

      // 卡片与 SVG 句框都用视口坐标。枚举各框左右边界之间的空带，
      // 再从每条空带扣除相交框的纵向区间，利用跨列句留下的空角。
      const readyBeforeControl=new Set(), queue=new Map(), notFound=new Set();
      let inFlight=0;
      function cached(ch) {
        if (current?.ch===ch && !current.unloaded) return current;
        if (ch===initial) return first;
        if (reading?.book?.ch===ch) return reading.book;
        if (cache.has(ch)) {
          const found=cache.get(ch);
          cache.delete(ch);cache.set(ch,found);
          return found;
        }
      }
      // 即使取消后响应仍在路上，也等它真正结束才让下一章占用名额。
      function drain() {
        while (!disposed && inFlight<6 && queue.size) {
          const [ch,start]=queue.entries().next().value;
          queue.delete(ch);
          ++inFlight;
          start().finally(()=>{--inFlight;drain();});
        }
      }
      function load(ch) {
        const found=cached(ch) || pending.get(ch);
        if (found) return found;
        if (notFound.has(ch)) return Promise.reject(Error());
        const controller=new AbortController();
        let cancel;
        const request=new Promise((resolve,reject)=>{
          cancel=()=>{
            controller.abort();
            if (queue.delete(ch)) reject(Error());
          };
          queue.set(ch,async()=>{
            const timer=setTimeout(()=>controller.abort(),12000);
            try {resolve(await fetchChapter(ch,controller.signal));}
            catch (error) {reject(error);}
            finally {clearTimeout(timer);}
          });
        }).finally(()=>{if (pending.get(ch)===request) pending.delete(ch);});
        request.abort=cancel;
        pending.set(ch,request);
        drain();
        return request;
      }
      async function fetchChapter(ch,signal) {
        const url=chapterURL(ch);
        const cold=navigator.serviceWorker && !navigator.serviceWorker.controller;
        const r=await fetch(url,{credentials:'same-origin',signal,headers:{Accept:'text/html','X-Fanyue':'chapter'}});
        if (!signal.aborted && r.status===404) notFound.add(ch);
        if (!r.ok || signal.aborted || r.url && new URL(r.url,location.href).pathname!==url) throw Error();
        const html=await r.text();
        if (disposed || signal.aborted) throw Error();
        const temp=create('template');
        temp.innerHTML=html;
        const book=readChapter(ch,temp.content);
        $('.yypane',book.main)?.remove();
        $('.fy-stage',book.main)?.remove();
        book.main.remove();
        for (const s of book.scans) {delete s.svg;delete s.a;}
        cache.set(ch,book);
        // 五张相邻页最多横跨 21 章。先淘汰窗口外的章，避免点回同页时重取正文。
        if (cache.size>24) {
          const outside=Array.from(cache.keys()).find(k=>k!==ch &&
            !Array.from(sheets.keys()).some(i=>group(i).includes(k)));
          cache.delete(outside ?? cache.keys().next().value);
        }
        if (cold && readyBeforeControl.size<16) readyBeforeControl.add(url);
        return book;
      }
      undo.push(()=>{for (const job of pending.values()) job.abort();});
      function makeSheet(p) {
        const leaf=pages[p], {key,w,h,pid,src}=leaf;
        const seed=seeds.get(key);
        const el=seed || create('div','fy-sheet'), paper=seed ? $('.fy-paper',seed) : create('div','fy-paper');
        const fallback=link('打开章页',chapterURL(leaf.group[0]));
        fallback.className='fy-page-link';
        fallback.hidden=true;
        el.dataset.page=key;
        el.setAttribute('aria-label',leaf.text?'录文页':'原页 '+pid);
        if (seed) el.append(fallback);
        else el.append(fallback,paper);
        const sheet={el,paper,fallback,w,h,parts:[],notes:[],chars:[],loaded:new Set(),jobs:new Set(),missing:new Set()};
        sheets.set(p,sheet);
        if (leaf.text) {
          paper.classList.add('fy-transcript');
        } else {
          if (!seed) (stage ? el : paper).style.setProperty('--ratio',String(w/h));
          const node=tag=>d.createElementNS('http://www.w3.org/2000/svg',tag);
          const svg=node('svg'), image=seed ? $('image',seed) : node('image'), dot=node('rect');
          svg.setAttribute('viewBox','0 0 '+w+' '+h);
          if (seed) {
            svg.setAttribute('class','fy-overlay');
            svg.setAttribute('aria-hidden','true');
            const a=$('a.yyp',seed);
            if (a.getAttribute('href')!==src) throw Error('原页版本不符');
            if (!a.hasAttribute('tabindex')) attr(a,'tabindex','-1');
          } else {
            svg.setAttribute('aria-label','原页 '+pid);
            image.setAttribute('width',w);
            image.setAttribute('height',h);
            fallback.hidden=false;
            fallback.textContent='原页载入中 · 打开章页';
            fallback.classList.add('fy-loading');
            svg.append(image);
          }
          image.onload=()=>{
            if (!sheet.failed && !sheet.missing.size) fallback.hidden=true;
          };
          image.onerror=()=>{if (sheets.get(p)===sheet) {
            sheet.failed=true;
            fallback.classList.remove('fy-loading');
            fallback.textContent='原页暂不可用 · 打开章页';
            fallback.hidden=false;paper.classList.add('fy-missing');
          }};
          if (!image.hasAttribute('href')) image.setAttribute('href',src);
          dot.setAttribute('class','fy-reading-char');
          svg.append(dot);
          paper.append(svg);
          Object.assign(sheet,{svg,image,dot});
        }
        return sheet;
      }
      function missingChapter(sheet,ch) {
        sheet.missing.add(ch);
        sheet.fallback.classList.remove('fy-loading');
        sheet.fallback.href=chapterURL(ch);
        sheet.fallback.textContent=chapters[ch].id+' 暂不可用，可继续翻页 · 打开章页';
        sheet.fallback.hidden=false;
      }
      function mountScan(p,book) {
        const sheet=sheets.get(p);
        if (disposed || !sheet || book.unloaded || sheet.loaded.has(book.ch) || !group(p).includes(book.ch)) return;
        const {paper}=sheet, scan=book.scans.find(s=>s.num===p);
        sheet.loaded.add(book.ch);
        if (sheet.missing.delete(book.ch)) {
          if (sheet.missing.size) missingChapter(sheet,sheet.missing.values().next().value);
          else if (!sheet.failed) sheet.fallback.hidden=true;
        }
        (sheet.labels ||= new Map()).set(book.ch,book.label);
        sheet.printed=book.printed;
        if (pages[p].text) {
          if (paper.childElementCount) return;
          paper.append(create('h2','',book.label),create('small','','本章暂无原页'));
          for (const line of book.lines) {
            const b=button('fy-text-line',line.text,null);
            b.dataset.s=line.n;
            paper.append(b);
            if (line.info.bh) paper.append(create('p','',line.info.bh));
          }
          if (!book.lines.length) for (const text of book.excerpt) paper.append(create('p','',text));
          else if (!book.lines.some(l=>l.info.bh) && book.gloss) paper.append(create('p','',book.gloss));
          return;
        }
        if (!scan) return;
        for (const note of scan.notes) sheet.notes.push({...note,n:book.lines.length});
        sheet.chars.push(...scan.chars);
        sheet.grid=null;
        for (const part of scan.parts) {
          const {ch,n,x,y,w:bw,h:bh}=part;
          const r=d.createElementNS(sheet.svg.namespaceURI,'rect');
          for (const [k,v] of Object.entries({x,y,width:bw,height:bh,class:'hl'})) r.setAttribute(k,v);
          r.dataset.ch=ch;r.dataset.s=n;
          sheet.svg.insertBefore(r,sheet.dot);
          const b=button('fy-point','',null);
          b.dataset.s=n;b.dataset.ch=ch;
          b.setAttribute('aria-label',book.label+' 第 '+n+' 句，'+book.lines[n-1].text);
          if (sheet.parts.some(q=>q.ch===ch && q.n===n)) {
            b.tabIndex=-1;
            b.setAttribute('aria-hidden','true');
          }
          Object.assign(b.style,{left:x/sheet.w*100+'%',top:y/sheet.h*100+'%',width:bw/sheet.w*100+'%',height:bh/sheet.h*100+'%'});
          sheet.parts.push({...part,r,b});
        }
        sheet.parts.sort((a,b)=>a.ch-b.ch || a.n-b.n);
        for (const q of sheet.parts) paper.append(q.b);
      }
      function prepare(p) {
        const sheet=sheets.get(p);
        for (const ch of group(p)) {
          if (sheet.loaded.has(ch) || sheet.jobs.has(ch)) continue;
          if (notFound.has(ch)) {missingChapter(sheet,ch);continue;}
          if (sheet.missing.has(ch) && p!==page && !pending.has(ch) && !cache.has(ch)) continue;
          const job=load(ch);
          if (!job.then) {mountScan(p,job);continue;}
          sheet.jobs.add(ch);
          job.then(book=>{
            if (sheets.get(p)!==sheet || disposed) return;
            sheet.jobs.delete(ch);
            mountScan(p,book);
            if (page===p && current.unloaded && current.ch===ch) {
              current=book;
              metadata(book);
              status(voice.active(),voice.away());
              remember();
            }
            if (page===p || reading?.ch===ch) {highlight();positionCard();}
          },()=>{
            if (sheets.get(p)!==sheet || disposed) return;
            sheet.jobs.delete(ch);
            missingChapter(sheet,ch);
          });
        }
      }
      function warm(p) {
        for (const [i,s] of sheets) if (Math.abs(i-p)>2) {
          if (seeds.has(s.el.dataset.page)) {
            for (const extra of all('.fy-point,.fy-overlay,.fy-page-link',s.el)) extra.remove();
          }
          s.el.remove();
          if (s.image) {s.image.onload=s.image.onerror=null;s.image.removeAttribute('href');}
          sheets.delete(i);
        }
        const nearby=[p,p-1,p+1,p-2,p+2].filter(i=>pages[i]);
        if (!sheets.size && stage) {
          const wantedKeys=new Set(nearby.map(i=>pages[i].key));
          for (const [key,el] of seeds) if (!wantedKeys.has(key)) {
            el.remove();
            $('image',el)?.removeAttribute('href');
          }
        }
        const active=new Set(nearby.flatMap(group));
        // 同章相连的原页共用一次 404 结果，整章移出窗口后才可重试。
        for (const ch of notFound) if (!active.has(ch)) notFound.delete(ch);
        for (const [ch,job] of pending) if (!active.has(ch) && ch!==voice.loading()) {
          job.abort();pending.delete(ch);
        }
        for (const i of nearby) if (!sheets.has(i)) {
          const s=makeSheet(i);
          const right=nearby.filter(j=>j>i && sheets.has(j)).sort((a,b)=>a-b)[0];
          if (s.el.parentNode!==strip) strip.insertBefore(s.el,sheets.get(right)?.el || null);
        }
        mountScan(p,current);
        for (const i of nearby) prepare(i);
      }
      function range(p,book) {
        const g=group(p), labels=sheets.get(p).labels;
        if (g.length===1) return labels?.get(g[0]) || book.label;
        const a=labels?.get(g[0]), b=labels?.get(g.at(-1));
        if (!a || !b) return book.label;
        return a+'—'+(a.split(' ')[0]===b.split(' ')[0]?b.slice(b.indexOf(' ')+1):b);
      }

      // 顶栏中间写章名，点它开目录；页号是次要信息，放左下角小标签。全屏时顶栏收起，小标签前面带上章名。
      // 两个节点沿用旧类名（fy-sheet-index、fy-chapter-number），旧缓存页的静态结构才对得上。
      function titles(p,book) {
        const where=range(p,book);
        text(pageButton,where.startsWith(name+' ') ? where.slice(name.length+1) : where);
        pageButton.setAttribute('aria-label',where+'，打开目录');
        text(label,pages[p].text?'录文页':sheetLabel(pages[p].pid));
        label.dataset.ch=where;
      }
      // 切换只提交最新请求。页码保留物理扫描页，同一页可分别属于多个章。
      function highlight() {
        const soft=!selected && hint?.ch===current?.ch ? hint : null;
        for (const [num,s] of sheets) {
          if (!s.svg) {
            for (const b of all('.fy-text-line',s.paper)) {
              b.classList.toggle('fy-focus',num===page && +b.dataset.s===(selected?.n || soft?.n));
              b.classList.toggle('fy-speaking',reading?.page===num);
            }
            continue;
          }
          s.dot.classList.remove('is-on');
          for (const q of s.parts) {
            const focus=(selected?.ch===q.ch && selected.n===q.n) || (soft?.ch===q.ch && soft.n===q.n);
            const spoken=reading?.ch===q.ch && (reading.index===-1 || reading.n===q.n);
            q.r.classList.toggle('fy-focus',focus);
            q.r.classList.toggle('fy-speaking',spoken);
            q.b.setAttribute('aria-pressed',String(focus));
          }
          if (reading?.page===num && reading.index!=null && reading.index>=0) {
            const z=reading.book.z[reading.index];
            for (const [i,k] of ['x','y','width','height'].entries()) s.dot.setAttribute(k,z[i+1]);
            s.dot.classList.add('is-on');
          }
        }
        root.classList.toggle('fy-speaking-now',!!reading);
        if (coord) {
          titles(page,current);
          coord.active_page=pages[page].key;
          coord.active_sentence=selected?.n || (reading?.ch===current.ch?reading.n:null);
          machine.textContent=JSON.stringify(coord);
        }
      }
      function metadata(book) {
        const {ch,title,canonical:url,scans,lines}=book;
        d.title=title;
        canonical.href=url;
        root.dataset.ch=ch;
        mark.setAttribute('aria-pressed',String(!!get('yk_fy_marks')[chapterURL(ch)]));
        text(pageButton,book.label.startsWith(name+' ') ? book.label.slice(name.length+1) : book.label);
        // 首章保持静态 SVG 就地。真正跨章时才抽出阅读器，避免两个 main 和重复 id。
        if (stage && first.main.contains(stage) && book!==first) {
          move(stage,body);
          move(first.main,original);
        }
        if (!stage || !first.main.contains(stage)) context.replaceChildren(...(book.main?[book.main]:[]));
        if (parallelFrame) showParallel(ch);
        coord={url,source:book.citation,images:scans.filter(s=>s.src).map(s=>({src:s.src,width:s.w,height:s.h,page:pages[s.num].key,pid:s.pid})),
          sentences:lines.map(l=>({n:l.n,id:'s'+l.n,text:l.text,
            boxes:scans.flatMap(s=>s.parts.filter(r=>r.n===l.n).map(r=>({page:pages[s.num].key,bbox:[r.x,r.y,r.w,r.h]})))}))};
      }
      function remember() {
        const ch=current.ch, leaf=pages[page];
        saveProgress(chapterURL(ch),current,leaf,Math.max(0,current.scans.findIndex(s=>s.num===page)));
      }
      function saveEntry(push=false,url=location.href) {
        const state={...history.state,fy:{ch:current.ch,page,key:pages[page].key,n:selected?.n,tab:selected?.tab}};
        history[push?'pushState':'replaceState'](state,'',url);
      }
      function align() {
        strip.scrollLeft=Math.min(page-1,2)*strip.clientWidth;
        positionCard();
      }
      function commit(book,p,choice,mode='read') {
        if (disposed) return;
        if (choice) hint=null;
        if (choice && mode!=='first' && tip.classList.contains('fy-tip-stay')) {tip.classList.remove('fy-tip-stay');tip.hidden=true;put('yk_fy_stream_intro',1);}
        const change=current?.ch!==book.ch;
        if (frame) closePanel();
        if (mode!=='first' && !tip.classList.contains('fy-tip-stay')) tip.hidden=true;
        if (zoomed) zoom(false);
        const push=!!current && change && mode!=='back';
        if (current!==book) metadata(book);
        current=book;
        page=wanted=p;
        root.dataset.page=pages[p].key;
        warm(p);
        for (const [num,s] of sheets) s.el.inert=num!==p;
        titles(p,book);
        selected=choice && book.lines[choice.n-1] ? choice : null;
        if (!selected) {card.hidden=true;card.replaceChildren();}
        align();
        if (selected) fillCard();
        status(voice.active(),voice.away());
        highlight();
        remember();
        saveEntry(push,push?chapterURL(book.ch):location.href);
      }
      // 原页次序和图址已在索引里。翻页不等正文，也不沿用上一章的句文或出处。
      function pageOnly(ch) {
        const c=chapters[ch], label=name+' '+c.id;
        return {ch,unloaded:true,label,title:c.title || label,canonical:new URL(c.url,initialURL).href,
          scans:c.leaves.map(({pos:num,w,h,src,pid})=>({num,w,h,src,pid,parts:[]})),lines:[]};
      }
      function request(ch,p,choice,mode='read') {
        const ticket=++revision;
        if (p) wanted=p;
        const done=book=>{
          if (disposed || ticket!==revision) return;
          const n=choice?.n || book.lines.length;
          const pos=p || book.scans.find(s=>s.parts.some(q=>q.n===n))?.num || book.scans[0].num;
          commit(book,pos,choice && {...choice,ch,n},mode);
        };
        const job=load(ch);
        if (!job.then) {done(job);return;}
        align();
        job.then(done,()=>{
          if (!disposed && ticket===revision) {
            wanted=page;
            notice('本章暂不可用，可继续翻页');
          }
        });
      }
      function step(dir) {
        if (zoomed || !panel.hidden) return;
        const to=wanted+dir;
        if (!pages[to]) {
          if (wanted===page) location.assign(dir<0?volume.entry:volume.root);
          return;
        }
        voice.manual();
        closeCard();
        const g=group(to);
        const ch=dir>0 ? g.find(c=>!group(to-1).includes(c)) || g[0] : g.at(-1);
        ++revision;
        commit(cached(ch) || pageOnly(ch),to,null);
      }
      function shiftSentence(dir) {
        if (!selected) return;
        let ch=current.ch, n=selected.n+dir;
        if (n>current.lines.length) {ch++;n=1;}
        else if (n<1) {ch--;n=0;}
        if (!chapters[ch]) return;
        voice.manual();
        const book=current.ch===ch?current:cache.get(ch);
        const scan=book?.scans.find(s=>s.parts.some(q=>q.n===(n || book.lines.length)));
        request(ch,scan?.num,{n,tab:selected.tab});
      }
      function closeCard() {
        if (!selected) return;
        selected=null;
        card.hidden=true;
        positionCard();
        highlight();
        saveEntry();
      }
      function setQuiet(value) {
        quiet=value;
        body.classList.toggle('fy-quiet',value);
        tip.hidden=true;
        align();
      }
      // 释读卡是贴底抽屉，宽高固定，不再躲着句子找空当；改成移动原页，让所点的句子露在顶栏（或提示条）与抽屉之间。
      // 句子本来就露着：不动。露不全：上下平移最小的距离。句子比这段空当还高：整页缩小（最多缩到一半）后把句子居中。
      // 位置全按未变换时的版面算，过渡动画走到一半再点下一句也不会量错。
      function unfit(paper) {
        if (!paper?.classList.contains('fy-fit')) return;
        paper.classList.remove('fy-fit');
        paper.style.transform='';
      }
      function positionCard() {
        const open=!!selected && !card.hidden;
        root.classList.toggle('fy-carded',open);
        const sheet=sheets.get(page);
        for (const s of sheets.values()) if (s!==sheet || !open || zoomed) unfit(s.paper);
        if (!open || zoomed || !sheet) return;
        const topBar=$('.fy-stream-top',root);
        let top=!quiet && topBar?.offsetHeight ? topBar.getBoundingClientRect().bottom : parseFloat(getComputedStyle(root).getPropertyValue('--safe-top'))||0;
        if (!tip.hidden) top=Math.max(top,tip.getBoundingClientRect().bottom);
        top+=8;
        const bottom=card.getBoundingClientRect().top-8, room=bottom-top;
        if (room<40) return;
        const paper=sheet.paper;
        if (!sheet.svg) {
          // 录文页是可滚的文字，不缩不移，把那一行滚进空当
          const line=all('.fy-text-line',paper).find(b=>+b.dataset.s===selected.n);
          if (!line) return;
          const r=line.getBoundingClientRect();
          if (r.bottom>bottom) paper.scrollTop+=r.bottom-bottom;
          else if (r.top<top) paper.scrollTop-=top-r.top;
          return;
        }
        const parts=sheet.parts.filter(q=>q.ch===selected.ch && q.n===selected.n);
        const host=sheet.el.getBoundingClientRect(), pw=paper.offsetWidth, ph=paper.offsetHeight;
        if (!parts.length || !pw || !ph) {unfit(paper);return;}
        const py=host.top+sheet.el.clientTop+paper.offsetTop, k=ph/sheet.h;
        const y0=py+Math.min(...parts.map(q=>q.y))*k, y1=py+Math.max(...parts.map(q=>q.y+q.h))*k;
        let scale=1, shift=0;
        if (y1-y0>room) {
          scale=Math.max(.5,room/(y1-y0));
          const centre=py+ph/2, mid=centre+((y0+y1)/2-centre)*scale;
          shift=(top+bottom)/2-mid;
          // 缩小后整页都放得下，就让整页居中；放不下也别把页边推进空当里
          const half=ph*scale/2;
          if (ph*scale<=room) shift=(top+bottom)/2-centre;
          else shift=Math.max(bottom-(centre+half),Math.min(top-(centre-half),shift));
        } else if (y0<top) shift=top-y0;
        else if (y1>bottom) shift=bottom-y1;
        if (scale===1 && Math.abs(shift)<1) {unfit(paper);return;}
        paper.classList.add('fy-fit');
        paper.style.transform='translateY('+shift.toFixed(1)+'px) scale('+scale.toFixed(4)+')';
      }
      function normalize(text) {
        return String(text||'').replace(/转述|[\s\p{P}\p{S}]/gu,'');
      }
      function matches(a,b) {
        a=normalize(a);b=normalize(b);
        return a && b && (a.includes(b) || b.includes(a) || (a.length>=5 && b.startsWith(a.slice(0,5))));
      }
      function notesFor(l) {return [...(l.info?.zhu||[]),...(l.info?.jj||[])];}
      // “分享”一栏：当前这一句连原页画成一张图，二维码指回这一句。画图的脚本用到才取。
      let shareJob, shared={};
      function shareImage(line) {
        const book=current, key=book.ch+'.'+line.n;
        if (shared.key===key) return shared.job;
        const scans=book.scans.filter(s=>s.src && s.parts.some(q=>q.n===line.n));
        const area=s=>s.parts.filter(q=>q.n===line.n).reduce((a,q)=>a+q.w*q.h,0);
        const here=scans.find(s=>s.num===page), scan=here || scans.sort((a,b)=>area(b)-area(a))[0];
        // 出处取“引用”一栏同一句话里的底本部分，不另写
        const source=book.citation.match(/：据(.+?)\s*\[EB\/OL\]/s)?.[1] || book.edition || '';
        shareJob ||= new Promise((ok,no)=>{
          const s=create('script');
          s.src='/fanyue/fxt.js'+(new URL($('script[src*="/fanyue/fanyue.js"]')?.src || location.origin).search);
          s.onload=ok;s.onerror=()=>{shareJob=null;s.remove();no(Error());};
          d.head.append(s);
        });
        const job=shareJob.then(()=>window.ykShareImage({text:line.text,py:line.py,label:'《'+name+'》'+(book.label.startsWith(name) ? book.label.slice(name.length).trim() : book.label),
          source:source?'底本：'+source:'',url:new URL(book.canonical,location.href).href+'?f=fx#s'+line.n,
          scan:scan && {src:scan.src,w:scan.w,h:scan.h,boxes:scan.parts.filter(q=>q.n===line.n).map(q=>[q.x,q.y,q.w,q.h])}
        })).then(cv=>new Promise((ok,no)=>cv.toBlob(blob=>{
          if (!blob) {no(Error());return;}
          const name='一孔录-'+book.label.replace(/[\s\/\\:*?"<>|]+/g,'')+'-'+line.n+'.jpg';
          ok({blob,name,data:cv.toDataURL('image/jpeg',.9),w:cv.width,h:cv.height});
        },'image/jpeg',.9)));
        shared={key,job};
        job.catch(()=>{if (shared.job===job) shared={};});
        return job;
      }
      function shareTab(content,line) {
        const box=create('div','fy-share'), side=create('div','fy-share-side');
        const shot=button('fy-share-shot','',null), say=create('p','fy-share-say','正在把这一句连原页做成图……');
        shot.setAttribute('aria-label','看大图');
        shot.disabled=true;
        box.append(shot,side);side.append(say);content.append(box);
        const key=current.ch+'.'+line.n;
        const live=()=>selected && !disposed && box.isConnected && current.ch+'.'+line.n===key;
        shareImage(line).then(({blob,name,data,w,h})=>{
          if (!live()) return;
          const img=new Image();
          img.src=data;img.width=w;img.height=h;img.alt=current.label+' 第 '+line.n+' 句分享图';
          shot.append(img);shot.disabled=false;
          shot.onclick=()=>{
            const big=create('dialog','fy-share-big'), copy=img.cloneNode();
            big.append(copy,button('','关闭',()=>big.close()));
            big.onclick=e=>{if (e.target===big) big.close();};
            big.onclose=()=>big.remove();
            root.append(big);big.showModal();
          };
          // 微信、微博这类应用里的网页存不了文件，也调不出系统分享，只能长按图片
          const inApp=/MicroMessenger|Weibo|QQ\/|xhs|discover|DingTalk|AlipayClient|aweme/i.test(navigator.userAgent);
          let file;
          try {file=new File([blob],name,{type:blob.type});} catch {}
          const canSend=!inApp && file && navigator.canShare?.({files:[file]});
          say.textContent=inApp?'长按图片，发给朋友或存到手机。':'请朋友扫码，来读这一页原书。';
          if (canSend) side.append(button('fy-share-go','发给朋友',()=>navigator.share({files:[file]}).catch(()=>{})));
          if (!inApp) side.append(button('fy-share-save','存图',()=>{
            const url=URL.createObjectURL(blob), a=link('',url);
            a.download=name;d.body.append(a);a.click();a.remove();
            setTimeout(()=>URL.revokeObjectURL(url),60000);
          }));
          side.append(button('fy-share-link','复制链接',async()=>{
            const url=new URL(current.canonical,location.href).href+'#s'+line.n;
            try {await navigator.clipboard.writeText(url);notice('已复制');}
            catch {window.prompt('请复制',url);}
          }));
        },()=>{if (live()) {
          say.textContent='图没做成，可能是网络断了。';
          side.append(button('fy-share-go','再试一次',()=>fillCard()));
        }});
      }
      function fillCard() {
        const {ch,n,tab}=selected, line=current.lines[n-1];
        const caption=create('div','fy-card-head');
        const full=button('fy-open-text','全章释读',()=>openPanel(['录文','白话','注家','引用','录文'][tab]));
        const close=button('fy-card-close','',closeCard,'close');
        close.setAttribute('aria-label','关闭解释');
        caption.append(create('small','',current.label+' · 第 '+n+' 句'),full,close);
        const content=create('div','fy-card-body'), tabs=create('div','fy-card-tabs');
        const text=create('p','fy-card-line');
        let index=0;
        for (const char of line.text) {
          if (!/\p{Unified_Ideograph}|[豈-﫿]/u.test(char)) {text.append(char);continue;}
          const py=line.py[index++]?.[0], entry=current.chars[n+'.'+index];
          const ruby=create('ruby','',char);
          if (py) ruby.append(create('rt','',py));
          if (entry) {
            const key=n+'.'+index;
            const word=button('fy-word','',()=>openPanel('字注',key));
            word.append(ruby);
            text.append(word);
          } else text.append(ruby);
        }
        if (tab<=1) content.append(text);
        if (tab===1) {
          if (!line.info.bh && current.gloss) content.append(create('small','','全章白话'));
          content.append(create('p','fy-gloss',line.info.bh || current.gloss || '本句暂无白话'));
        }
        if (tab===0) {
          for (const [k,entry] of Object.entries(current.chars)) {
            if (!k.startsWith(n+'.')) continue;
            const zy=all('.reads small.zhuy',current.main).find(e=>e.dataset.zi===entry[0]&&e.dataset.du===entry[1]);
            if (!zy) { content.append(create('p','',entry.filter(Boolean).join('　'))); continue; }
            const p=create('p','',entry[0]+'　'+entry[1]+'　'+zy.firstChild.textContent);
            const pg=zy.dataset.p;
            if (pg && current.scans.some(s=>/^p\d+$/.test(s.pid) && +s.pid.slice(1)===+pg)) p.append(button('fy-ref','看原页',()=>openPanel('原页',pg)));
            content.append(p);
          }
        }
        if (tab===2) {
          const entries=notesFor(line);
          const scanLink=(parent,scan,title)=>{
            const a=link(title,scan.src);
            a.className='fy-ref';a.target='_blank';a.rel='noopener';
            parent.append(a);
          };
          if (!entries.length) {
            content.append(create('p','','本句未收注家原话，可展开全文查证。'));
            for (const scan of current.scans) if (scan.parts.some(q=>q.n===n)) {
              scanLink(content,scan,'看原页 '+sheetLabel(scan.pid));
            }
          }
          for (const [words,source,more] of entries) {
            const row=current.notes.findIndex(r=>matches(r.cells[0]?.textContent,words));
            const cite=create('p','',words);
            if (source) cite.append(create('small','',source));
            if (more) cite.append(create('small','',more));
            const pg=source?.match(/第\s*(\d+)\s*页/)?.[1];
            const exact=row>=0 && $('a.pg[data-k]',current.notes[row]);
            if (exact) cite.append(button('fy-ref','看原行',()=>openPanel('原行',row)));
            else if (pg) {
              const scan=current.scans.find(s=>/^p\d+$/.test(s.pid) && +s.pid.slice(1)===+pg);
              const sourceLink=all('figcaption a.pg',current.main).find(a=>+a.href.match(/p(\d+)\.jpg/)?.[1]===+pg);
              if (scan && sourceLink) cite.append(button('fy-ref','看原页',()=>openPanel('原页',pg)));
              else if (scan || sourceLink) scanLink(cite,scan || {src:sourceLink.href},'看原页');
            }
            content.append(cite);
          }
        }
        if (tab===3) {
          const copy=async value=>{
            try {await navigator.clipboard.writeText(value);notice('已复制');}
            catch {window.prompt('请复制',value);}
          };
          content.append(create('p','',current.citation),button('fy-ref','复制出处',()=>copy(current.citation)),
            button('fy-ref','复制本句与出处',()=>copy(line.text+'\n'+current.citation)));
        }
        if (tab===4) shareTab(content,line);
        const buttons=['录文与读音','白话','注家','引用','分享'].map((label,i)=>{
          const b=button('',label,()=>{
            selected.tab=i;fillCard();saveEntry();
            $('.fy-card-tabs',card).children[i].focus({preventScroll:true});
          });
          b.setAttribute('aria-pressed',String(tab===i));
          return b;
        });
        tabs.append(...buttons);
        const tools=create('div','fy-card-actions');
        const before=button('fy-backward','上一句',()=>shiftSentence(-1));
        const after=button('fy-forward','下一句',()=>shiftSentence(1));
        before.disabled=ch===1 && n===1;
        after.disabled=!chapters[ch+1] && n===current.lines.length;
        const speak=button('fy-speak-line',current.src?'动读这句':'本章暂无朗读',()=>voice.start(ch,n));
        speak.disabled=!current.src;
        tools.append(before,speak,after);
        card.dataset.ch=ch;card.dataset.s=n;card.dataset.tab=tab;
        const focused=card.contains(d.activeElement) && d.activeElement?.className;
        card.replaceChildren(caption,content,tabs,tools);
        const action=focused==='fy-backward'?before:focused==='fy-forward'?after:null;
        if (action) (action.disabled?full:action).focus({preventScroll:true});
        card.hidden=false;
        positionCard();
      }

      // 批注、分享、音频和视频脚本在各自的静态章页初始化，避免沿用前一章的闭包。
      // 内层页不挂载翻阅层，不执行从预取字符串提取的脚本。
      let returnFocus;
      function closePanel() {
        if (panel.hidden) return;
        frame?.remove();
        frame=null;
        panel.replaceChildren();
        panel.hidden=true;
        for (const el of root.children) if (el!==panel && el!==context) el.inert=false;
        returnFocus?.focus?.({preventScroll:true});
        returnFocus=null;
      }
      // “我的”里的“本章批注”原是页内锚点；竖屏下章页藏着，改成打开面板的批注一栏
      if (mine) on(mine.me,'click',e=>{
        if (!e.target.closest('a[href="#pizhu"]')) return;
        e.preventDefault();
        openPanel('批注');
      });
      function openPanel(section='录文',param) {
        voice.pause();
        const ch=current.ch, n=selected?.n||1;
        tip.hidden=true;
        returnFocus=d.activeElement;
        const bar=create('div','fy-panel-bar');
        const back=button('fy-return','回到原页',closePanel,'prev');
        const select=create('select');
        select.setAttribute('aria-label','跳到哪一栏');
        const sections={'录文':'#s'+n,'白话':'.sec-白','注家':'.sec-注,.cites','引用':'.citeit',
          '更多':'.ykan,.deep','查证':'.deep','批注':'#pizhu','分享':'.sharebox',
          '视频':'.video','目录':'aside'};
        const shown=['录文','白话','注家','引用','视频','目录'];
        if (sections[section] && !shown.includes(section)) shown.push(section);
        for (const label of shown) select.append(create('option','',label));
        select.value=sections[section]?section:'录文';
        const url=chapterURL(ch);
        const direct=link('打开章页',url+(section==='批注'?'#pizhu':'#s'+n));
        direct.target='_blank';
        direct.rel='noopener';
        // 竖屏阅读页没有底栏四格：账号、显示、语言、书签都收在“我的”里，入口放在这条的右端
        if (mine) {
          const end=create('span','fy-panel-end');
          end.append(direct,button('fy-mine','我的',mine.open));
          bar.append(back,select,end);
        } else bar.append(back,select,direct);
        const view=create('iframe','fy-source-frame');
        frame=view;
        view.title=current.label+' 全文';
        const go=(doc,key)=>{
          let el=$(sections[key]||sections['录文'],doc);
          if (key==='字注') el=$('.nz[data-o="'+param+'"]',doc);
          if (key==='原行') el=all('.cites tbody tr',doc)[param]?.querySelector('a.pg[data-k]');
          if (key==='原页') el=all('figcaption a.pg',doc).find(a=>+a.href.match(/p(\d+)\.jpg/)?.[1]===+param);
          if (key==='检索') el=$('.hitx,.hit',doc) || el;
          if (key==='锚点') el=doc.getElementById(param) || el;
          if (!el && key==='录文') el=$('main.chapter article',doc);
          if (!el) return;
          for (let node=el;node;node=node.parentElement) if (node.tagName==='DETAILS') node.open=true;
          el.scrollIntoView({block:'center',behavior:'instant'});
          if (key==='字注'||key==='原行'||key==='原页') el.click();
        };
        let lastDocument;
        function bindPage() {
          if (frame!==view) return;
          const doc=view.contentDocument;
          if (!doc || doc===lastDocument || !$('main.chapter',doc)) return;
          lastDocument=doc;
          doc.body.classList.add('fy-embedded');
          for (const a of all('a[href]',doc)) {
            const href=a.getAttribute('href');
            if (!a.target && href.startsWith('/') && !href.startsWith('//')) a.target='_top';
          }
          doc.addEventListener('keydown',e=>{
            if (e.key==='Escape' && !$('#yylb:not([hidden]),#ywk:not([hidden]),#zipop:not([hidden]),dialog[open]',doc)) closePanel();
          },true);
          doc.addEventListener('click',e=>{
            const a=e.target.closest('a[href]');
            if (a && !a.target && a.getAttribute('href').startsWith('/')) a.target='_top';
            if (e.target.closest('.ldbtn,.ykdb,.vcov,video,.vswap')) voice.pause();
            if (e.target.closest('.vcov,.vswap,video')) $('.ldbtn[data-src]',doc)?.ykA?.pause();
          },true);
          doc.addEventListener('play',()=>voice.pause(),true);
          select.onchange=()=>go(doc,select.value);
          go(doc,section);
        }
        view.onload=bindPage;
        view.addEventListener('fy-ready',bindPage);
        view.src=url+(section==='检索'?location.search:section==='批注'?'#pizhu':'');
        for (const el of root.children) if (el!==panel) el.inert=true;
        panel.replaceChildren(bar,view);
        panel.hidden=false;
        back.focus({preventScroll:true});
      }

      // 翻到别章后转屏，保留历史和音频上下文，旁栏直接打开当前章的同源全文。
      let parallelFrame;
      function showParallel(ch) {
        const url=chapterURL(ch);
        if (!parallelFrame) {
          parallelFrame=create('iframe','fy-source-frame fy-parallel');
          parallelFrame.title=name+' · 对读';
          parallelFrame.onload=()=>{
            const doc=parallelFrame?.contentDocument;
            if (!doc) return;
            for (const a of all('a[href^="/"]',doc)) if (!a.target) a.target='_top';
            doc.addEventListener('play',()=>voice.pause(),true);
          };
          root.append(parallelFrame);
        }
        if (parallelFrame.getAttribute('src')!==url) parallelFrame.src=url;
      }
      syncParallel=()=>{
        if (!portrait()) showParallel(current.ch);
        else {parallelFrame?.remove();parallelFrame=null;}
        align();
      };
      undo.push(()=>{parallelFrame?.remove();syncParallel=null;});
      function exclusive() {
        closePanel();
        for (const a of all('audio,video',original)) a.pause?.();
        for (const b of all('.ldbtn',first.main)) b.ykA?.pause();
        for (const v of all('video,audio',first.main)) v.pause?.();
      }
      function status(active,away) {
        const unavailable=!active && !current?.src;
        const title=unavailable?'本章暂无朗读':active?'暂停':'动读', shown=unavailable?'暂无朗读':title;
        if (play.textContent!==shown) play.replaceChildren(icon('speaker'),shown);
        recite.textContent=shown;
        for (const el of [play,recite]) {
          el.disabled=unavailable;
          el.setAttribute('aria-label',title);
          el.setAttribute('aria-pressed',String(active));
        }
        follow.hidden=!away;
      }
      function paint(ch,n,p,index,auto,book) {
        reading=ch?{ch,n,page:p,index,book}:null;
        if (auto && selected && ch===selected.ch && n!==selected.n && index!==-1) closeCard();
        if (ch && auto && (page!==p || current.ch!==ch)) {
          ++revision;
          commit(book,p,null);
        } else highlight();
      }
      const voice=recital({load,paint,status,notice,exclusive});
      undo.push(()=>{voice.destroy();closePanel();});
      function listen() {
        tip.hidden=true;
        if (selected) voice.toggle(selected.ch,selected.n);
        else {
          const firstPart=sheets.get(page).parts.find(q=>q.ch===current.ch);
          voice.toggle(current.ch,firstPart?.n || 1,page);
        }
      }

      function pan() {
        const paper=sheets.get(page).paper;
        const mx=Math.max(0,(paper.offsetWidth*2.6-strip.clientWidth)/2);
        const my=Math.max(0,(paper.offsetHeight*2.6-strip.clientHeight)/2);
        dx=Math.max(-mx,Math.min(mx,dx));dy=Math.max(-my,Math.min(my,dy));
        paper.style.transform=zoomed?'translate('+dx+'px,'+dy+'px) scale(2.6)':'';
      }
      function zoom(value,x,y) {
        if (value) {
          closeCard();
          unfit(sheets.get(page).paper);
          const r=sheets.get(page).paper.getBoundingClientRect();
          dx=(r.left+r.width/2-x)*2.6;
          dy=(r.top+r.height/2-y)*2.6;
        }
        zoomed=value;
        root.classList.toggle('fy-enlarged',value);
        reset.hidden=!value;
        pan();
        if (!value) positionCard();
      }
      let drag, lastTap, ignoreUntil=0;
      function endDrag(e) {
        if (!drag || drag.id!==e.pointerId) return;
        const {x,y,moved}=drag;
        drag=null;
        const distance=e.clientX-x, vertical=e.clientY-y;
        if (moved || Math.hypot(distance,vertical)>9) {
          ignoreUntil=performance.now()+380;
          lastTap=null;
          if (!zoomed && Math.abs(distance)>Math.max(32,strip.clientWidth*.09) &&
              Math.abs(distance)>Math.abs(vertical)*1.15) {
            step(distance<0?1:-1);
          } else align();
        }
      }
      on(root,'pointerdown',e=>{
        if (e.isPrimary===false) {drag=null;lastTap=null;align();ignoreUntil=performance.now()+420;return;}
        ignoreUntil=0;
        if (!panel.hidden || e.button>0 || !e.target.closest('.fy-strip,.fy-note-card') ||
            e.clientX<24 || e.clientX>innerWidth-24) return;
        drag={id:e.pointerId,x:e.clientX,y:e.clientY,dx,dy,base:strip.scrollLeft};
      });
      on(root,'pointermove',e=>{
        if (!drag || drag.id!==e.pointerId) return;
        const x=e.clientX-drag.x,y=e.clientY-drag.y;
        if (!drag.moved && Math.hypot(x,y)<9) return;
        if (!drag.moved) {
          drag.moved=true;lastTap=null;
          root.setPointerCapture?.(e.pointerId);
        }
        if (zoomed) {dx=drag.dx+x;dy=drag.dy+y;pan();return;}
        if (Math.abs(x)>Math.abs(y)*1.15) {
          closeCard();
          strip.scrollLeft=drag.base-x;
        }
      });
      on(root,'pointerup',endDrag);
      on(root,'pointercancel',()=>{drag=null;lastTap=null;ignoreUntil=performance.now()+350;align();});
      // 直接响应第一次点击，不等双击计时器。第二下只在同一触点取消解释、原位放大。
      on(root,'click',e=>{
        const now=performance.now();
        if (e.detail && now<ignoreUntil) {e.preventDefault();e.stopImmediatePropagation();return;}
        if (e.target.closest('.fy-note-card,.fy-reading-panel,.fy-stream-nav,.fy-stream-top,.fy-recite,.fy-whole,.fy-follow-audio,.fy-page-link')) {
          lastTap=null;return;
        }
        if (!e.target.closest('.fy-strip,.fy-stream-tip,.fy-chapter-number')) return;
        e.preventDefault();e.stopImmediatePropagation();
        tip.hidden=true;
        const x=e.clientX,y=e.clientY;
        if (zoomed) {zoom(false);lastTap=null;return;}
        const sheet=sheets.get(page), target=e.target.closest('.fy-point');
        const row=e.target.closest('.fy-text-line');
        let part=row?{ch:current.ch,n:+row.dataset.s}:target && sheet.parts.find(q=>q.b===target), note=false;
        if (!part && e.detail && sheet.svg && !sheet.failed && sheet.loaded.size===group(page).length) {
          const r=sheet.paper.getBoundingClientRect();
          const u=(x-r.left)/r.width*sheet.w, v=(y-r.top)/r.height*sheet.h;
          part=sheet.parts.find(q=>u>=q.x && u<=q.x+q.w && v>=q.y && v<=q.y+q.h);
          if (!part) {
            part=sheet.notes.find(q=>u>=q.x && u<=q.x+q.w && v>=q.y && v<=q.y+q.h) ||
              noteAt(sheet,previousLine(page),u,v);
            note=!!part;
          }
        }
        if (!note && sheet.svg && e.detail && lastTap && now-lastTap.time<300 && Math.hypot(x-lastTap.x,y-lastTap.y)<28) {
          setQuiet(lastTap.quiet);lastTap=null;zoom(true,x,y);return;
        }
        lastTap=!note && e.detail?{x,y,time:now,quiet}:null;
        if (part) {
          if (part.ch!==current.ch) voice.manual();
          request(part.ch,page,{n:part.n,tab:note?2:1,point:e.detail?{x,y}:null});
          if (!e.detail) $('.fy-open-text',card)?.focus({preventScroll:true});
        } else if (selected) closeCard();
        else setQuiet(!quiet);
      },true);
      on(strip,'dblclick',e=>e.preventDefault());
      on(window,'keydown',e=>{
        if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || e.isComposing) return;
        if (!panel.hidden) {
          if(e.key==='Escape') closePanel();
          e.stopPropagation();return;
        }
        if (e.key==='ArrowRight'||e.key==='ArrowLeft') {
          e.preventDefault();e.stopImmediatePropagation();
          step(e.key==='ArrowRight'?1:-1);
        } else if (e.key==='Escape') {
          if (zoomed) zoom(false);
          else if (selected) closeCard();
          else setQuiet(false);
        }
      },true);

      function route(book) {
        const hash=location.hash.slice(1), search=new URLSearchParams(location.search);
        const term=search.get('k');
        if (/^s\d+$/.test(hash) && book.lines[+hash.slice(1)-1]) return {n:+hash.slice(1),tab:0};
        if (hash) return {section:hash==='pizhu'?'批注':'锚点',param:hash};
        // 12-18 访客走查：没带句锚进章，默认框本章第一句；本机从没读过（首访）就直接弹出第一句的卡，停在白话栏
        if (!term) return Object.keys(get('yk_xd').b||{}).length || get('yk_fy_first')===1 ? {n:1,tab:0,soft:true} : {n:1,tab:1,first:true};
        const node=book===first?hit:null;
        const row=node?.closest('tr');
        const num=Number(node?.closest('.ju')?.dataset.n);
        if (num) return {n:num,tab:0};
        if (search.get('w')==='x' || row) {
          const key=row?.cells[0]?.textContent || term;
          const line=book.lines.find(l=>notesFor(l).some(([s])=>matches(s,key)));
          if (line) return {n:line.n,tab:2};
        }
        const line=book.lines.find(l=>normalize(l.text).includes(normalize(term)));
        if (line) return {n:line.n,tab:0};
        const translated=book.lines.find(l=>matches(l.info.bh,term));
        if (translated || node?.closest('.sec-白')) return {n:translated?.n || 1,tab:1};
        return node?{section:'检索'}:{n:1,tab:1};
      }
      function restore(back) {
        const ch=chapterNo(location.pathname);
        if (!ch) return;
        const state=history.state?.fy;
        const start=book=>{
          const dest=book.unloaded?{}:route(book);
          const stored=state?.ch===ch && pages[state.page]?.key===state.key;
          const line=stored && back?state:dest;
          const scan=book.scans.find(s=>s.parts.some(q=>q.n===line.n));
          const pos=stored && back ? state.page : scan?.num || savedPage(ch).pos;
          ++revision;
          hint=line.soft?{ch,n:line.n}:null;
          if (line.first) put('yk_fy_first',1);
          commit(book,pos,line.n&&!line.soft?{ch,n:line.n,tab:line.tab}:null,back?'back':'first');
          if (dest.section) openPanel(dest.section,dest.param);
        };
        const job=load(ch);
        if (!job.then) start(job);
        else {
          const ticket=++revision;
          job.then(book=>{if (!disposed && revision===ticket) start(book);},
            ()=>{if (!disposed && revision===ticket) start(pageOnly(ch));});
        }
      }
      on(window,'popstate',()=>{voice.manual();restore(true);});
      on(window,'hashchange',()=>{
        if (!location.hash || history.state?.fy) return;
        restore(false);
      });
      on(window,'resize',()=>{align();if(zoomed)pan();});
      on(d,'visibilitychange',()=>{if (!d.hidden) align();});
      // 先让叶面有实际几何，再在同一任务内定位、测句卡，不给中间帧绘制机会。
      html.classList.remove('fy-jump');
      restore(false);
      // 12-18 访客走查：提示常驻，点过一次句子才收，以后不再出。12-25 起位置在顶栏下一行（原先压在底栏上方，挡原页下沿）
      if (get('yk_fy_stream_intro')!==1) {
        tip.textContent='点原页上的句子，看原文、读音、白话和出处；左右滑翻书。'+(current?.src?'“动读”＝朗读正文并逐句走框。':'');
        tip.hidden=false;
        tip.classList.add('fy-tip-stay');
      }
      if (navigator.serviceWorker && !navigator.serviceWorker.controller) {
        navigator.serviceWorker.ready.then(reg=>{
          const warm=()=>{if (readyBeforeControl.size && !disposed) {
            reg.active?.postMessage({type:'fy-prime',chapters:[...readyBeforeControl]});
            readyBeforeControl.clear();
          }};
          Promise.allSettled([...pending.values()]).then(warm);
        }).catch(()=>{});
      }
    }

    function reader() {
      const side=()=>desk || landscape.matches;
      const ch=volume.urls.get(path), chapter=volume.chapters[ch], sourceBook=readChapter(ch,d);
      const main = $('main.chapter'), article = $('article',main);
      const figure = $('figure.yuanwen'), quote = figure && $('blockquote',figure);
      if (!chapter.pages.length || !quote) {
        // 无图讲义在横屏也保留原文和所有控件，不生成空的查证图栏。
        body.classList.add('fy-shell');
        const title=add(create('p','fy-transcript-title',sourceBook.label+'　·　本章暂无原页'),article);
        article.prepend(title);
        saveProgress(path,sourceBook,chapter.leaves[0],0);
        keep.href=path;
        return;
      }
      const sentences = all('.ju[data-n]',quote);
      if (!sentences.length) {
        for (const line of sourceBook.lines) {
          const span=create('span','ju',line.text);
          span.id='s'+line.n;span.dataset.n=line.n;span.tabIndex=0;
          sentences.push(span);
        }
        const originalNodes=Array.from(quote.childNodes);
        quote.replaceChildren(...sentences);
        undo.push(()=>quote.replaceChildren(...originalNodes));
      }
      const data = sourceBook.lines.map(line=>line.info);
      const raw = sourceBook.scans.map(s=>s.a);
      // 与章相连的整页注文没有静态 SVG。
      for (let p=chapter.leaves.at(-1).pos+1;volume.pages[p]?.gap;p++) {
        const {src,w,h,pid}=volume.pages[p];
        const a=add(link('',src),$('.yypane',figure));
        a.className='yyp';a.dataset.p=pid;a.target='_blank';a.rel='noopener';
        const svg=d.createElementNS('http://www.w3.org/2000/svg','svg');
        const img=d.createElementNS(svg.namespaceURI,'image');
        svg.setAttribute('viewBox','0 0 '+w+' '+h);
        svg.setAttribute('aria-label','原页 '+pid);
        img.setAttribute('width',w);img.setAttribute('height',h);
        img.setAttribute('href',src);svg.append(img);a.append(svg);
        raw.push(a);
      }
      for (const el of all('.fy-wide',main)) move(el,create('template').content);
      const original = Array.from(article.children).filter(el=>!el.matches('.fy-preview'));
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

      // 原站事件留在原 SVG 上。暗边只按本页正文边界求，不依赖固定版心。
      function shade(sheet,w,frames,x0) {
        if (!frames.length) return;
        const right=Math.max(...frames.map(r=>+r.getAttribute('x') + +r.getAttribute('width')))-x0;
        const margin=+frames[0].getAttribute('width')*.15;
        if (right+margin>=w) return;
        const veil=create('i','fy-shade');
        veil.setAttribute('aria-hidden','true');
        veil.style.right='0';
        veil.style.width=100*(w-right-margin)/w+'%';
        sheet.append(veil);
      }
      const pages = raw.map((a,i) => {
        const leaf = create('div','fy-leaf'), paper = create('div','fy-paper');
        const svg = $('svg',a), img = $('image',svg);
        const view = svg.getAttribute('viewBox'), [x0,y0,w,h] = view.trim().split(/[\s,]+/).map(Number);
        const page=a.dataset.p, frames=all('rect.hl[data-s]',svg).filter(r=>/^\d+$/.test(r.dataset.s));
        const parts = new Map();
        track.append(leaf);
        leaf.append(paper);
        paper.style.setProperty('--ratio',String(w/h));
        move(a,paper);
        attr(a,'tabindex','-1');
        attr(a,'draggable','false');
        attr(svg,'style',svg.getAttribute('style') || '');
        if (!i) shade(paper,w,frames,x0);
        for (const r of frames) {
          const n = Number(r.dataset.s), more = parts.has(n);
          const btn = create('button','fy-target');
          btn.dataset.s = n;
          btn.setAttribute('aria-label','第 '+n+' 句，查看白话和注');
          if (more) { btn.tabIndex = -1; btn.setAttribute('aria-hidden','true'); }
          else parts.set(n,btn);
          const v = k => Number(r.getAttribute(k));
          Object.assign(btn.style,{left:(v('x')-x0)/w*100+'%',top:(v('y')-y0)/h*100+'%',
            width:v('width')/w*100+'%',height:v('height')/h*100+'%'});
          paper.append(btn);
          attr(r,'class',r.getAttribute('class'));
        }
        // 旧站朗读会推近 viewBox。保持页幅，只接收原时间轴的逐字标记。
        watch(svg,() => {
          if (svg.getAttribute('viewBox') !== view) svg.setAttribute('viewBox',view);
        },{attributes:true,attributeFilter:['viewBox']});
        undo.push(() => svg.setAttribute('viewBox',view));
        const scan=sourceBook.scans[i], pos=scan?.num || chapter.leaves.at(-1).pos+i-chapter.leaves.length+1;
        const layout={...volume.pages[pos],printed:sourceBook.printed,parts:scan?.parts||[],
          notes:scan?.notes||[],chars:scan?.chars||[]};
        return {a,svg,img,leaf,paper,page,frames,parts,w,h,pos,layout,spacer:create('div','fy-spacer')};
      });
      const end = create('div','fy-leaf fy-end');
      track.append(end);
      if (nextLink) move(nextLink,end);
      else if ($('#nextread')) move($('#nextread'),end);
      else end.append(link('返回书目',volume.root));

      const bookName=volume.name, edition=sourceBook.edition || '',title=sourceBook.label;
      const source=sourceBook.citation;
      const scrollName = source.match(/卷[一二三四五六七八九十]+/)?.[0] || '';
      const where = (source.match(/卷(?:[〇一二三四五六七八九十]+[上下]?|[上下])第[^[]+?(?=\[|$)/) || source.match(/卷[^[]+?(?=\[|$)/))?.[0] || '';
      const canonical=sourceBook.canonical;
      const pageTitle=[scrollName,title].filter(Boolean).join(' · ');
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
      header.append(back,pict('list','目录',menu,'fy-menu'),caption,mark,themeButton(),pict('expand','全屏',hide,'fy-expand'));
      const controls=add(create('div','fy-pages'),main);
      const before=pict('prev','上一页',()=>turn(index-1),'fy-prev');
      const detail=tool('','fy-detail',()=>picker.showModal(),'选择原页');
      const after=pict('next','下一页',()=>turn(index+1),'fy-next');
      const picker=add(create('dialog','fy-me fy-picker'));
      picker.setAttribute('aria-label','选择原页');
      picker.append(tool('关闭','',()=>picker.close()),create('h2','','原页'));
      pages.forEach((p,i)=>picker.append(tool(sheetLabel(p.page),'',()=>{picker.close();turn(i);})));
      if (nextLink) picker.append(link('下一章',nextLink.href));
      picker.append(tool('目录','',()=>{picker.close();menu();}));
      const promptLine=create('div','fy-prompt','轻点原句，查看释读');
      controls.append(promptLine,before,detail,after);
      const audio=$('.dztools .ldbtn:not(.kjslow)',figure);
      const playButtons=[];
      function playButton() {
        const b=pict('speaker','朗读',()=>audio?.click(),'fy-play');
        b.append(audio?'动读':'本章暂无朗读');
        b.disabled=!audio;
        playButtons.push(b);
        return b;
      }
      function syncPlay() {
        const active=audio?.getAttribute('aria-pressed')==='true';
        playButtons.forEach(b=>{
          b.lastChild.data=!audio?'本章暂无朗读':active?'暂停':'动读';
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
      if (audio && !sourceBook.t?.length) {
        const faint=()=>{for (const p of pages) for (const r of p.frames)
          r.classList.toggle('fy-speaking',audio.getAttribute('aria-pressed')==='true');};
        watch(audio,faint,{attributes:true,attributeFilter:['aria-pressed']});
        faint();
      }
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
      tabletTitle.append(create('strong','',title),create('small','',[edition,scrollName].filter(Boolean).join(' · ')));
      const duplicate=tool('复制出处','fy-tablet-copy',()=>copy('source'));
      duplicate.prepend(icon('copy'));
      controls.append(duplicate);
      const viewOriginal=tool('原页大图','fy-original',()=>{
        const p=pages[index] || pages[pages.length-1];
        wake(p.img);
        const a=all('figcaption a.pg',figure).find(a=>a.href===p.a.href);
        if (a) a.click();
        else {
          const direct=link('',p.a.href);direct.target='_blank';direct.rel='noopener';direct.click();
        }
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
      move($('.sec-互',article),panes[2]);  // 两书同收的诗：指路和异文放在注家栏末尾，不收进“更多”

      // 新页复用预排书目，旧查证台才读取同站首页补齐书目。
      const addresses=create('div','fy-addresses'), imageName=create('span'), focusLabel=create('span','fy-active');
      const originalLink=link('原图直链','');
      originalLink.target='_blank';
      originalLink.rel='noopener';
      if (desk) {
        if (bound) {
          $('.fy-search input',top).value=search.get('k') || '';
        } else {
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
            const rest=create('details','fy-allbooks'), sm=create('summary'), box=create('div');
            sm.append(create('b','','全部'),create('span','','书目 ▾'));rest.append(sm,box);
            all('#kjshu a[data-i]',template.content).forEach((a,i)=>{
              const url=a.getAttribute('href');
              if (!/^\/(?!\/)/.test(url)) return;
              const b=link('',url);
              b.append(create('b','',$('b',a).textContent),create('span','',$('small',a).textContent));
              if (path.startsWith(url)) b.setAttribute('aria-current','true');
              (i<6?shelf:box).append(b);
            });
            if (box.children.length) shelf.append(rest);
          }).catch(()=>{});
        }
        for (const a of all('nav > a:not(.nvbk):not([href="/kaifang.html"])',top)) move(a,more);
        const group=add(create('div','fy-work-title'),article);
        const chName=(()=>{const h=document.querySelector('h1');if(!h)return '';const c=h.cloneNode(true);const no=c.querySelector('.no');if(no)no.remove();return c.textContent.trim().replace(/^[\u4dc0-\u4dff] /,'')})();
        group.append(create('b','','引文核对 · '+title+(chName&&title.indexOf(chName)<0?'　'+chName:'')),create('span','',where));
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
          imageName.textContent='原页大图 · '+new URL(p.a.href).pathname.split('/').at(-1)+'（'+p.w+' × '+p.h+' px）';
          focusLabel.textContent=pages[index]?p.parts.size?'当前朱框 · 第 '+chosen+' 句':'注文':'下一章';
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
        if (p>=0) turn(p);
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
      for (const el of all('img[loading=lazy][src]',article)) if (sourceBook.scans.some(s=>s.src===el.src)) park(el,'src');
      on(d,'click',e=>{
        const a=e.target.closest?.('a.pg:not([data-k])');
        if (!a) return;
        const p=pages.find(o=>o.a.href.split('?')[0]===a.href.split('?')[0]);
        if (p) wake(p.img);
      },true);

      function remember() {
        const real=Math.min(index,pages.length-1);
        saveProgress(path,sourceBook,volume.pages[pages[real].pos],real);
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
          if (!p.parts.has(chosen)) {
            const last=pages.slice(0,i).reverse().find(q=>q.parts.size)?.frames.at(-1);
            chosen=p.parts.keys().next().value || Number(last?.dataset.s) || 1;
          }
        }
        before.disabled=!i;
        after.disabled=!p;
        after.setAttribute('aria-label',i===pages.length-1?'下一章入口':'下一页');
        detail.replaceChildren(create('span','',p?sheetLabel(p.page):'返回原页'),icon('down'));
        if (pages.length>1 && p) detail.append(create('small','',(i+1)+' / '+pages.length));
        if (!p) quiet(false);
        for (const [k,v] of pages.entries()) {
          v.leaf.inert=k!==index;
          if (Math.abs(k-index)>2) {
            park(v.img,'href');
            if (v.leaf.parentNode===track) v.leaf.replaceWith(v.spacer);
          } else {
            if (v.spacer.parentNode===track) v.spacer.replaceWith(v.leaf);
            wake(v.img);
          }
        }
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
        if (t) return Number(t.dataset.s) || 0;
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
        if (!n && !magnified && which>=0 && e.detail) {
          const {layout,paper}=pages[which],r=paper.getBoundingClientRect();
          const u=(x-r.left)*layout.w/r.width,v=(y-r.top)*layout.h/r.height;
          const prev=pages.slice(0,which).reverse().find(p=>p.layout.parts.length)?.layout.parts.at(-1);
          const note=layout.notes.find(q=>u>=q.x && u<=q.x+q.w && v>=q.y && v<=q.y+q.h);
          const owner=note ? {n:sentences.length} : noteAt(layout,prev,u,v);
          if (owner) {
            clearTimeout(timer);tap=0;
            chosen=owner.n;full=false;open(2);reveal(notes);return;
          }
        }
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
      const target=destination();
      const savedIndex=pages.findIndex(p=>p.pos===savedPage(ch).pos);
      const guide=!desk && !location.hash && !search.has('k') && get('yk_fy_intro')!==1;
      const initial=target ? matchSentence(target) : 1;
      const start=target || guide ? pages.findIndex(p=>p.parts.has(initial)) : savedIndex;
      index=Number.isInteger(start) && pages[start] ? start : 0;
      pages.forEach((p,i)=>{if(i!==index) park(p.img,'href');});
      chosen=pages[index].parts.keys().next().value || 1;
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
        if (desk!==desktop()) return;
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
  let mode;
  const portrait=()=>read && small.matches && !landscape.matches;
  const desktop=()=>!small.matches || (!home && horizontalDesk.matches);
  function fallback() {
    read=false;
    html.classList.remove('fy-js','fy-jump');
    stop?.();
    sync();
  }
  function sync() {
    const next=stamped && !read ? 'shell' : (read?'read':'shell')+(portrait()?'stream':desktop()?'desk':'small');
    if (stop && mode===next) {syncParallel?.();return;}
    if (stop && read && location.pathname!==path && syncParallel) {
      syncParallel();
      return;
    }
    stop?.();
    mode=next;
    try {mount();}
    catch (e) {
      if (read) fallback();
      else {stop?.();console.error(e);}
    }
  }
  if (!stamped || bound) {
    for (const query of [landscape,small,horizontalDesk]) query.addEventListener('change',sync);
  }
  sync();
  prime();
  if (candidate && (!stamped || bound && html.classList.contains('fy-js'))) {
    const controller=new AbortController();
    let done=false;
    function fail() {
      if (done) return;
      done=true;
      clearTimeout(timer);
      controller.abort();
      fallback();
    }
    const timer=setTimeout(fail,12000);
    async function enable() {
      try {
        const r=await fetch('/data/fy/'+bookKey+'.json',{credentials:'same-origin',signal:controller.signal});
        if (!r.ok) throw Error();
        const raw=await r.text();
        if (done || bound && !html.classList.contains('fy-js')) return;
        volume=catalogue(JSON.parse(raw));
        read=true;
        sync();
        if (read && bound) {
          body.setAttribute('data-fy-ready','');
          html.classList.remove('fy-jump');
        }
        done=true;
        clearTimeout(timer);
      } catch {fail();}
    }
    enable();
  } else if (bound) html.classList.remove('fy-js','fy-jump');
})();
