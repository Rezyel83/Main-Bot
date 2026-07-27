from flask import Blueprint, session, redirect, url_for, request, current_app
from functools import wraps
from app import dget, bguilds, uguilds, runasync

bp = Blueprint("rl_bracket", __name__)

BRACKET_CSS = """
*{margin:0;padding:0;box-sizing:border-box}
:root{--p:#8b5cf6;--pd:#7c3aed}
body{font-family:system-ui,sans-serif;background:#0a0a12;color:#e5e7eb;min-height:100vh}
.nav{background:#0d0d14;border-bottom:1px solid #1e1b2e;padding:.875rem 1.5rem;display:flex;justify-content:space-between;align-items:center;position:sticky;top:0;z-index:100}
.logo{font-size:1.1rem;font-weight:700;color:var(--p)}
.btn{padding:.45rem .9rem;border-radius:7px;font-size:.82rem;font-weight:500;cursor:pointer;border:none;transition:all .15s}
.bp{background:var(--p);color:#fff}.bp:hover{background:var(--pd)}
.bs{background:#1e1b2e;color:#d1d5db}.bs:hover{background:#2a2740}
.wrap{padding:1.5rem;max-width:1200px;margin:0 auto}
.bracket{display:flex;gap:2rem;overflow-x:auto;padding-bottom:1rem}
.round{display:flex;flex-direction:column;justify-content:space-around;min-width:180px}
.round-title{font-size:.75rem;font-weight:600;color:#6b7280;text-transform:uppercase;letter-spacing:.06em;margin-bottom:1rem;text-align:center}
.match{background:#111120;border:1px solid #1e1b2e;border-radius:8px;margin:auto;width:100%;margin-bottom:1rem;overflow:hidden}
.team-slot{padding:.6rem .875rem;border-bottom:1px solid #1e1b2e;display:flex;justify-content:space-between;align-items:center;cursor:pointer;transition:all .15s}
.team-slot:last-child{border-bottom:none}
.team-slot:hover{background:rgba(139,92,246,.08)}
.team-slot.winner{background:rgba(139,92,246,.15);color:var(--p);font-weight:600}
.team-slot input{background:transparent;border:none;color:inherit;font-size:.85rem;width:100%;outline:none}
.team-slot input::placeholder{color:#374151}
.score-inp{width:35px;background:#1a1a2e;border:1px solid #2d2b4e;border-radius:4px;color:#fff;font-size:.8rem;padding:.2rem .4rem;text-align:center}
.controls{background:#111120;border:1px solid #1e1b2e;border-radius:10px;padding:1rem;margin-bottom:1.5rem;display:flex;gap:.75rem;align-items:center;flex-wrap:wrap}
.sel{padding:.5rem .75rem;background:#1a1a2e;border:1px solid #2d2b4e;border-radius:7px;color:#fff;font-size:.85rem}
.sel:focus{outline:none;border-color:var(--p)}
"""

def _lreq(f):
    @wraps(f)
    def dec(*a, **kw):
        gid = kw.get("gid")
        if "user_id" in session:
            ug = uguilds(session.get("access_token", ""))
            bg = {g["id"] for g in bguilds()}
            ug2 = next((x for x in ug if x["id"] == gid), None)
            if ug2 and gid in bg:
                p = int(ug2.get("permissions", 0))
                if p & 0x8 or p & 0x20:
                    return f(*a, **kw)
        pub_uid = session.get("pub_user_id")
        if gid and pub_uid:
            from utils import col, _find
            bot = current_app.bot
            teams = runasync(_find(col("rl_teams"), {"guild_id": int(gid)}), bot) or []
            for t in teams:
                if not isinstance(t, dict): continue
                for m in t.get("members", []):
                    if isinstance(m, dict) and m.get("user_id") == int(pub_uid) and m.get("rolle") in ("Captain", "Team Leader"):
                        return f(*a, **kw)
        return redirect(url_for("auth.login"))
    return dec

def _seed_order(n):
    seeds = [1]
    while len(seeds) < n:
        m = len(seeds) * 2 + 1
        seeds = [x for s in seeds for x in (s, m - s)]
    return seeds

def _build_bracket_html(size):
    rounds = []
    n = size
    round_names = {size: "Vorrunde", size//2: "Viertelfinale", 4: "Halbfinale", 2: "Finale"}
    while n >= 2:
        name = round_names.get(n, f"Runde {n}")
        matches = n // 2
        match_html = ""
        for i in range(matches):
            match_html += f'''
<div class="match">
  <div class="team-slot">
    <input placeholder="Team..." list="teamlist" oninput="this.dataset.auto='false';saveState()">
    <input class="score-inp" type="number" min="0" placeholder="0" oninput="saveState()">
  </div>
  <div class="team-slot">
    <input placeholder="Team..." list="teamlist" oninput="this.dataset.auto='false';saveState()">
    <input class="score-inp" type="number" min="0" placeholder="0" oninput="saveState()">
  </div>
</div>'''
        rounds.append((name, match_html))
        n //= 2

    # Winner
    rounds.append(("🏆 Sieger", '<div class="match"><div class="team-slot" style="background:rgba(234,179,8,.1);color:#eab308"><input placeholder="Sieger" list="teamlist" oninput="this.dataset.auto=\'false\';saveState()"></div></div>'))

    cols = ""
    for name, content in rounds:
        cols += f'<div class="round"><div class="round-title">{name}</div>{content}</div>'
    return cols

@bp.route("/g/<gid>/rl-bracket")
@_lreq
def bracket(gid):
    size = int(request.args.get("size", 8))
    if size not in (8, 16, 32): size = 8
    guild = dget(f"/guilds/{gid}", isbot=True) or {"name": gid}
    gname = guild.get("name", gid)

    from utils import col, _find
    import json
    bot = current_app.bot
    teams = runasync(_find(col("rl_teams"), {"guild_id": int(gid)}), bot) or []
    teams = [t for t in teams if isinstance(t, dict)]
    season_doc = runasync(col("rl_seasons").find_one({"guild_id": int(gid), "active": True}), bot)
    anum = str(season_doc.get("num", 1)) if season_doc else "1"

    def _pts_key(t):
        ss = t.get("season_stats", {}).get(anum, {})
        w, d = ss.get("wins", 0), ss.get("draws", 0)
        gf, ga = ss.get("gf", 0), ss.get("ga", 0)
        return (-(w*3+d), -(gf-ga), -gf, t.get("name",""))

    ranked = sorted(teams, key=_pts_key)
    order = _seed_order(size)
    seed_names = [ranked[s-1].get("name","") if s-1 < len(ranked) else "" for s in order]
    seed_js = json.dumps(seed_names)
    teamlist_opts = "".join(f'<option value="{t.get("name","")}">' for t in teams)

    bracket_html = _build_bracket_html(size)

    size_opts = "".join(f'<option value="{s}" {"selected" if s==size else ""}>{s} Teams</option>' for s in (8,16,32))

    return f'''<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Turnier Bracket — {gname}</title>
<style>{BRACKET_CSS}</style>
</head>
<body>
<datalist id="teamlist">{teamlist_opts}</datalist>
<nav class="nav">
  <div class="logo">🏆 Turnier Bracket — {gname}</div>
  <div style="display:flex;gap:.5rem;align-items:center">
    <a href="javascript:window.close()" class="btn bs">✕ Schließen</a>
  </div>
</nav>
<div class="wrap">
  <div class="controls">
    <label style="color:#6b7280;font-size:.85rem">Bracket Größe:</label>
    <select class="sel" onchange="location.href='/g/{gid}/rl-bracket?size='+this.value">{size_opts}</select>
    <button class="btn bp" onclick="seedBracket()">🌱 Nach Tabelle seeden</button>
    <button class="btn bs" onclick="clearBracket()">🗑️ Zurücksetzen</button>
    <button class="btn bs" onclick="exportBracket()">📋 Kopieren</button>
    <span style="color:#6b7280;font-size:.78rem;margin-left:.5rem">Wird automatisch gespeichert</span>
  </div>
  <div class="bracket" id="bracket">{bracket_html}</div>
</div>
<script>
const KEY = 'rl_bracket_{gid}_{size}';
const SEED_TEAMS = {seed_js};

function seedBracket(){{
  if (!confirm('Runde 1 mit aktueller Season-Tabelle befüllen? Bestehende Namen in Runde 1 werden überschrieben.')) return;
  const firstRoundSlots = document.querySelectorAll('#bracket .round:first-child .team-slot');
  firstRoundSlots.forEach((slot, i) => {{
    const nameInp = slot.querySelector('input');
    if (SEED_TEAMS[i]) {{ nameInp.value = SEED_TEAMS[i]; nameInp.dataset.auto = 'true'; }}
  }});
  saveState();
}}

function autoAdvance(){{
  const rounds = document.querySelectorAll('.round');
  for (let r=0; r<rounds.length-1; r++){{
    const matches = rounds[r].querySelectorAll('.match');
    const nextMatches = rounds[r+1].querySelectorAll('.match');
    matches.forEach((m, i) => {{
      const slots = m.querySelectorAll('.team-slot');
      if (slots.length < 2) return;
      const inputs1 = slots[0].querySelectorAll('input'), inputs2 = slots[1].querySelectorAll('input');
      const n1 = inputs1[0], s1 = inputs1[1], n2 = inputs2[0], s2 = inputs2[1];
      slots[0].classList.remove('winner'); slots[1].classList.remove('winner');
      if (!s1 || !s2 || s1.value === '' || s2.value === '') return;
      const v1 = parseInt(s1.value), v2 = parseInt(s2.value);
      let winnerName = '';
      if (v1 > v2) {{ slots[0].classList.add('winner'); winnerName = n1.value; }}
      else if (v2 > v1) {{ slots[1].classList.add('winner'); winnerName = n2.value; }}
      if (!winnerName) return;
      const nextMatch = nextMatches[Math.floor(i/2)];
      if (!nextMatch) return;
      const nextSlots = nextMatch.querySelectorAll('.team-slot');
      const nextSlot = nextSlots[i % nextSlots.length];
      if (!nextSlot) return;
      const nextInput = nextSlot.querySelector('input');
      if (nextInput.dataset.auto !== 'false') {{
        nextInput.value = winnerName;
        nextInput.dataset.auto = 'true';
      }}
    }});
  }}
}}

function saveState() {{
  const inputs = document.querySelectorAll('#bracket input');
  const vals = [...inputs].map(i => i.value);
  localStorage.setItem(KEY, JSON.stringify(vals));
  autoAdvance();
}}

function loadState() {{
  const saved = localStorage.getItem(KEY);
  if (!saved) return;
  const vals = JSON.parse(saved);
  const inputs = document.querySelectorAll('#bracket input');
  inputs.forEach((inp, i) => {{ if (vals[i] !== undefined) inp.value = vals[i]; }});
  autoAdvance();
}}

function clearBracket() {{
  if (!confirm('Bracket zurücksetzen?')) return;
  localStorage.removeItem(KEY);
  document.querySelectorAll('#bracket input').forEach(i => {{ i.value = ''; i.dataset.auto=''; }});
  document.querySelectorAll('.team-slot').forEach(s => s.classList.remove('winner'));
}}

function exportBracket() {{
  const inputs = document.querySelectorAll('#bracket input');
  let txt = 'Turnier Bracket\\n\\n';
  inputs.forEach(i => {{ if (i.value) txt += i.value + '\\n'; }});
  navigator.clipboard.writeText(txt).then(() => alert('In Zwischenablage kopiert!'));
}}

loadState();
</script>
</body>
</html>'''