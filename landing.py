"""
landing.py - animated TrustLens landing + sign-in page.

Plugs into the existing project: uses db.authenticate_user / db.create_user and
sets the same session_state keys that app.py already uses. Needs streamlit >= 1.39.

    render_landing()   -> call instead of the old show_auth_page()
    cleanup_landing()  -> call once logged in, removes the background canvas
"""
import re
import time

import streamlit as st
import streamlit.components.v1 as components

import db


def _html(html: str, height: int):
    """Render raw HTML/JS in a same-origin iframe (st.iframe on new Streamlit, components.html on older)."""
    if hasattr(st, "iframe"):
        return st.iframe(html, height=max(1, height))
    return components.html(html, height=height)

TEXT = {
    "English": dict(
        headline="Verify before you forward.",
        sign_in="Sign in", create="Create account",
        welcome="Welcome back", sub="Sign in with your registered email and password.",
        welcome_up="Create your account", sub_up="Save your scan history and audit reports.",
        name="Full name", email="Email address", pw="Password", pw_up="Choose a password",
        confirm="Confirm password", btn_in="Sign in to TrustLens", btn_up="Create account",
        demo="Not ready to sign in? Drop an image for a quick demo scan",
        granted="Access granted", created="Account created",
    ),
    "हिंदी": dict(
        headline="फ़ॉरवर्ड करने से पहले जाँचें।",
        sign_in="साइन इन", create="खाता बनाएँ",
        welcome="वापसी पर स्वागत है", sub="अपने ईमेल और पासवर्ड से साइन इन करें।",
        welcome_up="अपना खाता बनाएँ", sub_up="स्कैन इतिहास और ऑडिट रिपोर्ट सहेजें।",
        name="पूरा नाम", email="ईमेल", pw="पासवर्ड", pw_up="पासवर्ड चुनें",
        confirm="पासवर्ड की पुष्टि करें", btn_in="TrustLens में साइन इन करें", btn_up="खाता बनाएँ",
        demo="अभी साइन इन नहीं करना? डेमो स्कैन के लिए इमेज डालें",
        granted="प्रवेश स्वीकृत", created="खाता बन गया",
    ),
    "मराठी": dict(
        headline="फॉरवर्ड करण्यापूर्वी तपासा.",
        sign_in="साइन इन", create="खाते तयार करा",
        welcome="पुन्हा स्वागत आहे", sub="तुमच्या ईमेल आणि पासवर्डने साइन इन करा.",
        welcome_up="तुमचे खाते तयार करा", sub_up="स्कॅन इतिहास आणि ऑडिट रिपोर्ट जतन करा.",
        name="पूर्ण नाव", email="ईमेल", pw="पासवर्ड", pw_up="पासवर्ड निवडा",
        confirm="पासवर्डची पुष्टी करा", btn_in="TrustLens मध्ये साइन इन करा", btn_up="खाते तयार करा",
        demo="आत्ता साइन इन नको? डेमो स्कॅनसाठी इमेज टाका",
        granted="प्रवेश मंजूर", created="खाते तयार झाले",
    ),
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@300;400;600&family=Noto+Sans+Devanagari:wght@400;600&display=swap');
html, body, .stApp, .stApp p, .stApp label, .stApp input, .stApp button, .stApp h1, .stApp h2, .stApp h3, .stApp [data-testid="stMarkdownContainer"] {
  font-family: 'Sora','Noto Sans Devanagari',system-ui,sans-serif;
}
.stApp [data-testid="stIconMaterial"], .stApp [class*="material-symbols"] {
  font-family: 'Material Symbols Rounded', 'Material Symbols Outlined' !important;
}
body {
  background:
    radial-gradient(60vmax 60vmax at 0% 0%, rgba(31,95,214,.38), transparent 60%),
    radial-gradient(55vmax 55vmax at 100% 25%, rgba(106,61,240,.30), transparent 60%),
    radial-gradient(50vmax 50vmax at 40% 115%, rgba(14,157,143,.22), transparent 60%),
    #050a17 !important;
  background-attachment: fixed !important;
}
.stApp { background: transparent !important; }
header[data-testid="stHeader"] { background: transparent !important; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 2.2rem !important; max-width: 1280px; }
iframe { border: 0 !important; }
iframe[height="1"] { display: none; }
div[data-testid="stElementContainer"]:has(> iframe[height="1"]) { height: 0; margin: 0; }
.stApp, .stApp p, .stApp label, .stApp span { color: #eaf1ff; }

/* language chips */
div[data-testid="stRadio"] > div { gap: 6px; }
div[data-testid="stRadio"] label {
  background: rgba(15,26,48,.55); border: 1px solid rgba(140,170,230,.18);
  border-radius: 999px; padding: 2px 14px; transition: .2s; cursor: pointer;
}
div[data-testid="stRadio"] label:hover { border-color: #4da3ff; }
div[data-testid="stRadio"] label > div:first-child { display: none; }

/* glass card */
.st-key-authcard {
  position: relative; background: rgba(10,18,36,.60); backdrop-filter: blur(22px) saturate(140%);
  border: 1px solid rgba(140,170,230,.18); border-radius: 24px;
  padding: 26px 26px 22px !important; box-shadow: 0 30px 80px rgba(0,0,0,.45);
  transition: transform .2s ease-out;
}
.st-key-authcard h2 { font-weight: 600; letter-spacing: -.02em; margin: 14px 0 2px; padding: 0; }

.st-key-authcard div[data-testid="stForm"] { background: none; border: 0; box-shadow: none; padding: 0; }
.st-key-authcard .stTabs [data-baseweb="tab"] { border: 0; padding: 0 12px; }
.st-key-authcard .stTabs [aria-selected="true"] { border: 0 !important; }
.st-key-authcard .stFormSubmitButton > button, .st-key-authcard .stButton > button { box-shadow: none; }

/* tabs as segmented control */
.st-key-authcard [data-baseweb="tab-list"] { display: flex; width: 100%; }
.st-key-authcard [role="tab"] { flex: 1 1 0; justify-content: center; }
.stTabs [data-baseweb="tab-list"] { background: rgba(5,10,23,.6); border-radius: 12px; padding: 4px; gap: 0; }
.stTabs [data-baseweb="tab"] { flex: 1; justify-content: center; border-radius: 9px; height: 40px; color: #8da0c2; }
.stTabs [aria-selected="true"] { background: linear-gradient(90deg, rgba(77,163,255,.35), rgba(139,108,255,.35)); color: #fff; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

/* inputs */
.stTextInput > div > div {
  background: rgba(5,10,23,.55) !important; border: 1px solid rgba(140,170,230,.18) !important;
  border-radius: 12px !important; transition: border-color .2s, box-shadow .2s;
}
.stTextInput > div > div:focus-within { border-color: #4da3ff !important; box-shadow: 0 0 0 4px rgba(77,163,255,.16); }
.stTextInput input { color: #fff !important; height: 46px; }
.stTextInput label p { color: #8da0c2 !important; font-size: 12.5px; }

/* gradient button with shine */
.stButton > button, .stFormSubmitButton > button {
  position: relative; overflow: hidden; width: 100%; height: 50px; border: 0; border-radius: 12px;
  background: linear-gradient(95deg, #1a86e8, #6a4ff0); color: #fff; font-weight: 600; transition: filter .2s;
}
.stButton > button:hover, .stFormSubmitButton > button:hover { filter: brightness(1.15); color: #fff; }
.stButton > button p, .stFormSubmitButton > button p { color: #fff !important; }

/* demo dropzone */
[data-testid="stFileUploaderDropzone"] {
  background: transparent; border: 1px dashed rgba(140,170,230,.35); border-radius: 12px; transition: .2s;
}
[data-testid="stFileUploaderDropzone"]:hover { border-color: #4da3ff; }
[data-testid="stFileUploaderDropzone"] small { display: none; }

/* strength meter + messages */
.tl-sm { height: 4px; border-radius: 2px; background: rgba(255,255,255,.08); margin: -6px 0 8px; overflow: hidden; }
.tl-sm i { display: block; height: 100%; transition: width .3s; }
.tl-err { color: #ff6b8b; font-size: 12.5px; margin: 4px 0 8px; animation: tlshake .35s; }
@keyframes tlshake { 20%{transform:translateX(-8px)} 40%{transform:translateX(8px)} 60%{transform:translateX(-5px)} 80%{transform:translateX(5px)} }

/* success overlay */
.tl-ov { position: fixed; inset: 0; z-index: 99999; display: grid; place-items: center; text-align: center;
  background: radial-gradient(circle at center, #0b1a3a, #050a17 70%); animation: tlfade .5s both; }
.tl-ov .ring { width: 96px; height: 96px; border-radius: 50%; border: 2px solid #5fe6c8; margin: 0 auto 22px;
  display: grid; place-items: center; animation: tlpop .9s cubic-bezier(.2,1.2,.3,1) both; }
.tl-ov p { color: #fff; font-size: 22px; font-weight: 600; margin: 0; }
.tl-ov small { color: #8da0c2; }
@keyframes tlfade { from { opacity: 0 } to { opacity: 1 } }
@keyframes tlpop { from { transform: scale(.4) } to { transform: scale(1.3) } }
</style>
"""

# ---------------------------------------------------------------- background
BG_JS = """
<script>
const P = window.parent, D = P.document;
P.__tlStop = false;
if (!D.getElementById('tl-bg')) {
  const c = D.createElement('canvas'); c.id = 'tl-bg';
  c.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;z-index:-1;pointer-events:none';
  D.body.prepend(c);
  const x = c.getContext('2d'); let W, H, mx = -999, my = -999, pts = [];
  const size = () => { W = c.width = P.innerWidth; H = c.height = P.innerHeight; pts = [];
    const n = Math.min(85, Math.floor(W * H / 17000));
    for (let i = 0; i < n; i++) pts.push({x: Math.random()*W, y: Math.random()*H, vx: (Math.random()-.5)*.4, vy: (Math.random()-.5)*.4}); };
  size(); P.addEventListener('resize', size);
  P.addEventListener('mousemove', e => { mx = e.clientX; my = e.clientY; });
  P.addEventListener('click', e => { for (let i = 0; i < 8; i++) { const a = i/8*6.28;
    pts.push({x: e.clientX, y: e.clientY, vx: Math.cos(a)*1.8, vy: Math.sin(a)*1.8}); } if (pts.length > 120) pts.splice(0, pts.length-120); });
  (function loop() {
    x.clearRect(0, 0, W, H);
    for (const p of pts) { p.x += p.vx; p.y += p.vy; if (p.x<0||p.x>W) p.vx *= -1; if (p.y<0||p.y>H) p.vy *= -1;
      const dx = mx-p.x, dy = my-p.y, d = Math.hypot(dx, dy); if (d < 150 && d > 1) { p.x += dx/d*.9; p.y += dy/d*.9; }
      x.fillStyle = 'rgba(120,175,255,.75)'; x.beginPath(); x.arc(p.x, p.y, 1.4, 0, 6.3); x.fill(); }
    for (let i = 0; i < pts.length; i++) {
      for (let j = i+1; j < pts.length; j++) { const d = Math.hypot(pts[i].x-pts[j].x, pts[i].y-pts[j].y);
        if (d < 110) { x.strokeStyle = 'rgba(100,160,255,' + (1-d/110)*.28 + ')'; x.lineWidth = .6; x.beginPath(); x.moveTo(pts[i].x, pts[i].y); x.lineTo(pts[j].x, pts[j].y); x.stroke(); } }
      const d = Math.hypot(pts[i].x-mx, pts[i].y-my);
      if (d < 150) { x.strokeStyle = 'rgba(95,230,200,' + (1-d/150)*.6 + ')'; x.beginPath(); x.moveTo(pts[i].x, pts[i].y); x.lineTo(mx, my); x.stroke(); } }
    if (!P.__tlStop && D.getElementById('tl-bg')) P.requestAnimationFrame(loop);
  })();
}
// card tilt toward the cursor
if (!P.__tlTilt) { P.__tlTilt = true;
  P.addEventListener('mousemove', e => { if (P.__tlStop) return; const k = D.querySelector('.st-key-authcard'); if (!k) return;
    const r = k.getBoundingClientRect(), dx = (e.clientX-(r.left+r.width/2))/800, dy = (e.clientY-(r.top+r.height/2))/800;
    k.style.transform = 'perspective(900px) rotateX(' + (-dy*5) + 'deg) rotateY(' + (dx*5) + 'deg)'; }); }
</script>
"""

CLEAN_JS = """
<script>
const P = window.parent, D = P.document;
P.__tlStop = true;
const c = D.getElementById('tl-bg'); if (c) c.remove();
</script>
"""

SHAKE_JS = """
<script>
const k = window.parent.document.querySelector('.st-key-authcard');
if (k) k.animate([{translate:'0'},{translate:'-9px'},{translate:'9px'},{translate:'-5px'},{translate:'0'}], {duration: 300});
</script>
"""

# ---------------------------------------------------------------- hero (face mesh)
HERO_HTML = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@300;400;600&family=Noto+Sans+Devanagari:wght@400;600&display=swap');
*{box-sizing:border-box}body{margin:0;background:transparent;color:#eaf1ff;font-family:'Sora','Noto Sans Devanagari',system-ui,sans-serif}
.pill{display:inline-block;font-size:11px;letter-spacing:.08em;color:#5fb4ff;border:1px solid #2b5c8a;border-radius:999px;padding:4px 12px}
.brand{display:flex;align-items:center;gap:12px;margin-top:14px}
.logo{position:relative;width:46px;height:46px;display:grid;place-items:center}
.logo::before{content:"";position:absolute;inset:0;border-radius:50%;border:1px dashed rgba(77,163,255,.7);animation:r 14s linear infinite}
@keyframes r{to{transform:rotate(360deg)}}
h1{margin:0;font-size:48px;font-weight:600;letter-spacing:-.03em;background:linear-gradient(95deg,#fff 20%,#9cc9ff 55%,#b9a6ff);-webkit-background-clip:text;background-clip:text;color:transparent}
.hl{font-size:19px;font-weight:300;color:#c9d8f5;margin:14px 0 0}
.row{display:flex;gap:18px;align-items:center;margin-top:14px;flex-wrap:wrap}
#fc{width:300px;height:353px;cursor:pointer;flex:none}
.vd b{display:block;font-size:12px;font-weight:400;transition:color .4s}.vd span{font-size:40px;font-weight:600;letter-spacing:-.02em}
.bar{height:6px;width:200px;background:rgba(255,255,255,.08);border-radius:3px;margin:8px 0 12px;overflow:hidden}.bar i{display:block;height:100%;transition:all .6s}
.stg{font-size:12px;color:#8da0c2;line-height:1.8;font-family:ui-monospace,Menlo,monospace}.hint{font-size:11px;color:#6f84a5;margin-top:8px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.chip{font-size:12px;color:#dbe8ff;padding:7px 13px;border-radius:999px;background:rgba(14,24,46,.62);border:1px solid rgba(140,170,230,.18);transition:.2s}
.chip:hover{border-color:#4da3ff;transform:translateY(-2px);color:#fff}
.tk{font-size:11px;color:#6f84a5;font-family:ui-monospace,Menlo,monospace;margin-top:12px;white-space:nowrap;overflow:hidden}
</style>
<span class="pill">AI CYBER-FORENSICS PLATFORM</span>
<div class="brand"><div class="logo"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#4da3ff" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6l7-3z"/><path d="M9 12l2.2 2.2L15.5 10"/></svg></div><h1>TrustLens</h1></div>
<p class="hl">__HEADLINE__</p>
<div class="row">
<canvas id="fc" role="img" aria-label="Animated face scan. Click to flip between authentic and deepfake."></canvas>
<div class="vd"><b id="vl" style="color:#5fe6c8">Authentic</b><span id="vp">98%</span>
<div class="bar"><i id="br" style="width:98%;background:#5fe6c8"></i></div>
<div class="stg" id="stg"></div><div class="hint">Click the face to flip it</div></div>
</div>
<div class="chips"><span class="chip">EfficientNet-B4 &middot; 99.6% AUC</span><span class="chip">2D-FFT spectrum</span><span class="chip">MediaPipe eye and lip</span><span class="chip">PDF audit certificate</span><span class="chip">EXIF and GPS map</span></div>
<div class="tk" id="tk"></div>
<script>
const fc=document.getElementById('fc'),fx=fc.getContext('2d'),FW=340,FH=400,FX=170,FY=184,dpr=Math.min(devicePixelRatio||1,2);
fc.width=FW*dpr;fc.height=FH*dpr;let fake=false,t=0,fmx=FX,fmy=FY;const pts=[];
for(let i=0;i<30;i++){const a=i/30*6.283;pts.push([Math.cos(a)*82,Math.sin(a)*106,'j'])}
[[-30,-22],[30,-22]].forEach(([ex,ey])=>{for(let i=0;i<8;i++){const a=i/8*6.283;pts.push([ex+Math.cos(a)*14,ey+Math.sin(a)*6,'e'])}for(let i=0;i<5;i++)pts.push([ex-17+i*8.5,ey-17-Math.sin(i/4*3.14)*4,'b'])});
for(let i=0;i<6;i++)pts.push([i%2?5:-5,-10+i*9,'n']);for(let i=0;i<12;i++){const a=i/12*6.283;pts.push([Math.cos(a)*22,46+Math.sin(a)*7,'l'])}
[[-50,16],[50,16],[-42,40],[42,40],[-20,76],[20,76],[0,92],[-60,-50],[60,-50],[0,-62]].forEach(p=>pts.push([p[0],p[1],'m']));
fc.addEventListener('mousemove',e=>{const r=fc.getBoundingClientRect();fmx=(e.clientX-r.left)/r.width*FW;fmy=(e.clientY-r.top)/r.height*FH});
fc.addEventListener('mouseleave',()=>{fmx=FX;fmy=FY});
function draw(){t++;fx.setTransform(dpr,0,0,dpr,0,0);fx.clearRect(0,0,FW,FH);const col=fake?'#ff6b8b':'#5fe6c8',ca=fake?'255,107,139':'95,230,200';
const ox=(fmx-FX)/22,oy=(fmy-FY)/28,sy=FY-120+((t*1.5)%240);
const g=fx.createRadialGradient(FX,FY,10,FX,FY,170);g.addColorStop(0,'rgba('+ca+',.13)');g.addColorStop(1,'rgba('+ca+',0)');fx.fillStyle=g;fx.fillRect(0,0,FW,FH);
fx.lineWidth=1;[[148,.5,1],[160,-.35,2]].forEach(([r,s,k])=>{fx.strokeStyle='rgba('+ca+',.35)';fx.setLineDash(k===1?[2,7]:[18,10]);fx.lineDashOffset=-t*s*2;fx.beginPath();fx.arc(FX,FY,r,0,6.283);fx.stroke()});fx.setLineDash([]);
const Q=pts.map((p,i)=>{let x=FX+p[0]+(p[2]==='e'||p[2]==='n'?ox*.5:0),y=FY+p[1]+(p[2]==='e'?oy*.5:0);
if(fake){const j=(p[2]==='j'&&i%3===0)?6:1.4;x+=Math.sin(t*.4+i)*j;y+=Math.cos(t*.37+i*2)*j}return[x,y,p[2]]});
fx.lineWidth=.7;for(let i=0;i<Q.length;i++)for(let j=i+1;j<Q.length;j++){const d=Math.hypot(Q[i][0]-Q[j][0],Q[i][1]-Q[j][1]);if(d<44){const n=Math.abs((Q[i][1]+Q[j][1])/2-sy)<16;fx.strokeStyle='rgba('+ca+','+(n?.95:.22)+')';fx.beginPath();fx.moveTo(Q[i][0],Q[i][1]);fx.lineTo(Q[j][0],Q[j][1]);fx.stroke()}}
Q.forEach((p,i)=>{const n=Math.abs(p[1]-sy)<16;fx.fillStyle=(fake&&p[2]==='j'&&i%3===0)?'#ffd166':col;fx.beginPath();fx.arc(p[0],p[1],n?3.2:1.9,0,6.283);fx.fill()});
const sg=fx.createLinearGradient(0,sy-26,0,sy);sg.addColorStop(0,'rgba('+ca+',0)');sg.addColorStop(1,'rgba('+ca+',.28)');fx.fillStyle=sg;fx.fillRect(FX-100,sy-26,200,26);
fx.strokeStyle='rgba('+ca+',.95)';fx.beginPath();fx.moveTo(FX-100,sy);fx.lineTo(FX+100,sy);fx.stroke();
fx.strokeStyle='rgba('+ca+',.8)';fx.lineWidth=1.4;[[-1,-1],[1,-1],[-1,1],[1,1]].forEach(([a,b])=>{const x=FX+a*104,y=FY+b*130;fx.beginPath();fx.moveTo(x,y-b*16);fx.lineTo(x,y);fx.lineTo(x-a*16,y);fx.stroke()});
fx.font='11px Sora,sans-serif';if(fake){fx.fillStyle='#ffd166';fx.fillText('blend seam',FX+70,FY+86);fx.fillText('lip sync drift',FX-150,FY+60)}
for(let i=0;i<34;i++){let h=34*Math.exp(-i/11)+Math.sin(t*.09+i)*2+3;if(fake&&i%7===3)h+=26+Math.sin(t*.2)*5;fx.fillStyle=(fake&&i%7===3)?'#ff6b8b':'rgba(77,163,255,.75)';fx.fillRect(48+i*7.8,FH-14-h,5,h)}
requestAnimationFrame(draw)}
function set(f){fake=f;const v=document.getElementById('vl');v.textContent=f?'Deepfake detected':'Authentic';v.style.color=f?'#ff6b8b':'#5fe6c8';
document.getElementById('vp').textContent=f?'94%':'98%';const b=document.getElementById('br');b.style.width=f?'6%':'98%';b.style.background=f?'#ff6b8b':'#5fe6c8';
document.getElementById('stg').innerHTML=f?'Neural &nbsp;&nbsp;&nbsp;FAIL<br>FFT &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;spikes<br>Texture &nbsp;&nbsp;FAIL<br>Landmarks FAIL<br>EXIF &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;edited':'Neural &nbsp;&nbsp;&nbsp;PASS<br>FFT &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;smooth<br>Texture &nbsp;&nbsp;PASS<br>Landmarks PASS<br>EXIF &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;clean'}
fc.onclick=()=>set(!fake);setInterval(()=>set(!fake),6000);set(false);draw();
const feed=['scan authentic 0.97','scan gan_face flagged','scan exif edited','scan authentic 0.99','scan deepfake 0.93'];let fi=0;
setInterval(()=>{fi++;document.getElementById('tk').textContent=feed[fi%5]+'  |  '+feed[(fi+1)%5]},1700);
</script>
"""


# ---------------------------------------------------------------- helpers
def _strength(pw: str) -> int:
    s = 0
    s += len(pw) >= 6
    s += len(pw) >= 10
    s += bool(re.search(r"[A-Z]", pw) and re.search(r"[a-z]", pw))
    s += bool(re.search(r"\d", pw) and re.search(r"[^A-Za-z0-9]", pw))
    return s


def _meter(pw: str):
    s = _strength(pw)
    color = "#ff6b8b" if s < 2 else "#ffd166" if s < 3 else "#5fe6c8"
    st.markdown(
        f'<div class="tl-sm"><i style="width:{s * 25}%;background:{color}"></i></div>',
        unsafe_allow_html=True,
    )


def _error(msg: str):
    st.markdown(f'<div class="tl-err">{msg}</div>', unsafe_allow_html=True)
    _html(SHAKE_JS, 0)


def _success(text: str, user: dict):
    """Full-screen shield transition, then hand over to the existing dashboard."""
    st.markdown(
        f'<div class="tl-ov"><div><div class="ring">'
        '<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#5fe6c8" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6l7-3z"/>'
        '<path d="M9 12l2.2 2.2L15.5 10"/></svg></div>'
        f"<p>{text}</p><small>Opening your dashboard</small></div></div>",
        unsafe_allow_html=True,
    )
    st.session_state.logged_in = True
    st.session_state.user_id = user["id"]
    st.session_state.username = user["full_name"]
    st.session_state.user_email = user["email"]
    st.session_state.user_created_at = user["created_at"]
    st.session_state.saved_scans_cache = set()
    time.sleep(1.6)
    st.rerun()


def cleanup_landing():
    """Remove the injected background canvas once the user is inside the app."""
    _html(CLEAN_JS, 0)


# ---------------------------------------------------------------- main entry
def _card():
    try:
        return st.container(key="authcard")
    except TypeError:  # streamlit < 1.39: no container keys, card styling is skipped
        return st.container()


def render_landing():
    st.markdown(CSS, unsafe_allow_html=True)
    _html(BG_JS, 0)

    left, right = st.columns([1.2, 0.8], gap="large")

    with left:
        lang = st.radio(
            "Language", list(TEXT), horizontal=True, label_visibility="collapsed", key="tl_landing_lang"
        )
        T = TEXT[lang]
        _html(HERO_HTML.replace("__HEADLINE__", T["headline"]), 640)

    with right:
        with _card():
            tab_in, tab_up = st.tabs([T["sign_in"], T["create"]])

            # ---------------- sign in
            with tab_in:
                st.markdown(f"## {T['welcome']}")
                st.caption(T["sub"])
                with st.form("signin_form", border=False):
                    email = st.text_input(T["email"], placeholder="you@example.com")
                    pw = st.text_input(T["pw"], type="password", placeholder="Enter your password")
                    go = st.form_submit_button(T["btn_in"], use_container_width=True)
                if go:
                    ok, result = db.authenticate_user(email, pw)
                    if ok:
                        _success(T["granted"], result)
                    else:
                        _error(str(result))

            # ---------------- create account
            with tab_up:
                st.markdown(f"## {T['welcome_up']}")
                st.caption(T["sub_up"])
                name = st.text_input(T["name"], key="su_name", placeholder="e.g., Vishakha Chaudhari")
                email2 = st.text_input(T["email"], key="su_email", placeholder="you@example.com")
                pw2 = st.text_input(T["pw_up"], type="password", key="su_pw")
                _meter(pw2)
                pw3 = st.text_input(T["confirm"], type="password", key="su_pw2")
                if st.button(T["btn_up"], key="su_go", use_container_width=True):
                    if pw2 != pw3:
                        _error("Passwords do not match.")
                    else:
                        ok, msg = db.create_user(name, email2, pw2)
                        if ok:
                            st.success(msg)
                        else:
                            _error(msg)