(function(){var B=document.querySelector('.sharebox');if(!B)return;var D=JSON.parse(B.querySelector('.shdata').textContent),T=D.t,P=B.querySelector('.shpanel'),btn=B.querySelector('.shbtn');
var HT=document.documentElement.lang==='zh-Hant';function QQ(t){return HT?String(t).replace(/“/g,'「').replace(/”/g,'」').replace(/‘/g,'『').replace(/’/g,'』'):t}
var txt=D.h+'「'+QQ(D.y.length>40?D.y.slice(0,40)+'……':D.y)+'」';
var SY=P.querySelector('[data-p=sys]');if(SY&&navigator.share&&/Mobi|Android|iPhone|iPad/.test(navigator.userAgent))SY.hidden=false;var MS=P.querySelector('[data-p=ms]');if(MS&&!/Mobi|Android|iPhone|iPad/.test(navigator.userAgent))MS.hidden=true;btn.addEventListener('click',function(){P.hidden=!P.hidden});document.addEventListener('click',function(e){if(!P.hidden&&!B.contains(e.target))P.hidden=true});document.addEventListener('keydown',function(e){if(e.key==='Escape')P.hidden=true});
var E=encodeURIComponent,U={weibo:'https://service.weibo.com/share/share.php?url='+E(D.u)+'&title='+E(txt+' — 一孔錄'),x:'https://x.com/intent/post?url='+E(D.u)+'&text='+E(txt),fb:'https://www.facebook.com/sharer/sharer.php?u='+E(D.u),tg:'https://t.me/share/url?url='+E(D.u)+'&text='+E(txt),wa:'https://wa.me/?text='+E(txt+' '+D.u),line:'https://social-plugins.line.me/lineit/share?url='+E(D.u),threads:'https://www.threads.net/intent/post?text='+E(txt+' '+D.u),reddit:'https://www.reddit.com/submit?url='+E(D.u)+'&title='+E(txt),vk:'https://vk.com/share.php?url='+E(D.u)+'&title='+E(txt),ms:'fb-messenger://share/?link='+E(D.u)};
P.addEventListener('click',function(e){var b=e.target.closest('button');if(!b)return;var k=b.dataset.p;if(window.yklReset)window.yklReset();
if(k==='copy'){var done=function(){var o=b.textContent;b.textContent=T.ok;setTimeout(function(){b.textContent=o},1400)};if(navigator.clipboard)navigator.clipboard.writeText(txt+' '+D.u).then(done,function(){prompt('',D.u)});else prompt('',D.u);return}
if(k==='card'||k==='wx'){P.hidden=true;if(window.ykPick)window.ykPick('yy');else card();return}if(k==='sys'){P.hidden=true;navigator.share({title:D.h+' · 一孔錄',text:txt,url:D.u}).catch(function(){});return}if(k==='ms'){location.href=U.ms;return}if(U[k])window.open(U[k],'_blank','noopener,width=640,height=560')});
function qr(cb){if(window.qrcode){cb();return}var s=document.createElement('script');s.src='/assets/qrcode.js';s.onload=cb;document.head.appendChild(s)}
function wrap(c,t,w){t=QQ(t);var L=[],cur='';for(var i=0;i<t.length;i++){var ch=t[i];if(c.measureText(cur+ch).width>w&&cur){if('，。；：？！、”’」』）,.;:?!'.indexOf(ch)>=0){cur+=ch;L.push(cur);cur='';continue}L.push(cur);cur=ch}else cur+=ch}if(cur)L.push(cur);return L}
function wrapW(c,t,w){var ws=t.split(/(\s+)/),L=[],cur='';ws.forEach(function(x){if(c.measureText(cur+x).width>w&&cur.trim()){L.push(cur.trim());cur=x.trim()}else cur+=x});if(cur.trim())L.push(cur.trim());return L}
function rili(){try{var R=X3.rl,now=new Date(),y=now.getFullYear(),m=now.getMonth()+1,d=now.getDate();
function dd(Y,i){var s=R.jt[Y];return s?s.charCodeAt(i)-48:0}
var idx=-1,sy=y,sm,sd;for(var i=23;i>=0;i--){var mo=1+(i>>1),dy=dd(y,i);if(!dy)return null;if(mo<m||(mo===m&&dy<=d)){idx=i;sm=mo;sd=dy;break}}
if(idx<0){sy=y-1;idx=23;sm=12;sd=dd(sy,23);if(!sd)return null}
var k=Math.round((new Date(y,m-1,d)-new Date(sy,sm-1,sd))/864e5),h=Math.min(2,Math.floor(k/5));
var lp='';try{var o={};new Intl.DateTimeFormat('zh-CN-u-ca-chinese',{year:'numeric',month:'numeric',day:'numeric'}).formatToParts(now).forEach(function(p){o[p.type]=p.value});var ms=(o.month||'').replace(/^閏|bis$/g,'').replace(/月$/,''),CM=['正','二','三','四','五','六','七','八','九','十','十一','十二'],lm=/^\d+$/.test(ms)?parseInt(ms,10):CM.indexOf(ms)+1,ry=parseInt(o.relatedYear||o.year,10),ld=parseInt((o.day||'').replace(/\D/g,''),10),N='一二三四五六七八九十';
if(lm&&ld){var yn=(o.yearName||'').replace(/年$/,'')||(ry>0?'甲乙丙丁戊己庚辛壬癸'[(ry-4)%10]+'子丑寅卯辰巳午未申酉戌亥'[(ry-4)%12]:''),MN=['正','二','三','四','五','六','七','八','九','十','冬','臘'][lm-1]+'月',DN=ld<=10?'初'+N[ld-1]:ld<20?'十'+N[ld-11]:ld===20?'二十':ld<30?'廿'+N[ld-21]:'三十';lp='農曆'+(/^[一-鿿]{2}$/.test(yn)?yn+'年':'')+(/閏|bis/.test(o.month)?'閏':'')+MN+DN}}catch(e){}
return{big:m+'月'+d+'日',wk:y+'年 · 星期'+'日一二三四五六'[now.getDay()]+(lp?' · '+lp:''),jq:(k===0?'今日'+R.jn[idx]:R.jn[idx]+'後第'+k+'天')+' · '+R.hou[idx*3+h]}}catch(e){return null}}
var X3=JSON.parse(B.querySelector('.shtri').textContent);
var O0={y:X3.y,en:X3.en,ja:X3.ja,u:D.u};window.yklReset=function(){if(window.ykKn0!==undefined)D.kn=window.ykKn0;X3.y=O0.y;X3.en=O0.en;X3.ja=O0.ja;D.u=O0.u;X3.n=0};window.yklCard=function(o){if(o.y){X3.y=o.y;X3.en='';X3.ja=''}if(o.u)D.u=o.u;X3.n=o.n||0;card()};
function card(){var F='"Noto Serif SC","Noto Serif JP","Noto Serif",serif',RL=rili(),all=X3.h+X3.y+X3.en+X3.ja+'一孔錄從《論語》開始 · 對著原頁讀經典掃碼讀懂這一章'+(RL?RL.big+RL.wk+RL.jq:'');
Promise.all(['900 72px '+F,'700 60px '+F,'400 30px '+F].map(function(f){return document.fonts?document.fonts.load(f,all).catch(function(){}):0})).then(function(){qr(draw)})
var MAXH=1400,AR=888/1400;function segs(n){var R=[];document.querySelectorAll('.yuanwen.dz .yyp').forEach(function(a){var sv=a.querySelector('svg'),im=a.querySelector('image');if(!sv||!im)return;var rs=[].slice.call(a.querySelectorAll('rect.hl')).filter(function(r){return !n||r.dataset.s==n});if(!rs.length)return;
var vb=sv._vb0||sv.getAttribute('viewBox').split(/\s+/).map(Number),pw=+im.getAttribute('width'),x0=1e9,x1=0,cw=0;rs.forEach(function(r){var x=+r.getAttribute('x'),w=+r.getAttribute('width');x0=Math.min(x0,x);x1=Math.max(x1,x+w);cw=Math.max(cw,w)});
var pad=cw*0.55,minw=cw*4.2;x0-=pad;x1+=pad;if(x1-x0<minw){var m=(x0+x1)/2;x0=m-minw/2;x1=m+minw/2}x0=Math.max(0,x0);x1=Math.min(pw,x1);
R.push({src:im.getAttribute('href'),pw:pw,x0:x0,x1:x1,y0:vb[1],y1:vb[1]+vb[3],p:+a.dataset.p.slice(1),hl:rs.map(function(r){return['x','y','width','height'].map(function(k){return +r.getAttribute(k)})})})});
var th=0,tw=0;R.forEach(function(g){th=Math.max(th,g.y1-g.y0);tw+=g.x1-g.x0});var need=th*AR-tw;if(R.length&&need>0){R.forEach(function(g){var e=need/R.length/2,a=g.x0-e,b=g.x1+e;if(a<0){b-=a;a=0}if(b>g.pw){a-=b-g.pw;b=g.pw}g.x0=Math.max(0,a);g.x1=b})}return R}
function draw(){var W=1080,SG=segs(X3.n),ims=SG.map(function(g){return new Promise(function(ok){var m=new Image();m.crossOrigin='anonymous';m.onload=function(){g.im=m;ok()};m.onerror=function(){ok()};m.src=g.src})});Promise.all(ims).then(function(){SG=SG.filter(function(g){return g.im});draw2(W,SG)})}
function draw2(W,SG){var M0=document.createElement('canvas').getContext('2d'),RL=rili();
var top=RL?286:250,y0=top+58+30,CF=[[60,30,28],[54,28,26],[50,27,25],[46,26,24],[42,25,23],[38,23,22],[34,21,20]],cf,L1,L2,L3;
function H3(cf,a,b,j){return a.length*cf[0]*1.45+34+(b.length?b.length*cf[1]*1.5+18:0)+j.length*cf[2]*1.6}
for(var i=0;i<CF.length;i++){cf=CF[i];M0.font='700 '+cf[0]+'px '+F;L1=wrap(M0,X3.y,W-192);M0.font='400 '+cf[1]+'px '+F;L2=X3.en?wrapW(M0,X3.en,W-192):[];M0.font='400 '+cf[2]+'px '+F;L3=X3.ja?wrap(M0,X3.ja,W-192):[];if(H3(cf,L1,L2,L3)<=900)break}
var yT=y0+H3(cf,L1,L2,L3),sc=0,sw=0,sh=0,GAP=14;
if(SG.length){var tw=0,th=0;SG.forEach(function(g){tw+=g.x1-g.x0;th=Math.max(th,g.y1-g.y0)});tw+=GAP*(SG.length-1);sc=Math.min((W-192)/tw,MAXH/th);sw=tw*sc;sh=th*sc}
var yS=yT+36,H=Math.round((SG.length?yS+sh+64:yT)+330);
var cv=document.createElement('canvas');cv.width=W;cv.height=H;var c=cv.getContext('2d');
c.fillStyle='#F2F1EA';c.fillRect(0,0,W,H);c.strokeStyle='#23503F';c.lineWidth=3;c.strokeRect(40,40,W-80,H-80);c.strokeStyle='rgba(35,80,63,.25)';c.lineWidth=1;c.strokeRect(52,52,W-104,H-104);if(window.ykTex)window.ykTex(c,W,H);
var seal=new Image();seal.onload=function(){c.drawImage(seal,96,100,72,72);rest()};seal.onerror=rest;seal.src='/assets/seal-180.png';
function rest(){c.textBaseline='middle';c.fillStyle='#1E2A25';c.font='900 44px '+F;c.fillText('一孔錄',186,126);c.fillStyle='#6E6A60';c.font='400 24px '+F;c.fillText('從《論語》開始 · 對著原頁讀經典',188,164);
c.textBaseline='alphabetic';
if(RL){c.textAlign='right';c.fillStyle='#23503F';c.font='900 76px '+F;c.fillText(RL.big,W-96,160);c.fillStyle='#6E6A60';c.font='400 24px '+F;c.fillText(RL.wk,W-96,202);c.fillStyle='#8A5A2C';c.font='700 30px '+F;c.fillText(RL.jq,W-96,246);c.textAlign='left'}
c.fillStyle='rgba(35,80,63,.3)';c.fillRect(96,top,W-192,1);
c.fillStyle='#8A5A2C';c.font='400 28px '+F;c.fillText(X3.h,96,top+58);
var y=y0;c.fillStyle='#1E2A25';c.font='700 '+cf[0]+'px '+F;L1.forEach(function(l){c.fillText(l,96,y+cf[0]*0.95);y+=cf[0]*1.45});
y+=8;c.fillStyle='#23503F';c.fillRect(96,y,64,4);y+=26;
c.fillStyle='#4A4840';c.font='400 '+cf[1]+'px '+F;L2.forEach(function(l){c.fillText(l,96,y+cf[1]*0.95);y+=cf[1]*1.5});if(L2.length)y+=18;
c.font='400 '+cf[2]+'px '+F;L3.forEach(function(l){c.fillText(l,96,y+cf[2]*0.95);y+=cf[2]*1.6});
if(SG.length){var x=(W+sw)/2;c.fillStyle='#fff';c.fillRect((W-sw)/2-10,yS-10,sw+20,sh+20);
SG.forEach(function(g,k){var k2=g.im.naturalWidth/g.pw,gw=(g.x1-g.x0)*sc,gh=(g.y1-g.y0)*sc;x-=gw;c.drawImage(g.im,g.x0*k2,g.y0*k2,(g.x1-g.x0)*k2,(g.y1-g.y0)*k2,x,yS,gw,gh);
c.strokeStyle='rgba(176,58,46,.85)';c.lineWidth=3;g.hl.forEach(function(r){c.strokeRect(x+(r[0]-g.x0)*sc,yS+(r[1]-g.y0)*sc,r[2]*sc,r[3]*sc)});
if(k<SG.length-1){x-=GAP*sc;c.fillStyle='#F2F1EA';c.fillRect(x,yS-10,GAP*sc,sh+20)}});
c.strokeStyle='rgba(35,80,63,.35)';c.lineWidth=1;c.strokeRect((W-sw)/2-10,yS-10,sw+20,sh+20);
var ps=SG.map(function(g){return g.p}),pl=ps[0]+(ps.length>1?'—'+ps[ps.length-1]:'');c.fillStyle='#6E6A60';c.font='400 22px '+F;c.textAlign='center';c.fillText((D.src2||'朱熹《論語集註》（《四部備要》本）')+'原頁 '+pl+(ps.length>1?' · 自右向左接讀':''),W/2,yS+sh+44);c.textAlign='left'}
var q=qrcode(0,'M');q.addData(D.u);q.make();var n=q.getModuleCount(),cs=Math.floor(190/n),qs=cs*n,qx=W-96-qs,qy=H-96-qs;c.fillStyle='#fff';c.fillRect(qx-12,qy-12,qs+24,qs+24);c.fillStyle='#1E2A25';for(var r=0;r<n;r++)for(var k=0;k<n;k++)if(q.isDark(r,k))c.fillRect(qx+k*cs,qy+r*cs,cs,cs);
c.fillStyle='#23503F';c.font='700 30px '+F;c.fillText('掃碼讀懂這一章',96,H-150);c.fillStyle='#6E6A60';c.font='400 24px '+F;c.fillText(D.u.replace(/^https:\/\//,'').replace(/\.html$/,''),96,H-108);
show(cv)}}}
function show(cv){var M=document.createElement('div');M.className='shmodal';var url=cv.toDataURL('image/png');var fn='yikonglu-'+location.pathname.replace(/[\/]+/g,'-').replace(/^-|\.html$/g,'')+'.png';
M.innerHTML='<div class="shm"><img alt=""><p class="note"></p><div class="shmb"><a class="btn" download></a><button type="button" class="btn ghost snd" hidden></button><button type="button" class="btn ghost cls"></button></div></div>';
M.querySelector('img').src=url;M.querySelector('.note').textContent=T.tip;var a=M.querySelector('a');a.href=url;a.download=fn;a.textContent=T.save;M.querySelector('.cls').textContent=T.close;
var sb=M.querySelector('.snd');sb.textContent=T.send;var ua=navigator.userAgent,ios=/iPhone|iPad|iPod/.test(ua)||(/Macintosh/.test(ua)&&navigator.maxTouchPoints>1),inapp=/MicroMessenger|Weibo|QQ\/|xhs|discover|Line\/|FBAN|FBAV|Instagram|DingTalk|AlipayClient/i.test(ua),nt=M.querySelector('.note');
cv.toBlob(function(bl){var f=null;try{f=new File([bl],fn,{type:'image/png'})}catch(e){}var cs=!!(f&&navigator.canShare&&navigator.canShare({files:[f]}));try{a.href=URL.createObjectURL(bl)}catch(e){}
if(cs){sb.hidden=false;sb.onclick=function(){navigator.share({files:[f],text:txt+' '+D.u}).catch(function(){})}}
a.onclick=function(e){if(inapp||(ios&&!cs)){e.preventDefault();nt.textContent=T.hold;nt.classList.add('hl');return}if(ios&&cs){e.preventDefault();navigator.share({files:[f]}).catch(function(){})}}});
M.addEventListener('click',function(e){if(e.target===M||e.target.closest('.cls'))M.remove()});document.body.appendChild(M)}
var ZH=/^zh/.test(document.documentElement.lang||'');
var I=(function(){try{var e=document.querySelector('.sharebox .shi');return e?JSON.parse(e.textContent):{}}catch(e){return {}}})();
if(ZH||I.on){(function(){
var F='"Noto Serif SC","Noto Serif JP","Noto Serif KR","Noto Serif",serif',W=1080,H=1350,KIND='yy',CN=D.c||'',TOTAL=D.tot||498,BK=D.bk||'論語',SRC=D.src||'朱熹《論語集註》四部備要本',PF=D.pf||'';
var TABS=[];
function RD(){try{return JSON.parse(localStorage.getItem('yk_rd')||'[]')||[]}catch(e){return []}}
function WR(a){try{localStorage.setItem('yk_rd',JSON.stringify(a))}catch(e){}}
function today(){var t=new Date();return t.getFullYear()+'-'+('0'+(t.getMonth()+1)).slice(-2)+'-'+('0'+t.getDate()).slice(-2)}
function sents0(){return [].slice.call(document.querySelectorAll('.yuanwen blockquote .ju')).map(function(s){return s.textContent})}
var YY=D.yt||D.y,HZ=null;function hz(s){if(!D.yt||!s||D.yt.indexOf(s)>=0)return s;var i=D.y.indexOf(s);if(i>=0&&D.y.length===D.yt.length)return D.yt.substr(i,s.length);if(!HZ){HZ={};if(D.y.length===D.yt.length)for(var k=0;k<D.y.length;k++)if(!HZ[D.y[k]])HZ[D.y[k]]=D.yt[k]}return s.replace(/[\s\S]/g,function(c){return HZ[c]||c})}
function sents(){return sents0().map(hz)}
function rows(){try{var z=document.querySelector('.zjdata');return z?JSON.parse(z.textContent):[]}catch(e){return []}}
function strip(t){return t.replace(/^[^，。：；？！]{1,8}(曰|問|對曰|問曰)：/,'')}
function keyIdx(){var S=sents0(),k=D.kn;if(typeof k==='number'&&S[k-1])return k;if(typeof k==='string'){var k2=hz(k);for(var i=0;i<S.length;i++)if(S[i].indexOf(k)>=0||S[i].indexOf(k2)>=0)return i+1}
  for(var j=0;j<S.length;j++)if(strip(S[j]).replace(/[，。；：？！、“”‘’「」]/g,'').length>=4&&!(j<S.length-1&&/^[^，。：]{1,8}(問|請|請)[^，。：]{0,6}[。？]$/.test(S[j])))return j+1;return 1}
function bhAll(){var p=document.querySelector('.sec-白 p');return p?p.textContent.trim():''}
function keyBh(kn){var R=rows(),b=(R[kn-1]||{}).bh||'',S=sents();if(b)return b;var a=bhAll();if(S.length===1||a.length<=48)return a;return ''}
function fit(c,t,w,sizes,maxH,lh,weight){for(var i=0;i<sizes.length;i++){c.font=(weight||700)+' '+sizes[i]+'px '+F;var L=wrap(c,t,w);if(L.length*sizes[i]*lh<=maxH)return{s:sizes[i],L:L}}c.font=(weight||700)+' '+sizes[sizes.length-1]+'px '+F;return{s:sizes[sizes.length-1],L:wrap(c,t,w)}}
function frame(c){c.fillStyle='#F2F1EA';c.fillRect(0,0,W,H);c.strokeStyle='#23503F';c.lineWidth=2;c.strokeRect(29,29,W-58,H-58)}
function foot(c,seal,label,url){var y=H-76;if(seal)c.drawImage(seal,84,y-64,64,64);c.textBaseline='alphabetic';c.fillStyle='#23503F';c.font='700 34px '+F;c.fillText('一孔錄',164,y-30);c.fillStyle='#8A5A2C';c.font='400 22px '+F;c.fillText('從《論語》開始 · 對著原頁讀經典',164,y);
  var q=qrcode(0,'M');q.addData(url);q.make();var n=q.getModuleCount(),cs=Math.max(2,Math.floor(150/n)),qs=cs*n,qx=W-84-qs,qy=y-qs;c.fillStyle='#fff';c.fillRect(qx-8,qy-8,qs+16,qs+16);c.strokeStyle='#ccc';c.lineWidth=1;c.strokeRect(qx-8.5,qy-8.5,qs+17,qs+17);c.fillStyle='#1E2A25';
  for(var r=0;r<n;r++)for(var k=0;k<n;k++)if(q.isDark(r,k))c.fillRect(qx+k*cs,qy+r*cs,cs,cs);
  c.textAlign='right';c.fillStyle='#23503F';c.font='700 26px '+F;c.fillText(label,qx-30,y-46);c.fillStyle='#999';c.font='400 21px '+F;c.fillText(D.u.replace(/^https:\/\//,'').replace(/\.html$/,''),qx-30,y-12);c.textAlign='left'}
function loadSeal(cb){var s=new Image();s.onload=function(){cb(s)};s.onerror=function(){cb(null)};s.src='/assets/seal-180.png'}
function fonts(t){return Promise.all(['700 96px '+F,'400 30px '+F,'700 200px '+F].map(function(f){return document.fonts?document.fonts.load(f,t).catch(function(){}):0}))}
function cols(kn){var out=[];document.querySelectorAll('.yuanwen.dz .yyp').forEach(function(a){var sv=a.querySelector('svg'),im=a.querySelector('image');if(!sv||!im)return;var vb=sv._vb0||sv.getAttribute('viewBox').split(/\s+/).map(Number),pw=+im.getAttribute('width');  // 原頁開卷的鏡頭會改 viewBox，取原來的整頁
  var rs=[].slice.call(a.querySelectorAll('rect.hl')).filter(function(r){return r.dataset.s==kn}).map(function(r){return['x','y','width','height'].map(function(k){return +r.getAttribute(k)})});rs.sort(function(p,q){return q[0]-p[0]});
  rs.forEach(function(r){out.push({src:im.getAttribute('href'),pw:pw,y0:vb[1],y1:vb[1]+vb[3],p:+a.dataset.p.slice(1),r:r})})});
  if(out.length>2)out=out.slice(0,1);var G=[];out.forEach(function(o){var g=G.length&&G[G.length-1].src===o.src?G[G.length-1]:null;if(!g){g={src:o.src,pw:o.pw,y0:o.y0,y1:o.y1,p:o.p,rs:[]};G.push(g)}g.rs.push(o.r)});
  G.forEach(function(g){var x0=1e9,x1=0,cw=0;g.rs.forEach(function(r){x0=Math.min(x0,r[0]);x1=Math.max(x1,r[0]+r[2]);cw=Math.max(cw,r[2]);g.y0=Math.min(g.y0,Math.max(0,r[1]-cw*.3));g.y1=Math.max(g.y1,r[1]+r[3]+cw*.3)});
  var pad=cw*0.5;g.x0=Math.max(0,x0-pad);g.x1=Math.min(g.pw,x1+pad)});return G}

function texture(c,w,h){w=w||W;h=h||H;var T=sents().join('').replace(/[^\u4e00-\u9fff]/g,'');if(!T)return;var i=0,cs=30;c.save();c.fillStyle='rgba(35,80,63,.065)';c.font='500 24px '+F;c.textAlign='center';c.textBaseline='middle';
  for(var y=72;y<h-66;y+=cs)for(var x=72;x<w-66;x+=cs){c.fillText(T.charAt(i%T.length),x,y);i++}c.restore();
  var f0=c.fillText;c.fillText=function(t,x,y){var st=c.strokeStyle,lw=c.lineWidth,lj=c.lineJoin;c.strokeStyle='#F2F1EA';c.lineWidth=Math.max(14,parseFloat(c.font.split(' ')[1])*.35);c.lineJoin='round';c.strokeText(t,x,y);c.strokeStyle=st;c.lineWidth=lw;c.lineJoin=lj;f0.call(c,t,x,y)}}
window.ykTex=texture;

var X4=(function(){try{var e=document.querySelector('.sharebox .shx');return e?JSON.parse(e.textContent):{}}catch(e){return {}}})();
var LY=!PF&&/^\d+\.\d+$/.test(CN);
function LBL(){return LY?(ZH?(HT?'論語 ':'論語 '):I.lbl+' ')+CN:D.h}
function SHU(){return LY&&(ZH||I.sl)?'yikonglu.com/'+(ZH?(HT?'zh-hant/':''):I.lg+'/')+'lunyu/'+CN:D.u.replace(/^https:\/\//,'').replace(/\.html$/,'')}
function img(src){return new Promise(function(ok){if(!src){ok(null);return}var m=new Image();m.crossOrigin='anonymous';m.onload=function(){ok(m)};m.onerror=function(){ok(null)};m.src=src})}
function keyTxt(){var S=sents();return strip(S[keyIdx()-1]||YY)}
// 外文頁：這一句的本語種譯文（整章短就整章）
function myTr(){if(ZH)return '';var t=I.lg==='en'?X3.en:I.lg==='ja'?X3.ja:(X3.tr||{})[I.lg];t=t||D.r||'';if(!t)return '';var S=sents(),whole=YY.replace(/[，。；：？！、“”‘’「」\s]/g,'').length<=30;return (whole?t:(I.lg==='ja'&&jaPick(t,keyTxt()))||pickSent(t,keyIdx(),S.length)||t).trim()}
function wrapL(c,t,w){return I.lg==='ja'?wrap(c,t,w):wrapW(c,t,w)}
function rr(c,x,y,w,h,r){c.beginPath();if(c.roundRect)c.roundRect(x,y,w,h,r);else c.rect(x,y,w,h)}
// 統一頁尾：一孔印＋站名＋CC BY 署名行；右邊二維碼、章號、短網址
function foot4(c,seal,dark,f){var y0=H-208,ink=dark?'#F2F1EA':'#23503F',sub=dark?'rgba(242,241,234,.62)':'#8A5A2C',gr=dark?'rgba(242,241,234,.45)':'#999';
  c.fillStyle=dark?'rgba(242,241,234,.22)':'rgba(35,80,63,.25)';c.fillRect(84,y0,W-168,2);
  var y=y0+48;if(seal)c.drawImage(seal,84,y,84,84);c.textBaseline='alphabetic';c.textAlign='left';
  c.fillStyle=ink;c.font='700 34px '+F;c.fillText('一孔錄',186,y+36);c.fillStyle=sub;c.font='400 22px '+F;c.fillText(ZH?'從《論語》開始 · 對著原頁讀經典':I.tag,186,y+70);
  c.fillStyle=gr;c.font='400 19px '+F;c.fillText(ZH?'CC BY 4.0 · 署名“一孔錄”即可轉載、商用':I.cc,84,H-52);
  var q=qrcode(0,'M');q.addData(D.u+'?f='+f);q.make();var n=q.getModuleCount(),cs=Math.max(2,Math.floor(132/n)),qs=cs*n,qx=W-84-qs,qy=y0+28;
  c.fillStyle='#fff';c.fillRect(qx-8,qy-8,qs+16,qs+16);c.fillStyle='#1E2A25';for(var r=0;r<n;r++)for(var k=0;k<n;k++)if(q.isDark(r,k))c.fillRect(qx+k*cs,qy+r*cs,cs,cs);
  c.textAlign='right';c.fillStyle=ink;c.font='700 36px '+F;c.fillText(LBL(),qx-30,qy+48);c.fillStyle=gr;c.font='400 21px '+F;c.fillText(SHU(),qx-30,qy+84);c.fillStyle=sub;c.font='400 20px '+F;c.fillText(ZH?'掃碼讀這一章':I.scan,qx-30,qy+118);c.textAlign='left'}
function prep(extra){return Promise.all([fonts(D.h+LBL()+extra+'一孔錄從《論語》開始 · 對著原頁讀經典掃碼讀這一章署名即可轉載商用'+(ZH?'':I.tag+I.cc+I.scan)),new Promise(function(ok){qr(ok)}),new Promise(function(ok){loadSeal(ok)})]).then(function(a){return a[2]})}
function bfit(c,t,w,sizes,maxH,lh,weight){var r=fit(c,t,w,sizes,maxH,lh,weight);if(r.L.length>1){c.font=(weight||700)+' '+r.s+'px '+F;var n=r.L.length,tw=c.measureText(QQ(t)).width,w2=Math.min(w,tw/n*1.04);for(var i=0;i<12;i++){var L=wrap(c,t,w2);if(L.length<=n){r.L=L;break}w2+=r.s*0.5;if(w2>w)break}}return r}
function canvas(){var cv=document.createElement('canvas');cv.width=W;cv.height=H;return cv}

// 一、原頁卡：底本原頁占滿畫面，紅框標出這一句
function yy(){var kn=keyIdx(),key=keyTxt(),G=cols(kn),g=G[0],TRL=myTr(),YS=ZH||PF?SRC:I.src;
  Promise.all([prep(key+YS+'原頁第頁'+TRL+(ZH?'':I.yy_h+I.yy_pg)),g?img(g.src):null]).then(function(a){var seal=a[0],im=a[1],cv=canvas(),c=cv.getContext('2d');
    var bg=c.createLinearGradient(0,0,0,H);bg.addColorStop(0,'#1B2621');bg.addColorStop(1,'#111815');c.fillStyle=bg;c.fillRect(0,0,W,H);
    c.fillStyle='#C9A46A';c.font='400 24px '+F;c.textBaseline='alphabetic';c.fillText((ZH?'原頁':I.yy_h)+' · '+YS,84,92);c.textAlign='right';c.fillText(LBL(),W-84,92);c.textAlign='left';
    var bx=84,by=124,bw=W-168,bh=TRL?700:820;
    if(im&&g){var k2=im.naturalWidth/g.pw,ph=g.y1-g.y0,sc=bh/ph,vw=bw/sc,cx=(g.x0+g.x1)/2,x0=Math.max(0,Math.min(g.pw-vw,cx-vw/2));if(vw>g.pw){x0=0;vw=g.pw}var dw=vw*sc,dx=bx+(bw-dw)/2;
      c.save();c.shadowColor='rgba(0,0,0,.55)';c.shadowBlur=40;c.shadowOffsetY=10;c.fillStyle='#F2F1EA';c.fillRect(dx,by,dw,bh);c.restore();
      c.drawImage(im,x0*k2,g.y0*k2,vw*k2,ph*k2,dx,by,dw,bh);c.strokeStyle='#D63A2A';c.lineWidth=5;g.rs.forEach(function(r){c.strokeRect(dx+(r[0]-x0)*sc,by+(r[1]-g.y0)*sc,r[2]*sc,r[3]*sc)});
      c.fillStyle='rgba(242,241,234,.5)';c.font='400 20px '+F;c.textAlign='right';c.fillText(ZH?'第 '+g.p+' 頁 · 紅框是這一句':I.yy_pg.replace('{p}',g.p),bx+bw,by+bh+34);c.textAlign='left'}
    else{c.fillStyle='rgba(242,241,234,.06)';c.fillRect(bx,by,bw,bh)}
    var TL=[];if(TRL){c.font='400 28px '+F;TL=wrapL(c,TRL,W-168);if(TL.length>4){TL=TL.slice(0,4);TL[3]=TL[3].replace(/\s*\S{0,3}$/,'')+'…'}}
    var top=by+bh+64,ft=bfit(c,key,W-168,[60,54,48,42,38],H-208-top-30-(TL.length?TL.length*42+20:0),1.4,700),y=top;c.fillStyle='#F2F1EA';ft.L.forEach(function(l){c.fillText(l,84,y+ft.s);y+=ft.s*1.4});
    if(TL.length){y+=10;c.fillStyle='rgba(242,241,234,.72)';c.font='400 28px '+F;TL.forEach(function(l){c.fillText(l,84,y+28);y+=42})}
    foot4(c,seal,true,'yy');show(cv)})}

// 二、人物卡：一孔錄原創角色（出場表裡本章的人；沒有就按章輪到誰）
function rw(){var who=(X4.who||[]).slice(0,1),key=keyTxt(),bh=ZH?keyBh(keyIdx()):myTr();if(!who.length){yy();return}
  if(!ZH)who=who.map(function(p){var t=(I.rw||{})[p[0]];return t?[p[0],t[0],'',t[1],'']:p});
  var names=who.map(function(p){return p[1]}).join(HT?'、':'、');
  Promise.all([prep(key+bh+names+who.map(function(p){return p[2]+(p[3]||'')+(p[4]||'')}).join('')+'一孔錄原創角色讀到這一句“”——論語錄'+(ZH?'':I.orig+I.reading))].concat(who.map(function(p){return img('https://img.yikonglu.com/gushi/img/'+p[0]+'-full.png')}))).then(function(a){var seal=a[0],ims=a.slice(1),cv=canvas(),c=cv.getContext('2d');
    var bg=c.createLinearGradient(0,0,0,H);bg.addColorStop(0,'#2C6A52');bg.addColorStop(.62,'#23503F');bg.addColorStop(1,'#1A3B2F');c.fillStyle=bg;c.fillRect(0,0,W,H);
    var gl=c.createRadialGradient(W*.72,H*.42,40,W*.72,H*.42,560);gl.addColorStop(0,'rgba(240,206,140,.42)');gl.addColorStop(1,'rgba(240,206,140,0)');c.fillStyle=gl;c.fillRect(0,0,W,H);
    var FB=H-212,fh=900;[1,0].forEach(function(i){var m=ims[i];if(!m)return;var s=(i===0?fh:fh*.86)/m.naturalHeight,w=m.naturalWidth*s,h=m.naturalHeight*s,x=i===0?W-w+60:W-w-110,yy2=FB-h;
      c.save();if(i>0)c.globalAlpha=.96;c.shadowColor='rgba(0,0,0,.35)';c.shadowBlur=30;c.drawImage(m,x,yy2,w,h);c.restore()});
    c.fillStyle='#F0CE8C';c.font='400 26px '+F;c.textBaseline='alphabetic';c.fillText(ZH?'一孔錄原創角色':I.orig,84,104);
    c.fillStyle='#F2F1EA';c.font='700 46px '+F;c.fillText(names,84,170);
    var y=200;who.forEach(function(p){if(p[3]){c.font='700 30px '+F;var qt=p[3],L=ZH?wrap(c,qt,430):wrapL(c,qt,470);if(ZH&&L.length>1){var bst=null;qt.replace(/，/g,function(m,i){var A=qt.slice(0,i+1),B=qt.slice(i+1),wa=c.measureText(A).width,wb=c.measureText(B).width;if(wa<=470&&wb<=470&&(!bst||Math.abs(wa-wb)<bst[0]))bst=[Math.abs(wa-wb),[A,B]]});if(bst)L=bst[1];else{var P=qt.match(/[^，]+，?/g)||[];if(P.length<=3&&P.every(function(x){return c.measureText(x).width<=470}))L=P}}c.fillStyle='#F0CE8C';c.fillRect(84,y+6,4,L.length*44-10);c.fillStyle='#FFFFFF';L.forEach(function(l){c.fillText(l,102,y+30);y+=44});if(p[4]){c.font='400 20px '+F;c.fillStyle='rgba(242,241,234,.6)';c.fillText((HT?'—— 一孔錄《論語》':'—— 一孔錄《論語》')+p[4],84,y+22);y+=34}else y+=8}
      else{c.font='400 21px '+F;var L=wrap(c,p[2],400);if(L.length>2){L=L.slice(0,2);L[1]=L[1].slice(0,-1)+'…'}c.fillStyle='rgba(242,241,234,.72)';L.forEach(function(l){c.fillText(l,84,y+21);y+=32});y+=6}});
    y+=50;c.fillStyle='#F0CE8C';c.fillRect(84,y,56,4);y+=40;c.fillStyle='#F0CE8C';c.font='400 24px '+F;c.fillText((ZH?'讀到這一句':I.reading)+' · '+LBL(),84,y+24);y+=60;
    var ft=bfit(c,key,400,[72,64,58,52,46,40],FB-y-(bh?200:40),1.42,700);c.fillStyle='#FFFFFF';ft.L.forEach(function(l){c.fillText(l,84,y+ft.s);y+=ft.s*1.42});
    if(bh){y+=26;c.fillStyle='rgba(242,241,234,.78)';c.font='400 26px '+F;(ZH?wrap(c,bh,370):wrapL(c,bh,400)).slice(0,ZH?4:5).forEach(function(l){c.fillText(l,84,y+26);y+=44})}
    c.fillStyle='rgba(18,40,32,.9)';c.fillRect(0,H-212,W,212);foot4(c,seal,true,'rw');show(cv)})}

// 三、多語卡：一句原文居中，像石子落水一圈圈盪開，六種外語各占一格（11-14 改：備齊六種外語，重做版式）
var LGS=[['en','English','London · New York','A'],['ja','日本語','東京','あ'],['ko','한국어','서울','한'],['fr','Français','Paris','É'],['es','Español','Madrid · Ciudad de México','Ñ'],['ru','Русский','Москва','Я']];
function jaPick(t,key){var P=(t||'').match(/[^。？！]+[。？！]+」?/g);if(!P||P.length<2)return '';var K={};key.replace(/[一-鿿]/g,function(ch){K[ch]=1});var bi=-1,bs=0;P.forEach(function(x,i){var sc=0,seen={};x.replace(/[一-鿿]/g,function(ch){if(K[ch]&&!seen[ch]){seen[ch]=1;sc++}});if(sc>bs){bs=sc;bi=i}});if(bs<2)return '';var r=P[bi].trim();if(/「[^」]*$/.test(r))r=r.replace(/。$/,'')+'」';return r}
function pickSent(t,n,N){var P=(t||'').match(/[^.?!。？！]+[.?!。？！]+["”」』]?\s*/g);if(P&&N>1&&P.length===N+1)P=[P[0]+P[1]].concat(P.slice(2));if(P&&N>1&&P.length===N&&P[n-1])return P[n-1].trim();
  if(P&&N>1&&P.length>1){var S=sents().map(function(x){return x.replace(/\s/g,'').length}),tot=S.reduce(function(p,q){return p+q},0),a=0;for(var i=0;i<n-1;i++)a+=S[i];var b=(a+S[n-1])/tot;a=a/tot;
    var T=P.reduce(function(p,q){return p+q.length},0),cum=0,out='',best='',bo=0;P.forEach(function(x){var s0=cum/T,s1=(cum+x.length)/T,ov=Math.max(0,Math.min(b,s1)-Math.max(a,s0));if(ov>=(s1-s0)*.5)out+=x;if(ov>bo){bo=ov;best=x}cum+=x.length});return (out||best||t||'').trim().replace(/「([^」]*)$/,'「$1」')}return t||''}
function dy(){var S=sents(),kn=keyIdx(),key=keyTxt(),TR=X3.tr||{},rows=[],whole=YY.replace(/[，。；：？！、“”‘’「」\s]/g,'').length<=30;if(whole)key=strip(YY);
  var LG2=LGS.slice();if(!ZH){var me=LG2.filter(function(l){return l[0]===I.lg})[0],XL={de:['de','Deutsch','Berlin','Ä'],vi:['vi','Tiếng Việt','Hà Nội','Ư'],id:['id','Bahasa Indonesia','Jakarta','I']};if(me)LG2=[me].concat(LG2.filter(function(l){return l!==me}));else if(XL[I.lg]&&TR[I.lg])LG2=[XL[I.lg]].concat(LG2.slice(0,5))}
  LG2.forEach(function(l){var t=l[0]==='en'?X3.en:l[0]==='ja'?X3.ja:TR[l[0]];if(t)rows.push({n:l[1],city:l[2],gl:l[3],lg:l[0],t:whole?t:(l[0]==='ja'&&jaPick(t,key))||pickSent(t,kn,S.length)})});
  var HD=ZH?(HT?'一句話，'+(rows.length+1)+' 種語言':'一句話，'+(rows.length+1)+' 種語言'):I.dy_h.replace('{n}',rows.length+1);
  prep(key+HD+'原文中文北京'+(ZH?'':I.dy_orig)+rows.map(function(r){return r.n+r.city+r.gl+r.t}).join('')).then(function(seal){var cv=canvas(),c=cv.getContext('2d');
    c.fillStyle='#F2F1EA';c.fillRect(0,0,W,H);
    // 上半：墨綠水面，原文落在正中，金色漣漪一圈圈盪開，盪到下面六種語言裡
    var cx=W/2,cy=292,HB0=520,bg=c.createRadialGradient(cx,cy,40,cx,cy,760);bg.addColorStop(0,'#2E6A53');bg.addColorStop(1,'#1A3B2F');c.fillStyle=bg;c.fillRect(0,0,W,HB0);
    c.save();c.beginPath();c.rect(0,0,W,HB0);c.clip();for(var i=1;i<=13;i++){var r=96+i*i*6+i*24;c.strokeStyle='rgba(240,206,140,'+Math.max(.05,.42-i*.03)+')';c.lineWidth=i%3===0?2.2:1.1;c.beginPath();c.arc(cx,cy,r,0,Math.PI*2);c.stroke()}c.restore();
    c.save();c.beginPath();c.rect(0,HB0,W,H-HB0-212);c.clip();for(var i=6;i<=13;i++){var r=96+i*i*6+i*24;c.strokeStyle='rgba(35,80,63,'+Math.max(.04,.16-(i-6)*.016)+')';c.lineWidth=i%3===0?2:1;c.beginPath();c.arc(cx,cy,r,0,Math.PI*2);c.stroke()}c.restore();
    c.textBaseline='alphabetic';c.textAlign='center';c.fillStyle='#F0CE8C';c.font='400 25px '+F;c.fillText(LBL()+' · '+HD,cx,82);
    c.font='900 72px '+F;var ft=bfit(c,key,W-220,[84,76,68,60,54,48],230,1.3,900),th=ft.L.length*ft.s*1.3,y=cy-th/2-ft.s*0.16;
    c.fillStyle='rgba(242,241,234,.7)';c.font='400 22px '+F;c.fillText(ZH?'原文 · 中文':I.dy_orig,cx,cy-th/2-34);
    c.save();c.shadowColor='rgba(0,0,0,.35)';c.shadowBlur=24;c.fillStyle='#FFFFFF';ft.L.forEach(function(l){c.font='900 '+ft.s+'px '+F;c.fillText(l,cx,y+ft.s);y+=ft.s*1.3});c.restore();
    c.textAlign='left';
    // 六格
    var gx=72,gy=HB0+36,gw=(W-gx*2-28)/2,gb=H-224,n=Math.ceil(rows.length/2),gh=(gb-gy-(n-1)*22)/n,pad=26,TW=gw-pad*2,HB=58,avail=gh-HB-pad;
    var FS=[30,28,26,24,22,21,20],pk=null;
    for(var z=0;z<FS.length;z++){var ok=true,LL=rows.map(function(r){c.font='400 '+FS[z]+'px '+F;var L=r.lg==='ja'?wrap(c,r.t,TW):wrapW(c,r.t,TW);if(L.length*FS[z]*1.42>avail)ok=false;return L});if(ok||z===FS.length-1){pk={s:FS[z],L:LL};break}}
    rows.forEach(function(r,i){var col=i%2,row=Math.floor(i/2),x=gx+col*(gw+28),y=gy+row*(gh+22);
      c.save();c.shadowColor='rgba(30,42,37,.10)';c.shadowBlur=18;c.shadowOffsetY=4;c.fillStyle='#FBFAF6';rr(c,x,y,gw,gh,14);c.fill();c.restore();
      c.strokeStyle='rgba(35,80,63,.14)';c.lineWidth=1;rr(c,x+.5,y+.5,gw-1,gh-1,14);c.stroke();
      c.save();rr(c,x,y,gw,gh,14);c.clip();c.fillStyle='rgba(35,80,63,.07)';c.font='900 200px '+F;c.textAlign='right';c.fillText(r.gl,x+gw-10,y+gh+30);c.restore();c.textAlign='left';
      c.fillStyle='#23503F';rr(c,x,y,8,gh,4);c.fill();
      c.fillStyle='#23503F';c.font='700 24px '+F;c.fillText(r.n,x+pad,y+40);c.textAlign='right';c.fillStyle='#A39A86';c.font='400 17px '+F;c.fillText(r.city,x+gw-pad,y+40);c.textAlign='left';
      c.fillStyle='rgba(138,90,44,.35)';c.fillRect(x+pad,y+HB-4,40,2);
      var L=pk.L[i],mx=Math.max(1,Math.floor(avail/(pk.s*1.42)));if(L.length>mx){L=L.slice(0,mx);L[mx-1]=L[mx-1].replace(/\s*\S{0,3}$/,'')+'…'}
      var ty=y+HB+6;c.fillStyle='#1E2A25';c.font='400 '+pk.s+'px '+F;L.forEach(function(l){c.fillText(l,x+pad,ty+pk.s);ty+=pk.s*1.42})});
    foot4(c,seal,false,'dy');show(cv)})}

// 四、年曆卡：日期為主，《論語》年曆這一天讀這一章；帶日曆：星期、農曆、節氣與七十二候、節日（下一次輪到這一天的那一年，最早 2027 年）
var BD=/(^|[?&])bd=1(&|$)/.test(location.search);
var MON=['一月','二月','三月','四月','五月','六月','七月','八月','九月','十月','十一月','十二月'];
function streak(){var R=RD(),set={},days=0,td=today();R.forEach(function(r){set[r.d]=1});for(var t=new Date();;t.setDate(t.getDate()-1)){var k=t.getFullYear()+'-'+('0'+(t.getMonth()+1)).slice(-2)+'-'+('0'+t.getDate()).slice(-2);if(set[k])days++;else break;if(days>4000)break}return days}
function lunar(dt){try{var o={};new Intl.DateTimeFormat('zh-CN-u-ca-chinese',{year:'numeric',month:'numeric',day:'numeric'}).formatToParts(dt).forEach(function(p){o[p.type]=p.value});
  var ms=(o.month||'').replace(/^閏|bis$/g,'').replace(/月$/,''),CM=['正','二','三','四','五','六','七','八','九','十','十一','十二'],lm=/^\d+$/.test(ms)?parseInt(ms,10):CM.indexOf(ms)+1,ld=parseInt((o.day||'').replace(/\D/g,''),10),ry=parseInt(o.relatedYear||o.year,10);if(!lm||!ld)return null;
  var yn=(o.yearName||'').replace(/年$/,'');if(!/^[一-鿿]{2}$/.test(yn))yn=ry>0?'甲乙丙丁戊己庚辛壬癸'[(ry-4)%10]+'子丑寅卯辰巳午未申酉戌亥'[(ry-4)%12]:'';
  return{m:lm,d:ld,leap:/閏|bis/.test(o.month||''),yn:yn}}catch(e){return null}}
function cal(Y,m,d){var N='一二三四五六七八九十',dt=new Date(Y,m-1,d),L=lunar(dt),R=X3.rl||{},out={wk:'星期'+'日一二三四五六'[dt.getDay()],lu:'',yn:'',jq:'',fe:[]};
  if(L){out.lu=(L.leap?'閏':'')+['正','二','三','四','五','六','七','八','九','十','冬','臘'][L.m-1]+'月'+(L.d<=10?'初'+N[L.d-1]:L.d<20?'十'+N[L.d-11]:L.d===20?'二十':L.d<30?'廿'+N[L.d-21]:'三十');
    out.yn=L.yn?L.yn+('鼠牛虎兔龍蛇馬羊猴雞狗豬'['子丑寅卯辰巳午未申酉戌亥'.indexOf(L.yn[1])]||'')+'年':'';
    if(!L.leap){var lk=L.m+'.'+L.d,LF={'1.1':'春節','1.15':'元宵節','5.5':'端午節','7.7':'七夕','8.15':'中秋節','9.9':'重陽節','12.8':'臘八節'};if(LF[lk])out.fe.push(LF[lk]);
      var L2=lunar(new Date(Y,m-1,d+1));if(L2&&L2.m===1&&L2.d===1&&!L2.leap)out.fe.push('除夕')}}
  var GF=HT?{'1.1':'元旦','4.23':'世界讀書日','9.28':'教師節 · 孔子誕辰'}:{'1.1':'元旦','4.23':'世界讀書日','5.1':'勞動節','5.4':'青年節','6.1':'兒童節','9.10':'教師節','9.28':'孔子誕辰','10.1':'國慶節'};if(GF[m+'.'+d])out.fe.unshift(GF[m+'.'+d]);
  try{var dd=function(y,i){var s=R.jt[y];return s?s.charCodeAt(i)-48:0},idx=-1,sy=Y,sm,sd;for(var i=23;i>=0;i--){var mo=1+(i>>1),dy=dd(Y,i);if(!dy)break;if(mo<m||(mo===m&&dy<=d)){idx=i;sm=mo;sd=dy;break}}
    if(idx<0&&dd(Y-1,23)){sy=Y-1;idx=23;sm=12;sd=dd(sy,23)}
    if(idx>=0){var k=Math.round((dt-new Date(sy,sm-1,sd))/864e5),h=Math.min(2,Math.floor(k/5));out.jq=(k===0?'今日'+R.jn[idx]:R.jn[idx]+'後第 '+k+' 天')+' · '+R.hou[idx*3+h];if(k===0&&/清明|冬至/.test(R.jn[idx]))out.fe.push(R.jn[idx]+'節')}}catch(e){}
  return out}
function calF(Y,m,d){var dt=new Date(Y,m-1,d),L=lunar(dt),R=X3.rl||{},FE=I.fe||{},out={wk:'',lu:'',yn:[],jq:'',fe:[],dl:''};
  try{out.wk=dt.toLocaleDateString(I.lg,{weekday:'long'});out.dl=dt.toLocaleDateString(I.lg,{year:'numeric',month:'long',day:'numeric',weekday:'long'})}catch(e){}
  if(L){out.lu=(L.leap?I.leap:'')+I.lmd.replace('{m}',L.m).replace('{d}',L.d);var bi=L.yn?'子丑寅卯辰巳午未申酉戌亥'.indexOf(L.yn.charAt(1)):-1;if(L.yn)out.yn=[L.yn].concat(bi>=0&&I.zod?[I.zod[bi]]:[]);
    if(!L.leap){var LF={'1.1':FE.spring,'1.15':FE.lantern,'5.5':FE.duanwu,'7.7':FE.qixi,'8.15':FE.mid,'9.9':FE.chongyang,'12.8':FE.laba};if(LF[L.m+'.'+L.d])out.fe.push(LF[L.m+'.'+L.d]);
      var L2=lunar(new Date(Y,m-1,d+1));if(L2&&L2.m===1&&L2.d===1&&!L2.leap&&FE.eve)out.fe.push(FE.eve)}}
  var GF={'1.1':FE.ny,'4.23':FE.book,'9.28':FE.kz};if(GF[m+'.'+d])out.fe.unshift(GF[m+'.'+d]);
  try{var dd=function(y,i){var s=R.jt[y];return s?s.charCodeAt(i)-48:0},idx=-1,sy=Y,sm,sd;for(var i=23;i>=0;i--){var mo=1+(i>>1),dy=dd(Y,i);if(!dy)break;if(mo<m||(mo===m&&dy<=d)){idx=i;sm=mo;sd=dy;break}}
    if(idx<0&&dd(Y-1,23)){sy=Y-1;idx=23;sm=12;sd=dd(sy,23)}
    if(idx>=0){var k=Math.round((dt-new Date(sy,sm-1,sd))/864e5),h=Math.min(2,Math.floor(k/5));out.jq=(k===0?I.today.replace('{t}',I.jn[idx]):I.after.replace('{t}',I.jn[idx]).replace('{k}',k))+(I.hou&&I.hou.length?' · '+I.hou[idx*3+h]:'')}}catch(e){}
  return out}
function monF(m){try{return new Date(Date.UTC(2026,m-1,15)).toLocaleDateString(I.lg,{month:'long',timeZone:'UTC'})}catch(e){return String(m)}}
function mdF(m,d){try{return new Date(Date.UTC(2026,m-1,d)).toLocaleDateString(I.lg,{month:'long',day:'numeric',timeZone:'UTC'})}catch(e){return m+'/'+d}}
function nlYear(m,d){var t=new Date(),y=t.getFullYear(),td=new Date(y,t.getMonth(),t.getDate());return new Date(y,m-1,d)>=td?y:y+1}
function vtext(c,t,x,y,s){t.split('').forEach(function(ch,i){c.fillText(ch,x,y+i*s*1.18)})}
function nl(){var N=X4.nl;if(!N){yy();return}
  // 11-19 別的書（孟子、道德經、三字經）沒有年曆課表：出“讀經日曆卡”，日期＝讀的當天，右上寫第幾章/全書幾章
  var OB=BK!=='論語',LG=(document.documentElement.lang||'').slice(0,2),BX={'孟子':['Mencius','孟子','孟子'],'道德經':['Daodejing','道徳経','道德經'],'三字經':['Three Character Classic','三字経','三字經']}[BK]||[BK,BK,BK],UN=BK==='三字經'?(HT?'講':'講'):'章';
  if(OB&&!N[1]){var _t=new Date();N=[N[0],_t.getMonth()+1,_t.getDate(),N[3]]}
  var BKZ=HT?BX[2]:BK,OBH=ZH?(HT?'《'+BKZ+'》讀經日曆':'《'+BKZ+'》讀經日曆'):(LG==='ja'?'『'+BX[1]+'』読書カレンダー':BX[0]+' · Reading calendar'),
      OBN=ZH?'第 '+N[0]+' '+UN+' / '+TOTAL:(LG==='ja'?'第'+N[0]+(BK==='三字經'?'講':'章')+' / '+TOTAL:(BK==='三字經'?'Lesson ':'Ch. ')+N[0]+' / '+TOTAL),
      OBE=ZH?(HT?'今天讀《'+BKZ+'》第 '+N[0]+' '+UN+' · 全書 '+TOTAL+' '+UN:'今天讀《'+BKZ+'》第 '+N[0]+' '+UN+' · 全書 '+TOTAL+' '+UN):(LG==='ja'?'今日は『'+BX[1]+'』第'+N[0]+(BK==='三字經'?'講':'章')+'（全'+TOTAL+'）':'Today: '+BX[0]+' '+N[0]+' of '+TOTAL);var R0=RD();if(CN&&!R0.some(function(r){return r.c===CN&&r.d===today()})){R0.push({d:today(),c:CN,n:D.y.replace(/[，。；：？！、“”‘’「」\s]/g,'').length});WR(R0)}var n=N[0],m=N[1],d=N[2],q=(window.ykKn0!==undefined&&D.kn!==window.ykKn0?keyTxt():hz(N[3])||keyTxt()),bh=ZH?keyBh(keyIdx()):myTr(),days=streak(),Y=OB?new Date().getFullYear():nlYear(m,d),K=ZH?cal(Y,m,d):calF(Y,m,d),EV=OB?OBE:(ZH?'':I.nl_every.replace('{date}',mdF(m,d)));
  var T2=function(s){return HT?s.replace(/農曆/g,'農曆').replace(/後第/g,'後第').replace(/臘/g,'臘').replace(/閏/g,'閏').replace(/節/g,'節').replace(/馬/g,'馬').replace(/雞/g,'雞').replace(/豬/g,'豬').replace(/龍/g,'龍').replace(/鄉/g,'鄉').replace(/動/g,'動').replace(/華/g,'華').replace(/鳥/g,'鳥'):s};
  prep(q+bh+MON[m-1]+(OB?OBH+OBN+OBE:'')+'年曆第課一年課讀完論語每年月日讀這一章我讀經第天的生這都它0123456789星期日一二三四五六農曆'+K.lu+K.yn+K.jq+K.fe.join('')+T2(K.lu+K.yn+K.jq+K.fe.join(''))+(ZH?'':monF(m)+K.dl+EV+I.nl_h+I.nl_n+I.lunar+I.streak)).then(function(seal){var cv=canvas(),c=cv.getContext('2d');c.fillStyle='#F2F1EA';c.fillRect(0,0,W,H);
    c.fillStyle='#23503F';c.fillRect(0,0,W,250);c.fillStyle='rgba(242,241,234,.85)';[W/2-170,W/2+170].forEach(function(x){c.beginPath();c.arc(x,58,18,0,Math.PI*2);c.fill()});
    c.fillStyle='#F2F1EA';c.textBaseline='alphabetic';c.font='400 26px '+F;c.fillText(OB?OBH:(ZH?(BD?(HT?'我的生日《論語》':'我的生日《論語》'):(HT?'《論語》年曆':'《論語》年曆')):I.nl_h),84,150);c.textAlign='right';c.fillText(OB?OBN:(ZH?'第 '+n+' 課 / 365':I.nl_n.replace('{n}',n)),W-84,150);c.textAlign='center';c.font='900 64px '+F;c.fillText(ZH?MON[m-1]:monF(m),W/2,212);
    c.strokeStyle='rgba(35,80,63,.35)';c.setLineDash([10,10]);c.lineWidth=2;c.beginPath();c.moveTo(60,262);c.lineTo(W-60,262);c.stroke();c.setLineDash([]);
    c.font='700 64px '+F;var QL=bfit(c,q,W-200,[60,54,48,44,40],230,1.4,700);c.font='400 26px '+F;var BL=bh?(ZH?wrap(c,bh,W-220).slice(0,2):wrapL(c,bh,W-220).slice(0,3)):[],EL=ZH?[]:wrapL(c,EV,W-200);
    var NB=330,hgt=NB+56+(K.fe.length||K.jq?64:0)+50+40+30+QL.L.length*QL.s*1.4+(BL.length?12+BL.length*42:0)+(days>=2?56:0)+(EL.length>1?(EL.length-1)*38:0),y0=262+Math.max(24,((H-212)-262-hgt)/2);
    // 大字日期，左右兩條豎排：農曆、干支生肖
    c.textAlign='center';c.fillStyle='#A23B2C';c.font='900 340px '+F;c.fillText(String(d),W/2,y0+300);
    if(!ZH){if(K.lu){c.fillStyle='#A23B2C';c.font='700 26px '+F;c.fillText(I.lunar,150,y0+44);c.fillStyle='rgba(162,59,44,.35)';c.fillRect(132,y0+60,36,2);c.fillStyle='#A23B2C';c.font='700 30px '+F;wrapL(c,K.lu,200).slice(0,4).forEach(function(l,i){c.fillText(l,150,y0+112+i*40)})}
      if(K.yn.length){c.fillStyle='#23503F';c.font='700 34px '+F;c.fillText(String(Y),W-150,y0+44);c.fillStyle='rgba(35,80,63,.35)';c.fillRect(W-168,y0+60,36,2);c.fillStyle='#23503F';c.font='400 36px '+F;c.fillText(K.yn[0],W-150,y0+112);c.font='400 26px '+F;(K.yn[1]?wrapL(c,K.yn[1],200):[]).slice(0,3).forEach(function(l,i){c.fillText(l,W-150,y0+156+i*36)})}}
    else{
    if(K.lu){c.fillStyle='#A23B2C';c.font='700 34px '+F;c.fillText(HT?'農曆':'農曆',150,y0+44);c.fillStyle='rgba(162,59,44,.35)';c.fillRect(132,y0+60,36,2);c.fillStyle='#A23B2C';c.font='700 46px '+F;vtext(c,T2(K.lu),150,y0+120,46)}
    if(K.yn){c.fillStyle='#23503F';c.font='700 34px '+F;c.fillText(String(Y),W-150,y0+44);c.fillStyle='rgba(35,80,63,.35)';c.fillRect(W-168,y0+60,36,2);c.fillStyle='#23503F';c.font='400 36px '+F;vtext(c,T2(K.yn),W-150,y0+112,36)}}
    var y=y0+NB+44;c.fillStyle='#23503F';c.font='700 32px '+F;c.fillText(ZH?Y+' 年 '+m+' 月 '+d+' 日 · '+K.wk:K.dl,W/2,y);
    // 節日、節氣做成小籤
    var tags=K.fe.map(function(f){return [T2(f),1]}).concat(K.jq?[[T2(K.jq),0]]:[]);if(tags.length){y+=26;c.font='400 25px '+F;var tw=tags.map(function(t){return c.measureText(t[0]).width+44}),sum=tw.reduce(function(a,b){return a+b},0)+(tags.length-1)*16,tx=W/2-sum/2;
      tags.forEach(function(t,i){c.fillStyle=t[1]?'#A23B2C':'rgba(35,80,63,.1)';rr(c,tx,y,tw[i],44,22);c.fill();c.fillStyle=t[1]?'#FFFFFF':'#23503F';c.font=(t[1]?'700':'400')+' 25px '+F;c.fillText(t[0],tx+tw[i]/2,y+31);tx+=tw[i]+16});y+=44}
    y+=50;c.fillStyle='#8A5A2C';c.font='400 26px '+F;if(OB)c.fillText(OBE,W/2,y);else if(ZH)c.fillText(T2(BD?'我生日這天讀這一章 · 年年 '+m+' 月 '+d+' 日都讀它':'每年 '+m+' 月 '+d+' 日讀這一章 · 一年 365 課讀完《論語》'),W/2,y);else EL.forEach(function(l,i){if(i)y+=38;c.fillText(l,W/2,y)});
    y+=30;c.fillStyle='#23503F';c.fillRect(W/2-32,y,64,4);y+=30;c.fillStyle='#1a1a1a';c.font='700 '+QL.s+'px '+F;
    QL.L.forEach(function(l){c.fillText(l,W/2,y+QL.s);y+=QL.s*1.4});
    if(BL.length){y+=12;c.fillStyle='#666';c.font='400 26px '+F;BL.forEach(function(l){c.fillText(l,W/2,y+26);y+=42})}
    if(days>=2){c.fillStyle='#23503F';c.font='700 26px '+F;c.fillText(ZH?'我讀經第 '+days+' 天':I.streak.replace('{n}',days),W/2,y+44)}c.textAlign='left';
    foot4(c,seal,false,'nl');show(cv)})}
TABS=[['yy','原頁卡'],['rw','人物卡'],['dy','多語卡'],['nl',BK==='論語'?'年曆卡':(HT?'日曆卡':'日曆卡')]].map(function(t,i){return ZH||!I.tabs?t:[t[0],I.tabs[i]]}).filter(function(t){return (t[0]!=='rw'||(X4.who||[]).length)&&(t[0]!=='nl'||X4.nl)});
var show0=show;show=function(cv){show0(cv);var M=document.querySelectorAll('.shmodal'),m=M[M.length-1];if(!m)return;var box=m.querySelector('.shm'),bar=document.createElement('div');bar.className='shtabs';
  TABS.forEach(function(t){var b=document.createElement('button');b.type='button';b.textContent=t[1];if(t[0]===KIND)b.className='on';b.onclick=function(){m.remove();pick(t[0])};bar.appendChild(b)});box.insertBefore(bar,box.firstChild);
  if(KIND==='nl'){var nt=document.createElement('p');nt.className='note shrec';nt.textContent=ZH?'讀過的章記在這臺裝置上。換手機或電腦時，先匯出一串記錄碼，到新裝置上粘進去恢復。':I.rec_note;var bx=document.createElement('div');bx.className='shmb';
    var ex=document.createElement('button');ex.type='button';ex.className='btn ghost';ex.textContent=ZH?'匯出記錄':I.rec_ex;ex.onclick=function(){var code='YK1.'+btoa(unescape(encodeURIComponent(JSON.stringify(RD().map(function(r){return[r.d,r.c,r.n||0]})))));
      if(navigator.clipboard)navigator.clipboard.writeText(code).then(function(){ex.textContent=ZH?'已複製記錄碼':I.rec_copied},function(){prompt(ZH?'記錄碼':I.rec_code,code)});else prompt(ZH?'記錄碼':I.rec_code,code)};
    var im=document.createElement('button');im.type='button';im.className='btn ghost';im.textContent=ZH?'恢復記錄':I.rec_im;im.onclick=function(){var s=prompt(ZH?'貼上記錄碼':I.rec_paste);if(!s)return;try{var a=JSON.parse(decodeURIComponent(escape(atob(s.trim().replace(/^YK1\./,''))))),cur=RD(),seen={};cur.forEach(function(r){seen[r.d+'|'+r.c]=1});
      a.forEach(function(x){if(!seen[x[0]+'|'+x[1]])cur.push({d:x[0],c:x[1],n:x[2]})});cur.sort(function(p,q){return p.d<q.d?-1:1});WR(cur);m.remove();pick(X4.nl?'nl':'yy')}catch(e){alert(ZH?'記錄碼不對':I.rec_bad)}};
    bx.appendChild(ex);bx.appendChild(im);box.appendChild(nt);box.appendChild(bx)}};
function pick(k){KIND=k;if(k==='rw')rw();else if(k==='dy')dy();else if(k==='nl')nl();else{KIND='yy';yy()}}
window.ykPick=pick;
if(BD&&ZH&&X4.nl){var bdgo=function(){setTimeout(function(){pick('nl')},200)};if(document.readyState==='complete')bdgo();else window.addEventListener('load',bdgo)}


window.ykKn0=D.kn;window.ykPickSent=function(n){D.kn=n;var K=TABS.map(function(t){return t[0]}).filter(function(k){return k!=='nl'||X4.nl});pick(K.length?K[Math.floor(Math.random()*K.length)]:'yy')};
window.ykBing=function(open){var R=RD(),td=today();if(CN&&!R.some(function(r){return r.c===CN})){R.push({d:td,c:CN,n:D.y.replace(/[，。；：？！、“”‘’「」\s]/g,'').length});WR(R)}if(open===false)return;var K=TABS.map(function(t){return t[0]});pick(K.length?K[Math.floor(Math.random()*K.length)]:'yy')};
})()}

if(location.hash==='#ka'||location.hash==='#kn'){var _kk=location.hash==='#kn'?'nl':'yy';window.ykShareOnly=1;history.replaceState(null,'',location.pathname+location.search);setTimeout(function(){if(window.ykPick)window.ykPick(_kk);else card()},400)}
})();
