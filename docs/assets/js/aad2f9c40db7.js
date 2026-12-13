(function(){
function cov(){var L=[],es=document.querySelectorAll("body *");for(var i=0;i<es.length;i++){var e=es[i],p=getComputedStyle(e).position;if(p!=="fixed"&&p!=="sticky")continue;if(e.closest("#ywk,#jubar"))continue;var r=e.getBoundingClientRect();if(r.height<=0||r.width<innerWidth*.4||r.top<-2||r.bottom>innerHeight*.75)continue;L.push(r)}
L.sort(function(a,b){return a.top-b.top});var m=0;for(var j=0;j<L.length;j++)if(L[j].top<=m+4&&L[j].bottom>m)m=L[j].bottom;return m}
function toT(t,fl,c){for(var e=t;e;e=e.parentElement)if(e.tagName==="DETAILS"&&!e.open)e.open=true;
t.scrollIntoView({block:"start"});var r=t.getBoundingClientRect();window.scrollBy(0,r.top-cov()-12);if(fl){c=c||"hit";t.classList.remove(c);void t.offsetWidth;t.classList.add(c)}}
window.ykToT=function(t){toT(t,0)};
function go(fl){var h="";try{h=decodeURIComponent(location.hash.slice(1))}catch(e){}if(!h||!/^[\w-]+$/.test(h))return;var t=document.getElementById(h);if(!t)return;toT(t,fl&&/^s\d+$/.test(h))}
/* 12-14 全站审查第二批 A06：任何锚点都按页头实高对齐、展开所在折叠区；C04：检索结果带 ?k=（命中的字）&w=y|x，进章就定位到那一句或那一行注 */
var sp=new URLSearchParams(location.search),K=sp.get("k"),W=sp.get("w")||"y",kt=null;
function nz(s){return(s||"").toLowerCase().replace(/[\s\u3000-\u303f\uff00-\uff0f\uff1a-\uff20\uff3b-\uff40\uff5b-\uff65“”‘’·•…—,;:!?'"()\[\]{}<>《》〈〉「」『』]/g,"")}
function loc(){if(!K)return null;var kk=nz(K);if(!kk)return null;
if(W==="y"){var J=document.querySelectorAll("main .ju"),s="",o=[];for(var i=0;i<J.length;i++){o.push(s.length);s+=nz(J[i].textContent)}var x=s.indexOf(kk);if(x>=0){for(var j=J.length-1;j>=0;j--)if(o[j]<=x)return J[j]}}
var S=["main details.cites tr","main details tr","main blockquote","main p","main li","main td"];for(var a=0;a<S.length;a++){var es=document.querySelectorAll(S[a]);for(var b=0;b<es.length;b++)if(es[b].closest("#szi,.sres")==null&&nz(es[b].textContent).indexOf(kk)>=0)return es[b]}return null}
function goK(fl){if(!kt)kt=loc();if(kt)toT(kt,fl,kt.classList.contains("ju")?"hit":"hitx")}
if(K&&!location.hash){if("scrollRestoration" in history)history.scrollRestoration="manual";goK(1);addEventListener("load",function(){goK(0);setTimeout(function(){goK(0)},450)})}
else if(location.hash.length>1){if("scrollRestoration" in history)history.scrollRestoration="manual";go(1);addEventListener("load",function(){go(0);setTimeout(function(){go(0)},450)})}
addEventListener("hashchange",function(){go(1)});
var fine=matchMedia("(pointer:fine)").matches;document.addEventListener("keydown",function(e){if(!fine||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||e.defaultPrevented)return;var a=document.activeElement;if(a&&(a.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)))return;var w=document.getElementById("ywk");if(w&&!w.hidden)return;
var k=e.key==="ArrowLeft"?"prev":e.key==="ArrowRight"?"next":"";if(!k)return;var l=document.querySelector("a.pncard."+k);if(l){e.preventDefault();l.click()}});
var LB=null,lbS=null;function lbClose(back){if(!LB||LB.hidden)return;LB.hidden=true;document.documentElement.classList.remove("yylbon");if(lbS){lbS.disconnect()}lbS=null;LB.querySelector(".yylbb").textContent="";if(back!==false&&history.state&&history.state.yylb)history.back()}
function lbOpen(a){var s=a.querySelector("svg");if(!s)return false;if(!LB){LB=document.createElement("div");LB.id="yylb";LB.className="yylb";LB.hidden=true;LB.setAttribute("role","dialog");LB.setAttribute("aria-modal","true");
var hz=/hant/i.test(document.documentElement.lang),en=!/^zh/.test(document.documentElement.lang);LB.innerHTML='<div class="yylbbar"><span class="yylbt"></span><a class="yylbo" target="_blank" rel="noopener"></a><button type="button" class="yylbz" aria-label="+">＋</button><button type="button" class="yylbx"></button></div><div class="yylbb"></div>';
LB.querySelector(".yylbo").textContent=en?"Open image in new tab":hz?"新視窗看原圖":"新窗口看原图";LB.querySelector(".yylbx").textContent=en?"× Close":"× 关闭";document.body.appendChild(LB);
LB.addEventListener("click",function(e){if(e.target===LB||e.target.classList.contains("yylbb")||e.target.closest(".yylbx")){lbClose()}else if(e.target.closest(".yylbz")){LB.classList.toggle("zm")}else if(e.target.closest(".yylbb svg")&&!LB.classList.contains("zm")){var b=LB.querySelector(".yylbb"),r=e.target.closest("svg").getBoundingClientRect(),fx=(e.clientX-r.left)/r.width,fy=(e.clientY-r.top)/r.height;LB.classList.add("zm");b.scrollLeft=fx*b.scrollWidth-b.clientWidth/2;b.scrollTop=fy*b.scrollHeight-b.clientHeight/2}});
document.addEventListener("keydown",function(e){if(e.key==="Escape")lbClose()});addEventListener("popstate",function(){lbClose(false)})}
var c=s.cloneNode(true),o=s.querySelectorAll("rect"),k=c.querySelectorAll("rect");LB.classList.remove("zm");LB.querySelector(".yylbb").appendChild(c);
lbS=new MutationObserver(function(){for(var i=0;i<o.length;i++)if(k[i])k[i].setAttribute("class",o[i].getAttribute("class")||"")});lbS.observe(s,{subtree:true,attributes:true,attributeFilter:["class"]});LB.querySelector(".yylbo").href=a.href;
var sp=a.querySelector("span");LB.querySelector(".yylbt").textContent=sp?sp.textContent:"";LB.hidden=false;document.documentElement.classList.add("yylbon");try{history.pushState({yylb:1},"")}catch(e){}return true}
document.addEventListener("click",function(e){if(e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;var a=e.target.closest&&e.target.closest("a.yyp,a.pg:not([data-k])");if(!a||(LB&&LB.contains(a)))return;
if(a.classList.contains("pg")){var m=(a.getAttribute("href")||"").match(/p(\d+)\.jpg/);if(!m)return;var y=document.querySelector('a.yyp[data-p="p'+m[1]+'"]');if(!y)return;a=y}if(lbOpen(a))e.preventDefault()});
if(/^zh/.test(document.documentElement.lang))document.addEventListener("click",function(e){var s=e.target.closest&&e.target.closest("span.tome[aria-disabled]");if(!s)return;var b=s.querySelector(".cap b"),n=b?b.textContent:"",x=document.getElementById("ykzt");if(!x){x=document.createElement("div");x.id="ykzt";x.setAttribute("role","status");document.body.appendChild(x)}
var hz=/hant/i.test(document.documentElement.lang);x.innerHTML="";x.appendChild(document.createTextNode(n+(hz?"籌備中。想先讀這部，":"筹备中。想先读这部，")));var a=document.createElement("a");a.href=(hz?"/zh-hant":"")+"/about.html#wen";a.textContent=hz?"來信說 ›":"来信说 ›";x.appendChild(a);x.className="on";clearTimeout(x._t);x._t=setTimeout(function(){x.className=""},3000)})})();
