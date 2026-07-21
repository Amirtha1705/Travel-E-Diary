

from flask import Flask, request, jsonify, send_file
import os, json, base64, io, re
from datetime import datetime
from pathlib import Path

app = Flask(__name__)

# ─── Storage setup ───────────────────────────────────────────────
DATA_DIR = Path("ediary_data")
DATA_DIR.mkdir(exist_ok=True)
ENTRIES_FILE = DATA_DIR / "entries.json"
IMAGES_DIR = DATA_DIR / "images"
IMAGES_DIR.mkdir(exist_ok=True)

def load_entries():
    if ENTRIES_FILE.exists():
        return json.loads(ENTRIES_FILE.read_text())
    return []

def save_entries(entries):
    ENTRIES_FILE.write_text(json.dumps(entries, indent=2))

# ─── Simple VADER-like sentiment ─────────────────────────────────
POSITIVE_WORDS = {"amazing","wonderful","beautiful","happy","joy","love","great","fantastic","awesome","excited","thrilled","peaceful","serene","magical","breathtaking","stunning","incredible","perfect","delightful","adventure","explore","discover","fun","laugh","smile","blessed","grateful","paradise","gorgeous","epic"}
NEGATIVE_WORDS = {"tired","exhausted","lost","stressed","anxious","worried","bad","terrible","awful","horrible","sick","pain","difficult","hard","struggle","miss","lonely","sad","boring","disappointing","frustrating","confusing","problem","trouble","delay","cancelled"}

def analyze_sentiment(text):
    words = re.findall(r'\b\w+\b', text.lower())
    pos = sum(1 for w in words if w in POSITIVE_WORDS)
    neg = sum(1 for w in words if w in NEGATIVE_WORDS)
    score = (pos - neg) / max(len(words), 1) * 10
    if score > 0.3: return "happy", "😊", "#f59e0b"
    if score > 0.1: return "excited", "🎉", "#f97316"
    if score < -0.2: return "stressed", "😓", "#ef4444"
    if score < -0.05: return "reflective", "🤔", "#6366f1"
    return "calm", "😌", "#10b981"

# ─── Writing prompts by location ─────────────────────────────────
PROMPTS = {
    "japan": ["What surprised you most about the streets of Tokyo?", "Describe the first Japanese meal that blew your mind.", "How did the silence of a Japanese temple make you feel?"],
    "india": ["What colours stood out most in the bazaars today?", "Describe the most unexpected kindness a stranger showed you.", "How did the chaos and beauty coexist in what you saw today?"],
    "france": ["What did you eat today and how did it compare to home?", "Describe a moment of pure Parisian magic.", "What piece of art moved you unexpectedly?"],
    "italy": ["Which gelato flavour will you dream about tonight?", "Describe the light on the buildings at golden hour.", "What ancient ruin made history feel alive today?"],
    "thailand": ["How did the temple's gold make you feel standing beneath it?", "Describe the energy of the night market.", "What Thai phrase did you attempt today?"],
    "default": ["What's one thing today you want to remember forever?", "Describe a sight, sound, and smell from today.", "What did today teach you about yourself as a traveller?", "Who did you meet today and what story did they share?", "What would you tell your past self before this trip?"]
}

def get_prompts(location):
    loc = location.lower() if location else ""
    for key in PROMPTS:
        if key in loc:
            return PROMPTS[key]
    return PROMPTS["default"]

# ─── Country themes ───────────────────────────────────────────────
THEMES = {
    "japan":    {"name":"Sakura Bloom","primary":"#e8527a","secondary":"#f8c8d4","bg":"#fff5f7","accent":"#c0392b","emoji":"🌸","gradient":"linear-gradient(135deg,#e8527a,#f8c8d4)"},
    "india":    {"name":"Taj Mahal Gold","primary":"#c0871f","secondary":"#f5e6c8","bg":"#fffdf5","accent":"#8b5e0a","emoji":"🕌","gradient":"linear-gradient(135deg,#c0871f,#f5c842)"},
    "france":   {"name":"Parisian Dusk","primary":"#3d5a99","secondary":"#c8d4f0","bg":"#f5f7ff","accent":"#2c3e7a","emoji":"🗼","gradient":"linear-gradient(135deg,#3d5a99,#a8b8e8)"},
    "italy":    {"name":"Tuscan Sunset","primary":"#c0522a","secondary":"#f5d5c0","bg":"#fff8f5","accent":"#8b3510","emoji":"🏛️","gradient":"linear-gradient(135deg,#c0522a,#f5a06a)"},
    "thailand": {"name":"Temple Gold","primary":"#d4ac0d","secondary":"#faeec8","bg":"#fffdf0","accent":"#8b6914","emoji":"🛕","gradient":"linear-gradient(135deg,#d4ac0d,#f5d84a)"},
    "beach":    {"name":"Beach Sunset","primary":"#e07b39","secondary":"#fde8d0","bg":"#fff9f5","accent":"#0077b6","emoji":"🏖️","gradient":"linear-gradient(135deg,#e07b39,#f5c06a,#0077b6)"},
    "mountain": {"name":"Mountain Mist","primary":"#4a7fa5","secondary":"#d0e4f0","bg":"#f5f9fc","accent":"#2d5a7a","emoji":"⛰️","gradient":"linear-gradient(135deg,#4a7fa5,#a8cce0)"},
    "city":     {"name":"Urban Glow","primary":"#7c3aed","secondary":"#e0d4f8","bg":"#f8f5ff","accent":"#4c1d95","emoji":"🌆","gradient":"linear-gradient(135deg,#7c3aed,#c084fc)"},
    "default":  {"name":"Wanderer's Journal","primary":"#c2773a","secondary":"#f5e0c8","bg":"#fdf9f5","accent":"#8b4513","emoji":"✈️","gradient":"linear-gradient(135deg,#c2773a,#e8a870)"},
}

def get_theme(location):
    loc = location.lower() if location else ""
    for key in THEMES:
        if key in loc:
            return THEMES[key]
    return THEMES["default"]

# ─── PDF/HTML export ──────────────────────────────────────────────
def generate_html_export(entries):
    rows = ""
    for e in sorted(entries, key=lambda x: x.get("date",""), reverse=True):
        theme = get_theme(e.get("location",""))
        imgs = ""
        for img in e.get("images", []):
            imgs += f'<img src="{img}" style="max-width:220px;margin:6px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.15)">'
        drawing = ""
        if e.get("drawing"):
            drawing = f'<img src="{e["drawing"]}" style="max-width:300px;margin:6px;border-radius:8px;border:1px solid #ddd">'
        rows += f"""
        <div style="background:{theme['bg']};border-left:5px solid {theme['primary']};border-radius:12px;padding:24px;margin-bottom:28px;box-shadow:0 2px 12px rgba(0,0,0,.07)">
          <div style="display:flex;align-items:center;gap:12px;margin-bottom:12px">
            <span style="font-size:2rem">{theme['emoji']}</span>
            <div>
              <h2 style="margin:0;color:{theme['primary']};font-family:Georgia,serif">{e.get('title','Untitled')}</h2>
              <p style="margin:2px 0;color:#888;font-size:.85rem">{e.get('date','')} · {e.get('location','Unknown')} · {e.get('mood_emoji','😌')} {e.get('mood','calm')}</p>
            </div>
            <div style="margin-left:auto;background:{theme['gradient']};-webkit-background-clip:text;-webkit-text-fill-color:transparent;font-weight:700">{theme['name']}</div>
          </div>
          <p style="line-height:1.8;color:#333;white-space:pre-wrap">{e.get('text','')}</p>
          {imgs}{drawing}
          {'<div style="margin-top:8px;font-size:1.5rem">' + e.get('emojis','') + '</div>' if e.get('emojis') else ''}
          {'<div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:6px">' + ''.join(f'<span style="background:{theme["secondary"]};color:{theme["primary"]};padding:3px 10px;border-radius:20px;font-size:.8rem">#{t}</span>' for t in e.get("tags",[])) + '</div>' if e.get('tags') else ''}
        </div>"""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>My Travel E-Diary</title>
<style>
  body{{font-family:'Segoe UI',sans-serif;background:#f5f0eb;padding:32px;max-width:820px;margin:auto;color:#333}}
  h1{{font-family:Georgia,serif;color:#8b4513;text-align:center;margin-bottom:8px}}
  .subtitle{{text-align:center;color:#aaa;margin-bottom:32px}}
  @media print{{body{{padding:0}} .no-print{{display:none}}}}
</style>
</head>
<body>
<h1>✈️ My Travel E-Diary</h1>
<p class="subtitle">Exported on {datetime.now().strftime('%B %d, %Y')}</p>
{rows}
</body></html>"""

# ─── API Routes ───────────────────────────────────────────────────
@app.route('/api/entries', methods=['GET'])
def get_entries():
    return jsonify(load_entries())

@app.route('/api/entries', methods=['POST'])
def add_entry():
    data = request.json
    entries = load_entries()
    mood, mood_emoji, mood_color = analyze_sentiment(data.get('text',''))
    entry = {
        "id": datetime.now().strftime('%Y%m%d%H%M%S%f'),
        "title": data.get('title', 'Untitled Entry'),
        "text": data.get('text',''),
        "location": data.get('location',''),
        "date": data.get('date', datetime.now().strftime('%Y-%m-%d %H:%M')),
        "mood": mood, "mood_emoji": mood_emoji, "mood_color": mood_color,
        "emojis": data.get('emojis',''),
        "tags": data.get('tags',[]),
        "images": data.get('images',[]),
        "drawing": data.get('drawing',''),
        "theme": get_theme(data.get('location','')),
        "weather": data.get('weather',''),
        "rating": data.get('rating', 3),
    }
    entries.append(entry)
    save_entries(entries)
    return jsonify(entry)

@app.route('/api/entries/<eid>', methods=['PUT'])
def update_entry(eid):
    data = request.json
    entries = load_entries()
    for i, e in enumerate(entries):
        if e['id'] == eid:
            mood, mood_emoji, mood_color = analyze_sentiment(data.get('text', e.get('text','')))
            entries[i] = {**e, **data, "mood": mood, "mood_emoji": mood_emoji, "mood_color": mood_color,
                          "theme": get_theme(data.get('location', e.get('location','')))}
            save_entries(entries)
            return jsonify(entries[i])
    return jsonify({"error": "Not found"}), 404

@app.route('/api/entries/<eid>', methods=['DELETE'])
def delete_entry(eid):
    entries = load_entries()
    entries = [e for e in entries if e['id'] != eid]
    save_entries(entries)
    return jsonify({"ok": True})

@app.route('/api/prompts')
def get_writing_prompts():
    location = request.args.get('location','')
    return jsonify(get_prompts(location))

@app.route('/api/theme')
def get_location_theme():
    location = request.args.get('location','')
    return jsonify(get_theme(location))

@app.route('/api/upload', methods=['POST'])
def upload_image():
    if 'file' not in request.files:
        return jsonify({"error":"No file"}), 400
    f = request.files['file']
    data = f.read()
    b64 = base64.b64encode(data).decode()
    mime = f.content_type or 'image/jpeg'
    return jsonify({"dataUrl": f"data:{mime};base64,{b64}"})

@app.route('/api/export/html')
def export_html():
    entries = load_entries()
    html = generate_html_export(entries)
    buf = io.BytesIO(html.encode())
    buf.seek(0)
    return send_file(buf, mimetype='text/html', as_attachment=True,
                     download_name=f"travel_diary_{datetime.now().strftime('%Y%m%d')}.html")

@app.route('/api/stats')
def get_stats():
    entries = load_entries()
    moods = {}
    locations = {}
    for e in entries:
        moods[e.get('mood','calm')] = moods.get(e.get('mood','calm'), 0) + 1
        loc = e.get('location','Unknown')
        locations[loc] = locations.get(loc, 0) + 1
    return jsonify({"total": len(entries), "moods": moods, "locations": locations})

# ─── Main HTML ────────────────────────────────────────────────────
HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>✈️ Travel E-Diary</title>
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400;0,700;1,400&family=DM+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">
<style>
:root{
  --primary:#c2773a;--primary-dark:#8b4513;--primary-light:#f5e0c8;
  --bg:#fdf9f5;--surface:#fff;--surface2:#faf5ef;
  --text:#2c1810;--text2:#7a5c48;--text3:#a88870;
  --border:#e8d5c0;--shadow:0 2px 16px rgba(100,50,20,.1);
  --r:12px;
}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'DM Sans',sans-serif;background:var(--bg);color:var(--text);min-height:100vh}
/* HEADER */
header{background:linear-gradient(135deg,#2c1810,#5c3020);color:#fff;padding:0 24px;display:flex;align-items:center;justify-content:space-between;height:64px;position:sticky;top:0;z-index:100;box-shadow:0 2px 20px rgba(0,0,0,.3)}
.logo{font-family:'Playfair Display',serif;font-size:1.5rem;font-style:italic;display:flex;align-items:center;gap:10px}
.logo span{font-size:1.8rem}
.header-actions{display:flex;gap:10px}
.btn{padding:8px 16px;border-radius:var(--r);border:none;cursor:pointer;font-family:inherit;font-size:.875rem;font-weight:500;transition:.2s}
.btn-primary{background:var(--primary);color:#fff}
.btn-primary:hover{background:var(--primary-dark)}
.btn-ghost{background:rgba(255,255,255,.15);color:#fff;border:1px solid rgba(255,255,255,.2)}
.btn-ghost:hover{background:rgba(255,255,255,.25)}
.btn-sm{padding:5px 12px;font-size:.8rem}
/* LAYOUT */
.layout{display:grid;grid-template-columns:320px 1fr;min-height:calc(100vh - 64px)}
/* SIDEBAR */
.sidebar{background:var(--surface2);border-right:1px solid var(--border);padding:20px;overflow-y:auto;max-height:calc(100vh - 64px)}
.search-box{width:100%;padding:10px 14px;border-radius:var(--r);border:1px solid var(--border);background:var(--surface);font-family:inherit;font-size:.875rem;margin-bottom:16px}
.search-box:focus{outline:none;border-color:var(--primary);box-shadow:0 0 0 3px rgba(194,119,58,.15)}
.filter-row{display:flex;gap:8px;margin-bottom:16px;flex-wrap:wrap}
.filter-btn{padding:4px 12px;border-radius:20px;border:1px solid var(--border);background:var(--surface);cursor:pointer;font-size:.8rem;transition:.2s;color:var(--text2)}
.filter-btn.active,.filter-btn:hover{background:var(--primary);color:#fff;border-color:var(--primary)}
.entry-card{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:14px;margin-bottom:12px;cursor:pointer;transition:.2s;position:relative}
.entry-card:hover{border-color:var(--primary);box-shadow:var(--shadow)}
.entry-card.active{border-color:var(--primary);border-left:4px solid var(--primary)}
.entry-card .e-date{font-size:.75rem;color:var(--text3);margin-bottom:4px}
.entry-card .e-title{font-family:'Playfair Display',serif;font-size:1rem;font-weight:700;margin-bottom:4px}
.entry-card .e-loc{font-size:.8rem;color:var(--text2);display:flex;align-items:center;gap:4px}
.entry-card .e-mood{position:absolute;top:14px;right:14px;font-size:1.2rem}
.entry-card .e-preview{font-size:.8rem;color:var(--text3);margin-top:6px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.entry-card .e-thumb{width:100%;height:60px;object-fit:cover;border-radius:8px;margin-top:8px}
/* MAIN */
.main{overflow-y:auto;max-height:calc(100vh - 64px)}
/* EDITOR */
.editor{padding:28px;max-width:780px;margin:auto}
.editor-header{display:flex;align-items:center;gap:16px;margin-bottom:24px}
.theme-badge{padding:6px 14px;border-radius:20px;font-size:.8rem;font-weight:600;color:#fff}
.field-group{margin-bottom:18px}
label{font-size:.8rem;font-weight:600;color:var(--text2);text-transform:uppercase;letter-spacing:.05em;display:block;margin-bottom:6px}
.inp{width:100%;padding:10px 14px;border-radius:var(--r);border:1px solid var(--border);background:var(--surface);font-family:inherit;font-size:.9rem;transition:.2s}
.inp:focus{outline:none;border-color:var(--primary);box-shadow:0 0 0 3px rgba(194,119,58,.12)}
textarea.inp{resize:vertical;min-height:160px;line-height:1.7}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.row3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}
/* TOOLBAR */
.toolbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding:10px 14px;background:var(--surface2);border:1px solid var(--border);border-radius:var(--r);margin-bottom:8px}
.tool-btn{padding:6px 10px;border-radius:8px;border:1px solid var(--border);background:var(--surface);cursor:pointer;font-size:.85rem;transition:.15s;color:var(--text)}
.tool-btn:hover{background:var(--primary-light);border-color:var(--primary);color:var(--primary-dark)}
.emoji-grid{display:flex;flex-wrap:wrap;gap:4px;padding:10px;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);margin-bottom:12px;display:none}
.emoji-grid.show{display:flex}
.emoji-btn{font-size:1.4rem;cursor:pointer;padding:4px;border-radius:4px;transition:.15s}
.emoji-btn:hover{background:var(--primary-light)}
/* DRAWING */
.drawing-section{background:var(--surface2);border:1px solid var(--border);border-radius:var(--r);padding:16px;margin-bottom:18px}
.canvas-tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px}
canvas#drawingCanvas{border:1px solid var(--border);border-radius:8px;display:block;width:100%;cursor:crosshair;touch-action:none;background:#fff}
/* IMAGES */
.images-preview{display:flex;flex-wrap:wrap;gap:10px;margin-top:10px}
.img-thumb{position:relative;width:90px;height:90px}
.img-thumb img{width:100%;height:100%;object-fit:cover;border-radius:8px;border:1px solid var(--border)}
.img-del{position:absolute;top:-6px;right:-6px;background:#ef4444;color:#fff;border:none;border-radius:50%;width:20px;height:20px;font-size:.7rem;cursor:pointer;display:flex;align-items:center;justify-content:center}
/* PROMPT */
.prompt-box{background:linear-gradient(135deg,var(--primary-light),#e8f4fd);border:1px solid var(--border);border-radius:var(--r);padding:16px;margin-bottom:18px;cursor:pointer;transition:.2s}
.prompt-box:hover{box-shadow:var(--shadow)}
.prompt-box .p-label{font-size:.75rem;font-weight:600;color:var(--primary-dark);text-transform:uppercase;letter-spacing:.08em;margin-bottom:6px;display:flex;align-items:center;gap:6px}
.prompt-box .p-text{font-family:'Playfair Display',serif;font-style:italic;color:var(--text);font-size:.95rem;line-height:1.6}
/* STARS */
.stars{display:flex;gap:4px}
.star{font-size:1.4rem;cursor:pointer;color:#ddd;transition:.15s}
.star.active,.star:hover{color:#f59e0b}
/* TAGS */
.tags-input{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:8px 10px;border:1px solid var(--border);border-radius:var(--r);background:var(--surface);min-height:42px}
.tag{background:var(--primary-light);color:var(--primary-dark);padding:3px 10px;border-radius:20px;font-size:.8rem;display:flex;align-items:center;gap:4px}
.tag button{background:none;border:none;cursor:pointer;color:var(--primary-dark);font-size:.9rem;padding:0;line-height:1}
.tag-inp{border:none;outline:none;font-family:inherit;font-size:.875rem;background:transparent;min-width:80px;flex:1}
/* STATS */
.stats-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:24px}
.stat-card{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:16px;text-align:center}
.stat-card .s-num{font-size:2rem;font-weight:700;color:var(--primary)}
.stat-card .s-label{font-size:.8rem;color:var(--text3);margin-top:4px}
/* MOOD CHART */
.mood-bars{display:flex;gap:12px;flex-wrap:wrap;margin-top:8px}
.mood-bar{flex:1;min-width:80px;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:12px;text-align:center}
.mood-bar .bar-emoji{font-size:1.5rem}
.mood-bar .bar-count{font-size:1.2rem;font-weight:700;color:var(--text)}
.mood-bar .bar-name{font-size:.75rem;color:var(--text3);text-transform:capitalize}
/* EMPTY */
.empty{text-align:center;padding:60px 20px;color:var(--text3)}
.empty .e-icon{font-size:4rem;margin-bottom:16px}
.empty h3{font-family:'Playfair Display',serif;font-size:1.5rem;margin-bottom:8px;color:var(--text2)}
/* VIEW */
.view-entry{padding:28px;max-width:780px;margin:auto;animation:fadeIn .3s}
@keyframes fadeIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
.view-header{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:24px}
.view-title{font-family:'Playfair Display',serif;font-size:2rem;font-weight:700;line-height:1.2;margin-bottom:8px}
.view-meta{display:flex;gap:12px;flex-wrap:wrap;color:var(--text3);font-size:.875rem;align-items:center}
.view-meta span{display:flex;align-items:center;gap:4px}
.view-body{line-height:1.9;font-size:1rem;color:var(--text);white-space:pre-wrap;margin-bottom:24px}
.view-images{display:flex;flex-wrap:wrap;gap:12px;margin-bottom:16px}
.view-images img{max-width:200px;border-radius:10px;box-shadow:var(--shadow);cursor:pointer;transition:.2s}
.view-images img:hover{transform:scale(1.02)}
/* COLOR PICKER */
input[type=color]{width:32px;height:32px;border:none;border-radius:4px;cursor:pointer;padding:0}
input[type=range]{cursor:pointer}
/* TOAST */
.toast{position:fixed;bottom:24px;right:24px;background:#2c1810;color:#fff;padding:12px 20px;border-radius:var(--r);font-size:.875rem;z-index:9999;transform:translateY(100px);opacity:0;transition:.3s;display:flex;align-items:center;gap:8px}
.toast.show{transform:none;opacity:1}
/* LIGHTBOX */
.lightbox{position:fixed;inset:0;background:rgba(0,0,0,.85);z-index:9999;display:none;align-items:center;justify-content:center}
.lightbox.show{display:flex}
.lightbox img{max-width:90vw;max-height:90vh;border-radius:10px}
.lightbox-close{position:absolute;top:20px;right:24px;color:#fff;font-size:2rem;cursor:pointer;background:none;border:none}
/* SCROLLBAR */
::-webkit-scrollbar{width:6px}::-webkit-scrollbar-track{background:transparent}::-webkit-scrollbar-thumb{background:var(--border);border-radius:3px}
@media(max-width:768px){.layout{grid-template-columns:1fr}.sidebar{max-height:none;border-right:none;border-bottom:1px solid var(--border)}.row2,.row3{grid-template-columns:1fr}.stats-grid{grid-template-columns:1fr 1fr}}
</style>
</head>
<body>

<header>
  <div class="logo"><span>✈️</span> Travel E-Diary</div>
  <div class="header-actions">
    <button class="btn btn-ghost btn-sm" onclick="showView('stats')">📊 Stats</button>
    <button class="btn btn-ghost btn-sm" onclick="exportHTML()">⬇️ Export HTML</button>
    <button class="btn btn-primary btn-sm" onclick="newEntry()">+ New Entry</button>
  </div>
</header>

<div class="layout">
  <!-- SIDEBAR -->
  <div class="sidebar">
    <input class="search-box" type="text" placeholder="🔍 Search entries..." oninput="filterEntries(this.value)" id="searchBox">
    <div class="filter-row" id="moodFilter">
      <button class="filter-btn active" onclick="setMoodFilter('')" data-mood="">All</button>
      <button class="filter-btn" onclick="setMoodFilter('happy')" data-mood="happy">😊 Happy</button>
      <button class="filter-btn" onclick="setMoodFilter('excited')" data-mood="excited">🎉 Excited</button>
      <button class="filter-btn" onclick="setMoodFilter('calm')" data-mood="calm">😌 Calm</button>
      <button class="filter-btn" onclick="setMoodFilter('reflective')" data-mood="reflective">🤔 Reflect</button>
      <button class="filter-btn" onclick="setMoodFilter('stressed')" data-mood="stressed">😓 Stressed</button>
    </div>
    <div id="entriesList"></div>
  </div>

  <!-- MAIN -->
  <div class="main" id="mainArea">
    <!-- Welcome Screen -->
    <div id="welcomeView" class="empty" style="padding-top:80px">
      <div class="e-icon">🗺️</div>
      <h3>Your Journey Awaits</h3>
      <p>Capture every moment, emotion, and discovery from your travels.</p>
      <br>
      <button class="btn btn-primary" onclick="newEntry()">✍️ Write Your First Entry</button>
    </div>

    <!-- Entry View -->
    <div id="entryView" style="display:none"></div>

    <!-- Editor View -->
    <div id="editorView" style="display:none">
      <div class="editor">
        <div class="editor-header">
          <h2 id="editorTitle" style="font-family:'Playfair Display',serif;font-size:1.4rem">New Entry</h2>
          <div id="themeBadge" class="theme-badge" style="background:var(--primary)">✈️ Wanderer</div>
        </div>

        <!-- Writing Prompt -->
        <div class="prompt-box" id="promptBox" onclick="usePrompt()">
          <div class="p-label">✨ Writing Prompt <span style="color:var(--text3);font-weight:400">(click to use)</span></div>
          <div class="p-text" id="promptText">Loading prompt...</div>
        </div>

        <div class="row2">
          <div class="field-group">
            <label>Title</label>
            <input class="inp" id="entryTitle" placeholder="Day 1 in Tokyo..." type="text">
          </div>
          <div class="field-group">
            <label>Location / Country</label>
            <input class="inp" id="entryLocation" placeholder="Tokyo, Japan" type="text" oninput="onLocationChange(this.value)">
          </div>
        </div>

        <div class="row3">
          <div class="field-group">
            <label>Date & Time</label>
            <input class="inp" id="entryDate" type="datetime-local">
          </div>
          <div class="field-group">
            <label>Weather</label>
            <select class="inp" id="entryWeather">
              <option value="">Select...</option>
              <option>☀️ Sunny</option><option>⛅ Partly Cloudy</option>
              <option>🌧️ Rainy</option><option>❄️ Snowy</option>
              <option>🌫️ Foggy</option><option>🌤️ Clear</option>
              <option>⛈️ Stormy</option><option>🌈 Rainbow</option>
            </select>
          </div>
          <div class="field-group">
            <label>Rating</label>
            <div class="stars" id="starsWidget">
              <span class="star" onclick="setRating(1)">★</span>
              <span class="star" onclick="setRating(2)">★</span>
              <span class="star" onclick="setRating(3)">★</span>
              <span class="star active" onclick="setRating(4)">★</span>
              <span class="star active" onclick="setRating(5)">★</span>
            </div>
          </div>
        </div>

        <div class="field-group">
          <label>Journal Entry</label>
          <div class="toolbar">
            <button class="tool-btn" onclick="insertFormat('**','**')">B</button>
            <button class="tool-btn" onclick="insertFormat('*','*')"><i>I</i></button>
            <button class="tool-btn" onclick="insertFormat('\n• ','')">• List</button>
            <button class="tool-btn" onclick="toggleEmojis()">😊 Emojis</button>
            <button class="tool-btn" onclick="cyclePrompt()">💡 New Prompt</button>
            <span style="flex:1"></span>
            <span id="charCount" style="font-size:.75rem;color:var(--text3)">0 chars</span>
          </div>
          <div class="emoji-grid" id="emojiGrid">
            <span class="emoji-btn" onclick="addEmojiToText('😊')">😊</span>
            <span class="emoji-btn" onclick="addEmojiToText('🎉')">🎉</span>
            <span class="emoji-btn" onclick="addEmojiToText('❤️')">❤️</span>
            <span class="emoji-btn" onclick="addEmojiToText('🌟')">🌟</span>
            <span class="emoji-btn" onclick="addEmojiToText('🗺️')">🗺️</span>
            <span class="emoji-btn" onclick="addEmojiToText('🍜')">🍜</span>
            <span class="emoji-btn" onclick="addEmojiToText('🏛️')">🏛️</span>
            <span class="emoji-btn" onclick="addEmojiToText('🌸')">🌸</span>
            <span class="emoji-btn" onclick="addEmojiToText('🌊')">🌊</span>
            <span class="emoji-btn" onclick="addEmojiToText('⛰️')">⛰️</span>
            <span class="emoji-btn" onclick="addEmojiToText('🚂')">🚂</span>
            <span class="emoji-btn" onclick="addEmojiToText('🛕')">🛕</span>
            <span class="emoji-btn" onclick="addEmojiToText('🌅')">🌅</span>
            <span class="emoji-btn" onclick="addEmojiToText('🌃')">🌃</span>
            <span class="emoji-btn" onclick="addEmojiToText('📸')">📸</span>
            <span class="emoji-btn" onclick="addEmojiToText('🎭')">🎭</span>
            <span class="emoji-btn" onclick="addEmojiToText('🎨')">🎨</span>
            <span class="emoji-btn" onclick="addEmojiToText('🍣')">🍣</span>
            <span class="emoji-btn" onclick="addEmojiToText('🏖️')">🏖️</span>
            <span class="emoji-btn" onclick="addEmojiToText('🌴')">🌴</span>
            <span class="emoji-btn" onclick="addEmojiToText('😂')">😂</span>
            <span class="emoji-btn" onclick="addEmojiToText('😍')">😍</span>
            <span class="emoji-btn" onclick="addEmojiToText('🤩')">🤩</span>
            <span class="emoji-btn" onclick="addEmojiToText('😴')">😴</span>
          </div>
          <textarea class="inp" id="entryText" placeholder="Write about your day..." oninput="updateCharCount()" rows="8"></textarea>
        </div>

        <!-- Tags -->
        <div class="field-group">
          <label>Tags</label>
          <div class="tags-input" id="tagsContainer" onclick="document.getElementById('tagInput').focus()">
            <input class="tag-inp" id="tagInput" placeholder="Add tag + Enter" onkeydown="addTag(event)">
          </div>
        </div>

        <!-- Photos -->
        <div class="field-group">
          <label>Photos</label>
          <button class="btn btn-ghost" style="color:var(--text);border:1px dashed var(--border);width:100%;padding:20px" onclick="document.getElementById('photoInput').click()">📷 Click to upload photos</button>
          <input type="file" id="photoInput" accept="image/*" multiple style="display:none" onchange="uploadPhotos(this)">
          <div class="images-preview" id="imagesPreview"></div>
        </div>

        <!-- Drawing -->
        <div class="field-group">
          <label>Sketch / Drawing</label>
          <div class="drawing-section">
            <div class="canvas-tools">
              <label style="font-size:.75rem;margin-bottom:0">Color:</label>
              <input type="color" id="brushColor" value="#c2773a">
              <label style="font-size:.75rem;margin-bottom:0">Size:</label>
              <input type="range" id="brushSize" min="1" max="30" value="4" style="width:80px">
              <button class="tool-btn btn-sm" onclick="setTool('pen')">🖊️ Pen</button>
              <button class="tool-btn btn-sm" onclick="setTool('eraser')">🧹 Eraser</button>
              <button class="tool-btn btn-sm" onclick="clearCanvas()">🗑️ Clear</button>
              <button class="tool-btn btn-sm" onclick="fillCanvas()">🎨 Fill BG</button>
            </div>
            <canvas id="drawingCanvas" width="700" height="220"></canvas>
          </div>
        </div>

        <div style="display:flex;gap:12px;justify-content:flex-end;margin-top:8px">
          <button class="btn btn-ghost" onclick="cancelEditor()" style="color:var(--text2)">Cancel</button>
          <button class="btn btn-primary" onclick="saveEntry()">💾 Save Entry</button>
        </div>
      </div>
    </div>

    <!-- Stats View -->
    <div id="statsView" style="display:none">
      <div class="editor">
        <h2 style="font-family:'Playfair Display',serif;font-size:1.6rem;margin-bottom:24px">📊 Journey Stats</h2>
        <div class="stats-grid" id="statsGrid"></div>
        <h3 style="font-family:'Playfair Display',serif;margin-bottom:12px">Mood Breakdown</h3>
        <div class="mood-bars" id="moodBars"></div>
        <h3 style="font-family:'Playfair Display',serif;margin:24px 0 12px">Locations Visited</h3>
        <div id="locationList"></div>
      </div>
    </div>
  </div>
</div>

<!-- Toast -->
<div class="toast" id="toast">✅ Saved!</div>

<!-- Lightbox -->
<div class="lightbox" id="lightbox" onclick="closeLightbox()">
  <button class="lightbox-close" onclick="closeLightbox()">✕</button>
  <img id="lightboxImg" src="">
</div>

<script>
// ── State ────────────────────────────────────────────────────────
let entries = [];
let currentId = null;
let editId = null;
let moodFilter = '';
let searchQ = '';
let tags = [];
let images = [];
let rating = 3;
let prompts = [];
let promptIdx = 0;
let isDrawing = false;
let lastX = 0, lastY = 0;
let tool = 'pen';
const canvas = document.getElementById('drawingCanvas');
const ctx = canvas.getContext('2d');

// ── Init ─────────────────────────────────────────────────────────
async function init() {
  await loadEntries();
  setupCanvas();
  setDefaultDate();
  loadPrompts('');
}

async function loadEntries() {
  const r = await fetch('/api/entries');
  entries = await r.json();
  renderSidebar();
}

function renderSidebar() {
  const list = document.getElementById('entriesList');
  let filtered = entries.filter(e => {
    const matchMood = !moodFilter || e.mood === moodFilter;
    const matchSearch = !searchQ || [e.title, e.text, e.location].join(' ').toLowerCase().includes(searchQ);
    return matchMood && matchSearch;
  }).sort((a,b) => b.date > a.date ? 1 : -1);

  if (!filtered.length) {
    list.innerHTML = '<div class="empty" style="padding:30px 0"><div style="font-size:2rem">📝</div><p>No entries yet</p></div>';
    return;
  }
  list.innerHTML = filtered.map(e => {
    const t = e.theme || {};
    const imgThumb = e.images && e.images[0] ? `<img class="e-thumb" src="${e.images[0]}">` : '';
    return `<div class="entry-card ${e.id === currentId ? 'active' : ''}" onclick="viewEntry('${e.id}')" style="border-left:4px solid ${t.primary || '#c2773a'}">
      <div class="e-date">${fmtDate(e.date)}</div>
      <div class="e-title">${e.title || 'Untitled'}</div>
      <div class="e-loc">${t.emoji || '📍'} ${e.location || 'Unknown'} · ${e.weather || ''}</div>
      <div class="e-mood">${e.mood_emoji || '😌'}</div>
      <div class="e-preview">${e.text || ''}</div>
      ${imgThumb}
    </div>`;
  }).join('');
}

function fmtDate(d) {
  if (!d) return '';
  try { return new Date(d).toLocaleDateString('en-US', {month:'short', day:'numeric', year:'numeric'}); }
  catch { return d; }
}

// ── View Entry ───────────────────────────────────────────────────
function viewEntry(id) {
  currentId = id;
  const e = entries.find(x => x.id === id);
  if (!e) return;
  const t = e.theme || {};
  renderSidebar();
  const imgs = (e.images||[]).map(src => `<img src="${src}" onclick="openLightbox('${src}')" style="max-width:180px;border-radius:10px;box-shadow:0 2px 12px rgba(0,0,0,.12);cursor:pointer;transition:.2s">`).join('');
  const drawing = e.drawing ? `<img src="${e.drawing}" style="max-width:100%;border-radius:10px;border:1px solid var(--border);margin-top:12px">` : '';
  const stars = '★'.repeat(e.rating||3) + '☆'.repeat(5-(e.rating||3));
  const tagHtml = (e.tags||[]).map(tg => `<span class="tag">#${tg}</span>`).join('');
  const view = document.getElementById('entryView');
  view.innerHTML = `<div class="view-entry">
    <div class="view-header">
      <div>
        <div class="view-meta" style="margin-bottom:8px">
          <span style="background:${t.gradient||'var(--primary)'};-webkit-background-clip:text;-webkit-text-fill-color:transparent;font-weight:700;font-size:.9rem">${t.emoji||'✈️'} ${t.name||'Journal'}</span>
        </div>
        <div class="view-title">${e.title || 'Untitled'}</div>
        <div class="view-meta">
          <span>📅 ${fmtDate(e.date)}</span>
          <span>📍 ${e.location||'Unknown'}</span>
          <span>${e.mood_emoji||'😌'} ${e.mood||'calm'}</span>
          ${e.weather ? `<span>${e.weather}</span>` : ''}
          <span style="color:#f59e0b">${stars}</span>
        </div>
      </div>
      <div style="display:flex;gap:8px">
        <button class="btn btn-ghost" style="color:var(--text2);border-color:var(--border)" onclick="editEntry('${e.id}')">✏️ Edit</button>
        <button class="btn" style="background:#fee2e2;color:#ef4444;border:1px solid #fca5a5" onclick="deleteEntry('${e.id}')">🗑️</button>
      </div>
    </div>
    ${e.emojis ? `<div style="font-size:2rem;margin-bottom:16px">${e.emojis}</div>` : ''}
    <div class="view-body">${e.text||''}</div>
    ${(e.images||[]).length ? `<div class="view-images">${imgs}</div>` : ''}
    ${drawing}
    ${tagHtml ? `<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:12px">${tagHtml}</div>` : ''}
  </div>`;
  showView('entry');
}

// ── New / Edit Entry ─────────────────────────────────────────────
function newEntry() {
  editId = null;
  tags = []; images = [];
  document.getElementById('entryTitle').value = '';
  document.getElementById('entryLocation').value = '';
  document.getElementById('entryText').value = '';
  document.getElementById('entryWeather').value = '';
  document.getElementById('imagesPreview').innerHTML = '';
  document.getElementById('tagsContainer').innerHTML = '<input class="tag-inp" id="tagInput" placeholder="Add tag + Enter" onkeydown="addTag(event)">';
  clearCanvas();
  setDefaultDate();
  setRating(3);
  updateThemeBadge('');
  loadPrompts('');
  showView('editor');
  document.getElementById('editorTitle').textContent = 'New Entry';
}

function editEntry(id) {
  const e = entries.find(x => x.id === id);
  if (!e) return;
  editId = id;
  tags = [...(e.tags||[])];
  images = [...(e.images||[])];
  document.getElementById('entryTitle').value = e.title||'';
  document.getElementById('entryLocation').value = e.location||'';
  document.getElementById('entryText').value = e.text||'';
  document.getElementById('entryWeather').value = e.weather||'';
  setDefaultDate(e.date);
  setRating(e.rating||3);
  renderTags();
  renderImages();
  updateThemeBadge(e.location||'');
  loadPrompts(e.location||'');
  if (e.drawing) {
    const img = new Image();
    img.onload = () => ctx.drawImage(img, 0, 0);
    img.src = e.drawing;
  } else clearCanvas();
  showView('editor');
  document.getElementById('editorTitle').textContent = 'Edit Entry';
}

async function saveEntry() {
  const title = document.getElementById('entryTitle').value || 'Untitled';
  const text = document.getElementById('entryText').value;
  const location = document.getElementById('entryLocation').value;
  const date = document.getElementById('entryDate').value.replace('T',' ') || new Date().toLocaleString();
  const weather = document.getElementById('entryWeather').value;
  const drawing = isCanvasBlank() ? '' : canvas.toDataURL('image/png');
  const payload = { title, text, location, date, weather, rating, tags, images, drawing };
  const method = editId ? 'PUT' : 'POST';
  const url = editId ? `/api/entries/${editId}` : '/api/entries';
  const r = await fetch(url, { method, headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload) });
  const saved = await r.json();
  if (editId) {
    entries = entries.map(e => e.id === editId ? saved : e);
  } else {
    entries.push(saved);
  }
  renderSidebar();
  currentId = saved.id;
  viewEntry(saved.id);
  showToast(editId ? '✅ Entry updated!' : '🎉 Entry saved!');
  editId = null;
}

async function deleteEntry(id) {
  if (!confirm('Delete this entry?')) return;
  await fetch(`/api/entries/${id}`, {method:'DELETE'});
  entries = entries.filter(e => e.id !== id);
  currentId = null;
  renderSidebar();
  showView('welcome');
  showToast('🗑️ Entry deleted');
}

function cancelEditor() {
  if (currentId) viewEntry(currentId);
  else showView('welcome');
}

// ── Stats ────────────────────────────────────────────────────────
async function showStats() {
  const r = await fetch('/api/stats');
  const stats = await r.json();
  document.getElementById('statsGrid').innerHTML = `
    <div class="stat-card"><div class="s-num">${stats.total}</div><div class="s-label">Total Entries</div></div>
    <div class="stat-card"><div class="s-num">${Object.keys(stats.locations||{}).length}</div><div class="s-label">Locations</div></div>
    <div class="stat-card"><div class="s-num">${Object.keys(stats.moods||{}).length}</div><div class="s-label">Mood Types</div></div>`;
  const moodEmojis = {happy:'😊',excited:'🎉',calm:'😌',reflective:'🤔',stressed:'😓'};
  document.getElementById('moodBars').innerHTML = Object.entries(stats.moods||{}).map(([m,c]) =>
    `<div class="mood-bar"><div class="bar-emoji">${moodEmojis[m]||'😐'}</div><div class="bar-count">${c}</div><div class="bar-name">${m}</div></div>`).join('') || '<p style="color:var(--text3)">No entries yet</p>';
  document.getElementById('locationList').innerHTML = Object.entries(stats.locations||{}).sort((a,b)=>b[1]-a[1]).map(([l,c]) =>
    `<div style="display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid var(--border)">
      <span style="font-size:1.1rem">📍</span><span style="flex:1">${l}</span>
      <span style="background:var(--primary-light);color:var(--primary-dark);padding:2px 10px;border-radius:20px;font-size:.8rem;font-weight:600">${c} ${c===1?'entry':'entries'}</span>
    </div>`).join('') || '<p style="color:var(--text3)">No entries yet</p>';
  showView('stats');
}

function showView(v) {
  ['welcome','entry','editor','stats'].forEach(id => {
    const el = document.getElementById(id+'View');
    if (el) el.style.display = 'none';
  });
  if (v === 'stats') { showStats(); return; }
  const el = document.getElementById(v+'View');
  if (el) el.style.display = '';
}

// ── Location / Theme ─────────────────────────────────────────────
async function onLocationChange(loc) {
  updateThemeBadge(loc);
  if (loc.length > 2) loadPrompts(loc);
}

async function updateThemeBadge(loc) {
  const r = await fetch(`/api/theme?location=${encodeURIComponent(loc)}`);
  const t = await r.json();
  const badge = document.getElementById('themeBadge');
  badge.textContent = `${t.emoji} ${t.name}`;
  badge.style.background = t.primary;
}

async function loadPrompts(loc) {
  const r = await fetch(`/api/prompts?location=${encodeURIComponent(loc)}`);
  prompts = await r.json();
  promptIdx = Math.floor(Math.random() * prompts.length);
  document.getElementById('promptText').textContent = prompts[promptIdx];
}

function cyclePrompt() {
  promptIdx = (promptIdx + 1) % prompts.length;
  document.getElementById('promptText').textContent = prompts[promptIdx];
}

function usePrompt() {
  const ta = document.getElementById('entryText');
  const p = prompts[promptIdx];
  ta.value += (ta.value ? '\n\n' : '') + p + '\n';
  ta.focus();
  updateCharCount();
}

// ── Filters ──────────────────────────────────────────────────────
function filterEntries(q) {
  searchQ = q.toLowerCase();
  renderSidebar();
}

function setMoodFilter(mood) {
  moodFilter = mood;
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.toggle('active', b.dataset.mood === mood));
  renderSidebar();
}

// ── Tags ─────────────────────────────────────────────────────────
function addTag(e) {
  if (e.key !== 'Enter' && e.key !== ',') return;
  e.preventDefault();
  const v = e.target.value.trim().replace(/^#/,'');
  if (v && !tags.includes(v)) { tags.push(v); renderTags(); }
  e.target.value = '';
}

function removeTag(t) { tags = tags.filter(x => x !== t); renderTags(); }

function renderTags() {
  const c = document.getElementById('tagsContainer');
  c.innerHTML = tags.map(t => `<span class="tag">#${t}<button onclick="removeTag('${t}')">×</button></span>`).join('') +
    '<input class="tag-inp" id="tagInput" placeholder="Add tag + Enter" onkeydown="addTag(event)">';
}

// ── Images ───────────────────────────────────────────────────────
async function uploadPhotos(input) {
  for (const f of input.files) {
    const fd = new FormData();
    fd.append('file', f);
    const r = await fetch('/api/upload', {method:'POST', body:fd});
    const data = await r.json();
    if (data.dataUrl) { images.push(data.dataUrl); renderImages(); }
  }
  input.value = '';
}

function removeImage(i) { images.splice(i,1); renderImages(); }

function renderImages() {
  document.getElementById('imagesPreview').innerHTML = images.map((src,i) =>
    `<div class="img-thumb"><img src="${src}"><button class="img-del" onclick="removeImage(${i})">✕</button></div>`).join('');
}

// ── Drawing ──────────────────────────────────────────────────────
function setupCanvas() {
  const resize = () => {
    const w = canvas.parentElement.clientWidth - 32;
    canvas.style.width = w + 'px';
  };
  resize();
  window.addEventListener('resize', resize);

  canvas.addEventListener('mousedown', startDraw);
  canvas.addEventListener('mousemove', draw);
  canvas.addEventListener('mouseup', stopDraw);
  canvas.addEventListener('mouseleave', stopDraw);
  canvas.addEventListener('touchstart', e => { e.preventDefault(); startDraw(e.touches[0]); }, {passive:false});
  canvas.addEventListener('touchmove', e => { e.preventDefault(); draw(e.touches[0]); }, {passive:false});
  canvas.addEventListener('touchend', stopDraw);
}

function getPos(e) {
  const rect = canvas.getBoundingClientRect();
  const scaleX = canvas.width / rect.width;
  const scaleY = canvas.height / rect.height;
  return { x: (e.clientX - rect.left) * scaleX, y: (e.clientY - rect.top) * scaleY };
}

function startDraw(e) {
  isDrawing = true;
  const {x,y} = getPos(e);
  lastX = x; lastY = y;
}

function draw(e) {
  if (!isDrawing) return;
  const {x,y} = getPos(e);
  ctx.beginPath();
  if (tool === 'eraser') {
    ctx.globalCompositeOperation = 'destination-out';
    ctx.strokeStyle = 'rgba(0,0,0,1)';
    ctx.lineWidth = parseInt(document.getElementById('brushSize').value) * 3;
  } else {
    ctx.globalCompositeOperation = 'source-over';
    ctx.strokeStyle = document.getElementById('brushColor').value;
    ctx.lineWidth = parseInt(document.getElementById('brushSize').value);
  }
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.moveTo(lastX, lastY);
  ctx.lineTo(x, y);
  ctx.stroke();
  lastX = x; lastY = y;
}

function stopDraw() { isDrawing = false; }

function setTool(t) { tool = t; }

function clearCanvas() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.globalCompositeOperation = 'source-over';
}

function fillCanvas() {
  const color = document.getElementById('brushColor').value;
  ctx.fillStyle = color + '22';
  ctx.fillRect(0, 0, canvas.width, canvas.height);
}

function isCanvasBlank() {
  const d = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
  return !d.some(c => c !== 0);
}

// ── Misc UI ──────────────────────────────────────────────────────
function setRating(n) {
  rating = n;
  document.querySelectorAll('.star').forEach((s,i) => s.classList.toggle('active', i < n));
}

function setDefaultDate(v) {
  const now = v ? new Date(v) : new Date();
  const pad = n => String(n).padStart(2,'0');
  document.getElementById('entryDate').value = `${now.getFullYear()}-${pad(now.getMonth()+1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

function updateCharCount() {
  const n = document.getElementById('entryText').value.length;
  document.getElementById('charCount').textContent = `${n} chars`;
}

function insertFormat(before, after) {
  const ta = document.getElementById('entryText');
  const s = ta.selectionStart, e = ta.selectionEnd;
  const selected = ta.value.substring(s, e);
  ta.value = ta.value.substring(0,s) + before + selected + after + ta.value.substring(e);
  ta.selectionStart = s + before.length;
  ta.selectionEnd = e + before.length;
  ta.focus();
}

function toggleEmojis() {
  document.getElementById('emojiGrid').classList.toggle('show');
}

function addEmojiToText(emoji) {
  const ta = document.getElementById('entryText');
  const s = ta.selectionStart;
  ta.value = ta.value.substring(0,s) + emoji + ta.value.substring(s);
  ta.selectionStart = ta.selectionEnd = s + emoji.length;
  ta.focus();
}

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2500);
}

function openLightbox(src) {
  document.getElementById('lightboxImg').src = src;
  document.getElementById('lightbox').classList.add('show');
}

function closeLightbox() {
  document.getElementById('lightbox').classList.remove('show');
}

async function exportHTML() {
  window.location.href = '/api/export/html';
  showToast('📥 Downloading HTML export...');
}

init();
</script>
</body>
</html>"""

@app.route('/')
def index():
    return HTML

if __name__ == '__main__':
    print("\n" + "="*55)
    print("  ✈️  Travel E-Diary — Starting up!")
    print("="*55)
    print(f"  📂 Data stored in: {DATA_DIR.absolute()}")
    print(f"  🌐 Open in browser: http://localhost:5000")
    print("  🛑 Press Ctrl+C to stop")
    print("="*55 + "\n")
    app.run(debug=True, port=5000)