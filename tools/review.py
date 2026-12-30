#!/usr/bin/env python3
"""The whole demo beside the tape as one long page, 3 pictures a second, to draw on with a red marker and write notes.
usage: review.py [--make] [--port N]     --make draws our pictures again and keeps the notes; then serves http://localhost:8132 on this computer only
The pictures are in build/review: the tape, ours (as in compare.py the best one within a tape frame), and the difference, bright where SSIM sees one.
review/notes.json has for each tape frame the lines (x 0..320 on the tape's picture, 320..640 on ours, 640..960 on the difference; y 0..200), the text, and the commit that our picture was made from."""

import json, os, subprocess, sys, tempfile, threading, time
from concurrent.futures import ProcessPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tape import PICTURE, ROOT, edge, times

OUT, NOTES, RATE = ROOT + "/build/review", ROOT + "/review/notes.json", 3


def make():
    os.makedirs(OUT, exist_ok=True)
    names = open(ROOT + "/scenes/demo.txt").read().split()
    span = {s: tuple(times(s)) for s in names}
    build = subprocess.run(
        ["git", "-C", ROOT, "describe", "--always", "--dirty=+"], capture_output=True, text=True
    ).stdout.strip()
    frames = []
    for s in names:
        a, b = span[s]
        k = -(-a * RATE // 1)
        while k / RATE < b:
            frames.append((round(k / RATE * 25), s))
            k += 1
    json.dump(dict(build=build, frames=frames), open(OUT + "/making.json", "w"))
    with ProcessPoolExecutor(5) as ex:
        score = dict(q for r in ex.map(draw, sorted(names, key=lambda s: -sum(z == s for f, z in frames))) for q in r)
    frames = [(f, z, score[f]) for f, z in frames]
    json.dump(dict(build=build, made=int(time.time()), frames=frames), open(OUT + "/frames.json", "w"))
    print(len(frames), "pictures, ours from", build)


def draw(s):  # one scene: the tape's picture, ours, and where they differ
    import numpy as np, compare as c
    from PIL import Image

    F = [f for f, z in json.load(open(OUT + "/making.json"))["frames"] if z == s]
    a, b = min(F), max(F)
    out = []
    e = edge(s)
    v = np.frombuffer(
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                f"{a / 25 + 0.002:.3f}",
                "-i",
                ROOT + "/video/original_hirmu.wmv",
                "-frames:v",
                str(b - a + 1),
                "-vf",
                PICTURE,
                "-pix_fmt",
                "rgb24",
                "-f",
                "rawvideo",
                "-",
            ],
            capture_output=True,
            check=True,
        ).stdout,
        np.uint8,
    ).reshape(-1, 200, 320, 3)
    with tempfile.NamedTemporaryFile() as t:
        subprocess.run(
            [ROOT + "/build/demo", "--dump", f"scenes/{s}.txt", t.name]
            + [f"{(f + d) / 25:.3f}" for f in F for d in (-1, 0, 1)],
            cwd=ROOT,
            capture_output=True,
            check=True,
        )
        ours = np.fromfile(t.name, np.uint8).reshape(-1, 3, 200, 320, 3)
    for f, o in zip(F, ours):
        p = v[min(f - a, len(v) - 1)]
        y = c.ycc(p.astype(np.float32), True)
        m = [c.ssim(c.ycc(q.astype(np.float32), False, e), y) for q in o]
        k = max((1, 0, 2), key=lambda k: m[k].mean())
        Image.fromarray(p).save(f"{OUT}/t{f}.jpg", quality=92)
        Image.fromarray(o[k]).save(f"{OUT}/o{f}.png")
        Image.fromarray((255 * (1 - m[k]) * 1.6).clip(0, 255).astype(np.uint8)).save(f"{OUT}/d{f}.jpg", quality=88)
        out.append((f, round(float(m[k].mean()), 3)))
    print(s, len(F), flush=True)
    return out


PAGE = r"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><title>32X demo: tape and ours</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#141416;color:#ddd;font:14px/1.4 system-ui}
header{position:sticky;top:0;z-index:9;background:#1d1d21;border-bottom:1px solid #333;padding:8px 14px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
select,button,textarea{background:#29292e;color:#eee;border:1px solid #44444c;border-radius:5px;font:inherit;padding:4px 9px}button{cursor:pointer}
#state{margin-left:auto;color:#9a9}#state.bad{color:#f66;font-weight:600}
main{max-width:2300px;margin:auto;padding:0 14px 60vh}h2{margin:34px 0 4px;font-size:18px}
.row{padding:12px 0;border-bottom:1px solid #26262b;content-visibility:auto;contain-intrinsic-size:auto 560px;scroll-margin-top:60px}.row.has{border-left:3px solid #e33;padding-left:9px}
.top{display:flex;gap:12px;align-items:center;margin-bottom:5px;color:#aaa;font-variant-numeric:tabular-nums}.top b{color:#fff}.top button{padding:1px 8px;font-size:12px}.score{margin-left:auto}
.pair{position:relative;aspect-ratio:960/200;background:#000;cursor:crosshair;touch-action:pan-y;user-select:none}.pair img{position:absolute;top:0;width:33.3334%;height:100%;image-rendering:pixelated;pointer-events:none}.pair img:nth-child(2){left:33.3333%}.pair img:nth-child(3){left:66.6667%}
.pair svg{position:absolute;inset:0;width:100%;height:100%}polyline{fill:none;stroke:#ff2020;stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round}
textarea{width:100%;margin-top:6px;min-height:36px;resize:vertical;cursor:text}body.only .row:not(.has){display:none}
</style><header><b>Tape | ours | difference (bright: they differ)</b><select id=jump aria-label="Go to a scene"></select><label><input type=checkbox id=only> only rows with notes</label><span id=count></span><span id=state role=status></span></header><main></main><script>
const main=document.querySelector('main'),st=document.getElementById('state'),NS='http://www.w3.org/2000/svg';let notes={},build='',v='',wait={},busy={};
const clock=t=>Math.floor(t/60)+':'+(t%60).toFixed(1).padStart(4,'0');
function say(t,bad){st.textContent=t;st.className=bad?'bad':''}
function count(){document.getElementById('count').textContent=Object.keys(notes).length+' noted'}
function touch(f){const n=notes[f];if(!n.lines.length&&!n.text.trim())delete notes[f];document.getElementById('f'+f).classList.toggle('has',!!notes[f]);count();say('Saving…');clearTimeout(wait[f]);wait[f]=setTimeout(()=>send(f),400)}
async function send(f){clearTimeout(wait[f]);if(busy[f]){wait[f]=setTimeout(()=>send(f),200);return}delete wait[f];busy[f]=1;try{const r=await fetch('/note',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json'},body:JSON.stringify({frame:f,note:notes[f]||null})});if(!r.ok)throw 0;if(!Object.keys(wait).length)say('Saved')}catch(e){say('NOT SAVED: is review.py still running? Trying again.',1);wait[f]=setTimeout(()=>send(f),3000)}busy[f]=0}
addEventListener('pagehide',()=>Object.keys(wait).forEach(send));addEventListener('beforeunload',e=>{if(Object.keys(wait).length)e.preventDefault()});
const note=f=>notes[f]=notes[f]||{lines:[],text:'',build};
function draw(svg,f){svg.replaceChildren(...(notes[f]?.lines||[]).map(l=>{const p=document.createElementNS(NS,'polyline');p.setAttribute('points',l.map(q=>q.join()).join(' '));return p}))}
function row(f,scene,score){const t=f/25,d=document.createElement('div');d.className='row';d.id='f'+f;
 d.innerHTML=`<div class=top><b>${clock(t)}</b><span>${scene}</span><span>frame ${f}, YouTube about ${clock(Math.max(0,t-6.3))}</span><span class=score>SSIM ${score.toFixed(3)}</span><button>Undo line</button><button>Clear lines</button></div><div class=pair><img loading=lazy alt="tape" src="/t${f}.jpg"><img loading=lazy alt="ours" src="/o${f}.png?${v}"><img loading=lazy alt="difference" src="/d${f}.jpg?${v}"><svg viewBox="0 0 960 200"></svg></div><textarea rows=1 aria-label="Note for ${clock(t)}" placeholder="What's wrong here?"></textarea>`;
 const pair=d.querySelector('.pair'),svg=d.querySelector('svg'),tx=d.querySelector('textarea'),[un,cl]=d.querySelectorAll('button');
 tx.value=notes[f]?.text||'';d.classList.toggle('has',!!notes[f]);draw(svg,f);
 tx.oninput=()=>{note(f).text=tx.value;touch(f)};
 un.onclick=()=>{if(notes[f]?.lines.length){notes[f].lines.pop();draw(svg,f);touch(f)}};cl.onclick=()=>{if(notes[f]?.lines.length){notes[f].lines=[];draw(svg,f);touch(f)}};
 let line=null,pl;const at=e=>{const r=pair.getBoundingClientRect(),c=(v,m)=>Math.round(Math.min(m,Math.max(0,v))*10)/10;return[c((e.clientX-r.left)/r.width*960,960),c((e.clientY-r.top)/r.height*200,200)]};
 pair.onpointerdown=e=>{if(e.button)return;e.preventDefault();pair.setPointerCapture(e.pointerId);line=[at(e)];pl=document.createElementNS(NS,'polyline');svg.append(pl)};
 pair.onpointermove=e=>{if(!line)return;const p=at(e),q=line[line.length-1];if(Math.hypot(p[0]-q[0],p[1]-q[1])<1)return;line.push(p);pl.setAttribute('points',line.map(q=>q.join()).join(' '))};
 pair.onpointerup=()=>{if(!line)return;const l=line;line=null;if(l.length<3){pl.remove();return}note(f).lines.push(l);touch(f)};pair.onpointercancel=()=>{if(line){line=null;pl.remove()}};
 return d}
(async()=>{const j=await(await fetch('/frames.json')).json();notes=await(await fetch('/notes')).json();build=j.build;v=j.made;let last='',all=document.createDocumentFragment(),jump=document.getElementById('jump');
 for(const[f,s,q]of j.frames){if(s!=last){last=s;const h=document.createElement('h2');h.textContent=s;h.id='s-'+s;h.style.scrollMarginTop='60px';all.append(h);jump.add(new Option(s+'  '+clock(f/25),'s-'+s))}all.append(row(f,s,q))}
 main.append(all);count();say('Everything you draw or write is saved by itself');jump.onchange=()=>document.getElementById(jump.value).scrollIntoView();document.getElementById('only').onchange=e=>document.body.classList.toggle('only',e.target.checked)})().catch(e=>say('The page could not load: '+e,1));
</script>"""
LOCK = threading.Lock()


def load():
    return json.load(open(NOTES)) if os.path.exists(NOTES) else {}


class Handler(SimpleHTTPRequestHandler):
    def __init__(s, *a):
        super().__init__(*a, directory=OUT)

    def log_message(s, *a):
        pass

    def answer(s, code, kind, body):
        s.send_response(code)
        s.send_header("Content-Type", kind)
        s.send_header("Content-Length", str(len(body)))
        s.send_header("Cache-Control", "no-store")
        s.end_headers()
        s.wfile.write(body)

    def mine(s):  # only this page, not another website's
        host = s.headers.get("Host", "")
        return (
            host.split(":")[0] in ("localhost", "127.0.0.1")
            and s.headers.get("Origin", "http://" + host) == "http://" + host
        )

    def do_GET(s):
        if not s.mine():
            return s.answer(403, "text/plain", b"no")
        if s.path == "/":
            return s.answer(200, "text/html; charset=utf-8", PAGE.encode())
        if s.path == "/notes":
            with LOCK:
                return s.answer(200, "application/json", json.dumps(load()).encode())
        super().do_GET()

    def do_POST(s):
        if not s.mine() or s.path != "/note" or s.headers.get("Content-Type") != "application/json":
            return s.answer(403, "text/plain", b"no")
        q = json.loads(s.rfile.read(int(s.headers["Content-Length"])))
        f = str(int(q["frame"]))
        with LOCK:
            n = load()
            n.pop(f, None)
            if q["note"]:
                n[f] = q["note"]
            os.makedirs(os.path.dirname(NOTES), exist_ok=True)
            open(NOTES + ".new", "w").write(json.dumps(dict(sorted(n.items(), key=lambda k: int(k[0]))), indent=0))
            os.replace(NOTES + ".new", NOTES)
        s.answer(200, "application/json", b"{}")


if __name__ == "__main__":
    if "--make" in sys.argv or not os.path.exists(OUT + "/frames.json"):
        make()
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8132
    if "--only" not in sys.argv:
        print(f"http://localhost:{port}   (Ctrl-C stops it)", flush=True)
        ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
