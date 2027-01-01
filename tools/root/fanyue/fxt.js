/* 分享图：竖屏释读卡“分享”一栏用到时才载入。把当前这一句连同它所在的原页画成一张图，带二维码。 */
(() => {
  'use strict';
  const W=1080, PAD=76, INK='#22231f', SUB='#5b5c53', RED='#a8311c', PAPER='#f2f1ea', BAND='#dedbd0';
  const has=s=>typeof s==='string' && s.trim();
  const script=src=>new Promise((ok,no)=>{
    const s=document.createElement('script');
    s.src=src;s.onload=ok;s.onerror=no;document.head.append(s);
  });
  const picture=(src,cross)=>new Promise((ok,no)=>{
    const m=new Image();
    if (cross) m.crossOrigin='anonymous';
    m.onload=()=>ok(m);m.onerror=no;m.src=src;
  });
  // 页面上的原页不是跨域方式取的，浏览器里存的那份画不进画布；取不到就换个网址重取一次。
  const scanImage=src=>picture(src,true).catch(()=>picture(src+(src.includes('?')?'&':'?')+'fx=1',true));
  const wait=(job,ms)=>Promise.race([job,new Promise(ok=>setTimeout(ok,ms))]);
  const han=/\p{Unified_Ideograph}|[豈-﫿]/u, tail=/[，。；：？！、”’」』）》〉,.;:?!]/;

  // 一字一格：带拼音时按字与拼音里较宽的排；标点不落行首。
  function rows(c,cells,width) {
    const out=[[]];
    let x=0;
    for (const cell of cells) {
      const last=out.at(-1);
      if (x+cell.w>width && last.length && !tail.test(cell.t)) {
        out.push([]);x=0;
      }
      out.at(-1).push({...cell,x});
      x+=cell.w;
    }
    return out;
  }
  // 行数不变的前提下把版心收窄，免得末行只剩一两个字
  function even(c,cells,width) {
    const full=rows(c,cells,width);
    if (full.length<2) return full;
    // 两行放得下的，先找标点处断开，断得最匀的那一处
    if (full.length===2) {
      let best, widest=Infinity;
      for (let i=1;i<cells.length;i++) {
        if (!/[，。；：？！”]/.test(cells[i-1].t) || tail.test(cells[i].t)) continue;
        const sum=a=>a.reduce((n,q)=>n+q.w,0), w=Math.max(sum(cells.slice(0,i)),sum(cells.slice(i)));
        if (w<=width && w<widest) {widest=w;best=i;}
      }
      if (best) return [...rows(c,cells.slice(0,best),width),...rows(c,cells.slice(best),width)];
    }
    let lo=width/2, hi=width;
    while (hi-lo>6) {
      const mid=(lo+hi)/2;
      if (rows(c,cells,mid).length>full.length) lo=mid; else hi=mid;
    }
    return rows(c,cells,hi);
  }
  function cellsOf(c,text,size,family,py,sans) {
    let i=0;
    return Array.from(text).map(t=>{
      c.font='700 '+size+'px '+family;
      let w=c.measureText(t).width, p='';
      if (py && han.test(t)) {
        p=py[i++]?.[0] || '';
        c.font='400 '+Math.round(size*.42)+'px '+sans;
        w=Math.max(w+size*.08,c.measureText(p).width+size*.16);
      }
      return {t,p,w};
    });
  }

  window.ykShareImage=async function(o) {
    const css=getComputedStyle(document.body), family=css.getPropertyValue('--yk-serif').trim() || 'serif';
    const sans=css.getPropertyValue('--yk-sans').trim() || 'sans-serif';
    const words=o.text+(o.bh||'')+o.label+o.source+'一孔录扫码翻到这一页原书点一句看白话与注从《论语》开始对着原页读经典白话·、';
    const [im,seal]=await Promise.all([
      o.scan ? scanImage(o.scan.src) : null,
      picture('/assets/seal-180.png').catch(()=>null),
      window.qrcode ? 0 : script('/assets/qrcode.js'),
      document.fonts ? wait(Promise.all(['700 60px ','400 30px '].map(f=>document.fonts.load(f+family,words).catch(()=>{}))),2500) : 0
    ]);
    const probe=document.createElement('canvas').getContext('2d');
    const inner=W-PAD*2, count=Array.from(o.text).length;
    // 原文：短句放大并注音，长句缩小，一字不删，放不下就把图加长
    const pinyin=count<=36 && o.py?.length && o.py.some(p=>p?.[0]);
    const sizes=pinyin?[68,60,54,48]:[60,54,48,42,38,34];
    let size, main;
    for (size of sizes) {
      main=even(probe,cellsOf(probe,o.text,size,family,pinyin&&o.py,sans),inner);
      if (main.length<=(size>50?2:size>40?4:6)) break;
    }
    const step=size*(pinyin?1.95:1.5);
    const small=30, sub=has(o.bh)?rows(probe,cellsOf(probe,o.bh.trim(),small,family),inner):[];
    const bandH=o.scan?820:0;
    const textY=bandH+(o.scan?56:90), headH=44;
    const bhY=textY+headH+main.length*step+18;
    const footY=bhY+(sub.length?sub.length*small*1.6+22:0)+10;
    const H=Math.max(o.scan?1440:1080,Math.ceil(footY+250));
    const cv=document.createElement('canvas');
    cv.width=W;cv.height=H;
    const c=cv.getContext('2d');
    c.fillStyle=PAPER;c.fillRect(0,0,W,H);
    c.textBaseline='alphabetic';

    if (im) {
      const {w,h,boxes}=o.scan, k=im.naturalWidth/w, ky=im.naturalHeight/h;
      const x0=Math.min(...boxes.map(b=>b[0])), x1=Math.max(...boxes.map(b=>b[0]+b[2]));
      const y0=Math.min(...boxes.map(b=>b[1])), y1=Math.max(...boxes.map(b=>b[1]+b[3]));
      // 取景：框住整句，四边留出邻行；至少取页宽的六成，看得出是一页书
      let vw=Math.max((x1-x0)*1.5,w*.6), vh=vw*bandH/W;
      if (vh<(y1-y0)*1.1) {vh=(y1-y0)*1.1;vw=vh*W/bandH;}
      if (vh>h) {vh=h;vw=vh*W/bandH;}
      if (vw>w) vw=w;
      const vx=Math.max(0,Math.min(w-vw,(x0+x1-vw)/2)), vy=Math.max(0,Math.min(h-vh,(y0+y1-vh)/2));
      const s=Math.min(W/vw,bandH/vh), dw=vw*s, dh=vh*s, dx=(W-dw)/2, dy=(bandH-dh)/2;
      c.fillStyle=BAND;c.fillRect(0,0,W,bandH);
      c.save();
      c.beginPath();c.rect(0,0,W,bandH);c.clip();
      if (dw<W-2) {c.shadowColor='rgba(30,26,19,.28)';c.shadowBlur=26;c.fillStyle='#fff';c.fillRect(dx,dy,dw,dh);c.shadowColor='transparent';}
      c.drawImage(im,vx*k,vy*ky,vw*k,vh*ky,dx,dy,dw,dh);
      c.strokeStyle=RED;c.lineWidth=5;c.lineJoin='round';
      for (const [x,y,bw,bh] of boxes) c.strokeRect(dx+(x-vx)*s,dy+(y-vy)*s,bw*s,bh*s);
      c.restore();
      c.fillStyle=INK;c.fillRect(0,bandH,W,2);
    }

    let y=textY+20;
    c.fillStyle=RED;c.font='700 30px '+family;c.fillText(o.label,PAD,y);
    y=textY+headH;
    const draw=(line,top,px,weight,colour)=>{
      for (const q of line) {
        c.font=weight+' '+px+'px '+family;c.fillStyle=colour;
        const gw=c.measureText(q.t).width;
        c.fillText(q.t,PAD+q.x+(q.p?(q.w-gw)/2:0),top);
        if (q.p) {
          c.font='400 '+Math.round(px*.42)+'px '+sans;c.fillStyle=SUB;
          c.fillText(q.p,PAD+q.x+(q.w-c.measureText(q.p).width)/2,top-px*1.02);
        }
      }
    };
    main.forEach((line,i)=>draw(line,y+i*step+size*(pinyin?1.5:1.05),size,700,INK));
    sub.forEach((line,i)=>draw(line,bhY+20+(i+.8)*small*1.6,small,400,SUB));

    // 页脚：左边一孔印与来读的话，右边二维码，最下一行写底本
    const fy=H-226;
    c.fillStyle='#c8c8be';c.fillRect(PAD,fy,inner,2);
    const q=window.qrcode(0,'M');
    q.addData(o.url);q.make();
    const n=q.getModuleCount(), cs=Math.floor(168/n), qs=cs*n, qx=W-PAD-qs-10, qy=fy+24;
    c.fillStyle='#fff';c.fillRect(qx-10,qy-10,qs+20,qs+20);
    c.fillStyle='#111';
    for (let r=0;r<n;r++) for (let j=0;j<n;j++) if (q.isDark(r,j)) c.fillRect(qx+j*cs,qy+r*cs,cs,cs);
    if (seal) c.drawImage(seal,PAD,fy+30,88,88);
    c.fillStyle=INK;c.font='700 36px '+family;c.fillText(o.scan?'扫码，翻到这一页原书':'扫码，来读这一句',PAD+108,fy+68);
    c.fillStyle=SUB;c.font='400 25px '+family;c.fillText('点一句，看白话与注 · 一孔录',PAD+108,fy+108);
    const room=qx-30-PAD;
    let px=21, src=rows(c,cellsOf(c,o.source,px,family),room);
    if (src.length>2) {px=18;src=rows(c,cellsOf(c,o.source,px,family),room);}
    src.forEach((line,i)=>draw(line,fy+152+i*px*1.45,px,400,SUB));
    return cv;
  };
})();
