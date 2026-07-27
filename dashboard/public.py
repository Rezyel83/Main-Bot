from flask import Blueprint, abort, session, redirect, request, current_app
from urllib.parse import quote
from datetime import datetime, timezone
import requests as hr
import os
from app import dget, runasync

bp = Blueprint("rl_public", __name__)

DAPI = "https://discord.com/api/v10"
DISCORD_CLIENT_ID     = os.getenv("DISCORD_CLIENT_ID", "")
DISCORD_CLIENT_SECRET = os.getenv("DISCORD_CLIENT_SECRET", "")
DISCORD_PUBLIC_REDIRECT_URI = os.getenv("DISCORD_PUBLIC_REDIRECT_URI", "http://localhost:10000/public/callback")

def _wr(w, l, d=0):
    t = w + l + d
    return round(w/t*100) if t else 0

def _my_role(uid, teams):
    for t in teams:
        if not isinstance(t, dict): continue
        for m in t.get("members", []):
            if isinstance(m, dict) and m.get("user_id") == uid:
                rolle = m.get("rolle", "Spieler")
                return t, rolle, rolle in ("Captain", "Team Leader")
        for m in t.get("trainers", []):
            if isinstance(m, dict) and m.get("user_id") == uid:
                return t, "Trainer", False
    return None, None, False

@bp.route("/public/<gid>/rl/login")
def public_login(gid):
    au = (f"https://discord.com/api/oauth2/authorize"
          f"?client_id={DISCORD_CLIENT_ID}"
          f"&redirect_uri={quote(DISCORD_PUBLIC_REDIRECT_URI)}"
          f"&response_type=code&scope={quote('identify')}&state={gid}")
    return redirect(au)

@bp.route("/public/callback")
def public_callback():
    code = request.args.get("code")
    gid = request.args.get("state", "")
    if not code:
        return redirect(f"/public/{gid}/rl")
    try:
        r = hr.post(f"{DAPI}/oauth2/token", data={
            "client_id": DISCORD_CLIENT_ID,
            "client_secret": DISCORD_CLIENT_SECRET,
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": DISCORD_PUBLIC_REDIRECT_URI
        }, timeout=8)
        tok = r.json()
    except:
        return redirect(f"/public/{gid}/rl")
    if not r.ok:
        return redirect(f"/public/{gid}/rl")
    u = dget("/users/@me", token=tok["access_token"])
    if not u:
        return redirect(f"/public/{gid}/rl")
    session["pub_user_id"] = u["id"]
    session["pub_username"] = u["username"]
    session["pub_avatar"] = u.get("avatar")
    return redirect(f"/public/{gid}/rl")

@bp.route("/public/<gid>/rl/logout")
def public_logout(gid):
    session.pop("pub_user_id", None)
    session.pop("pub_username", None)
    session.pop("pub_avatar", None)
    return redirect(f"/public/{gid}/rl")

@bp.route("/public/<gid>/rl", methods=["GET", "POST"])
def public_rl(gid):
    from utils import col, _find
    bot = current_app.bot
    g = dget(f"/guilds/{gid}", isbot=True)
    if not g: abort(404)

    my_uid = session.get("pub_user_id")
    teams_raw = runasync(_find(col("rl_teams"), {"guild_id": int(gid)}, sort=("wins", -1)), bot) or []
    teams_raw = [t for t in teams_raw if isinstance(t, dict)]
    my_team, my_role, is_leader = (None, None, False)
    if my_uid:
        my_team, my_role, is_leader = _my_role(int(my_uid), teams_raw)

    season_doc = runasync(col("rl_seasons").find_one({"guild_id": int(gid), "active": True}), bot)
    active_num = str(season_doc.get("num", 1)) if season_doc else "1"
    season_name = season_doc.get("name", f"Season {active_num}") if season_doc else "Season 1"

    if request.method == "POST" and is_leader and my_team:
        from bson import ObjectId
        from utils import rl_user_team
        action = request.form.get("action", "")
        tid = str(my_team["_id"])
        if action == "leader_add_member":
            uid = request.form.get("uid", "").strip()
            epic = request.form.get("epic", "").strip()
            if uid.isdigit():
                other = runasync(rl_user_team(int(gid), int(uid)), bot)
                if other and str(other.get("_id")) != tid:
                    return redirect(f"/public/{gid}/rl")
                from app import get_member_name
                user_str = get_member_name(gid, uid, bot).split(" / ")[0]
                async def _add():
                    await col("rl_teams").update_one(
                        {"_id": ObjectId(tid)},
                        {"$push": {"members": {"user_id": int(uid), "username": user_str, "epic": epic, "rolle": "Spieler", "since": datetime.now(timezone.utc).isoformat()[:10]}}}
                    )
                runasync(_add(), bot)
        elif action == "leader_remove_member":
            uid = request.form.get("uid", "")
            if uid and uid != str(my_uid):
                async def _rem():
                    await col("rl_teams").update_one({"_id": ObjectId(tid)}, {"$pull": {"members": {"user_id": int(uid)}}})
                runasync(_rem(), bot)
        elif action == "leader_bio":
            bio = request.form.get("bio", "").strip()[:280]
            runasync(col("rl_teams").update_one({"_id": ObjectId(tid)}, {"$set": {"bio": bio}}), bot)
        return redirect(f"/public/{gid}/rl")

    STATUS_COLOR = {"Aktiv":"#22c55e","Sucht Spieler":"#eab308","Inaktiv":"#6b7280"}

    cards = ""
    for t in teams_raw:
        ss = t.get("season_stats", {}).get(active_num, {})
        w,l,d = ss.get("wins",0), ss.get("losses",0), ss.get("draws",0)
        gf,ga = ss.get("gf",0), ss.get("ga",0)
        wr = _wr(w,l,d)
        wrc = "#22c55e" if wr>=60 else ("#eab308" if wr>=40 else "#f87171")
        status = t.get("status","Aktiv")
        sc = STATUS_COLOR.get(status,"#6b7280")
        members = [m for m in t.get("members",[]) if isinstance(m,dict)]
        matches = [m for m in t.get("matches",[]) if str(m.get("season")) == active_num]
        last5 = "".join(
            f'<span style="color:{"#22c55e" if m.get("result")=="W" else "#f87171" if m.get("result")=="L" else "#eab308"};font-weight:700">{m.get("result","?")}</span>'
            for m in reversed(matches[-5:])
        )
        mine = my_team and str(t["_id"]) == str(my_team["_id"])
        cards += f'''<div data-name="{t.get("name","").lower()}" style="background:#13121f;border:1px solid {"#8b5cf6" if mine else "#1e1b2e"};border-radius:14px;padding:1.25rem">
  <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:.75rem">
    <div>
      <div style="font-size:1.05rem;font-weight:700">🚗 {t.get("name","")} {"⭐" if mine else ""}</div>
      <div style="font-size:.72rem;color:#6b7280;margin-top:.2rem">{t.get("format","?")} &bull; <span style="color:{sc}">{status}</span></div>
    </div>
    <div style="width:50px;height:50px;border-radius:50%;background:conic-gradient({wrc} {wr}%,#1c1a2e {wr}%);display:flex;align-items:center;justify-content:center;font-weight:800;font-size:.82rem;color:{wrc}">{wr}%</div>
  </div>
  <div style="display:flex;gap:.5rem;margin-bottom:.75rem">
    <div style="flex:1;background:#0d0c17;border:1px solid #1c1a2e;border-radius:8px;padding:.5rem;text-align:center">
      <div style="font-size:1.1rem;font-weight:700;color:#22c55e">{w}</div><div style="font-size:.65rem;color:#6b7280">W</div>
    </div>
    <div style="flex:1;background:#0d0c17;border:1px solid #1c1a2e;border-radius:8px;padding:.5rem;text-align:center">
      <div style="font-size:1.1rem;font-weight:700;color:#f87171">{l}</div><div style="font-size:.65rem;color:#6b7280">L</div>
    </div>
    <div style="flex:1;background:#0d0c17;border:1px solid #1c1a2e;border-radius:8px;padding:.5rem;text-align:center">
      <div style="font-size:1.1rem;font-weight:700;color:#eab308">{d}</div><div style="font-size:.65rem;color:#6b7280">D</div>
    </div>
  </div>
  <div style="font-size:.78rem;color:#6b7280">👥 {len(members)} Spieler &bull; Letzte 5: {last5 or "—"}</div>
  <div style="font-size:.75rem;color:#6b7280;margin-top:.25rem">⚽ Tore {gf}:{ga} &bull; Diff {gf-ga:+d}</div>
</div>'''

    if my_uid:
        avatar = session.get("pub_avatar")
        av_html = f'<img src="https://cdn.discordapp.com/avatars/{my_uid}/{avatar}.png" style="width:28px;height:28px;border-radius:50%">' if avatar else "👤"
        acct_bar = (
            f'<div style="display:flex;align-items:center;gap:.6rem">'
            f'{av_html}<span style="font-size:.85rem">{session.get("pub_username","")}</span>'
            f'<a href="/public/{gid}/rl/logout" style="font-size:.75rem;color:#6b7280;border:1px solid #211e35;padding:.3rem .6rem;border-radius:6px">Abmelden</a>'
            f'</div>'
        )
    else:
        acct_bar = f'<a href="/public/{gid}/rl/login" style="background:#5865F2;color:#fff;padding:.5rem 1rem;border-radius:8px;font-size:.85rem;font-weight:600">🔐 Mit Discord anmelden</a>'

    my_panel = ""
    if my_uid and my_team:
        role_badge_color = {"Captain":"#eab308","Team Leader":"#a78bfa","Trainer":"#60a5fa","Spieler":"#9ca3af"}.get(my_role,"#9ca3af")
        member_list = "".join(
            f'<div style="display:flex;justify-content:space-between;align-items:center;padding:.5rem 0;border-bottom:1px solid #1c1a2e">'
            f'<span>{m.get("username","?")} <span style="color:#6b7280;font-size:.72rem">({m.get("rolle","Spieler")})</span></span>'
            + (f'<form method="POST" style="display:inline"><input type="hidden" name="action" value="leader_remove_member">'
               f'<input type="hidden" name="uid" value="{m.get("user_id","")}">'
               f'<button style="background:#3b1f1f;color:#f87171;border:none;padding:.25rem .5rem;border-radius:5px;font-size:.7rem;cursor:pointer" onclick="return confirm(\'Entfernen?\')">Entfernen</button></form>'
               if is_leader and m.get("user_id") != int(my_uid) else '')
            + '</div>'
            for m in my_team.get("members",[]) if isinstance(m,dict)
        )
        leader_tools = ""
        if is_leader:
            leader_tools = f'''
<div style="margin-top:1rem;padding-top:1rem;border-top:1px solid #1c1a2e">
  <div style="font-size:.78rem;color:#6b7280;margin-bottom:.5rem;text-transform:uppercase;letter-spacing:.05em">Team verwalten</div>
  <form method="POST" style="display:flex;gap:.5rem;flex-wrap:wrap;margin-bottom:.75rem">
    <input type="hidden" name="action" value="leader_add_member">
    <input name="uid" placeholder="User ID" style="background:#1a1a2e;border:1px solid #2d2b4e;border-radius:6px;color:#fff;padding:.4rem .6rem;font-size:.8rem;max-width:110px">
    <input name="epic" placeholder="Epic Name" style="background:#1a1a2e;border:1px solid #2d2b4e;border-radius:6px;color:#fff;padding:.4rem .6rem;font-size:.8rem;max-width:110px">
    <button style="background:#8b5cf6;color:#fff;border:none;padding:.4rem .8rem;border-radius:6px;font-size:.8rem;cursor:pointer">➕ Hinzufügen</button>
  </form>
  <form method="POST" style="display:flex;gap:.5rem">
    <input type="hidden" name="action" value="leader_bio">
    <input name="bio" value="{my_team.get("bio","")}" placeholder="Team-Bio (max 280 Zeichen)" style="flex:1;background:#1a1a2e;border:1px solid #2d2b4e;border-radius:6px;color:#fff;padding:.4rem .6rem;font-size:.8rem">
    <button style="background:#1e1b2e;color:#d1d5db;border:none;padding:.4rem .8rem;border-radius:6px;font-size:.8rem;cursor:pointer">💾 Bio speichern</button>
  </form>
  <div style="margin-top:.75rem">
    <a href="/g/{gid}/rl-bracket?leader={my_uid}" target="_blank" style="background:#1e1b2e;color:#d1d5db;padding:.5rem 1rem;border-radius:7px;font-size:.8rem;text-decoration:none">🏆 Turniere verwalten</a>
  </div>
</div>'''
        my_panel = f'''<div style="background:#13121f;border:1px solid #8b5cf6;border-radius:14px;padding:1.25rem;margin-bottom:1.5rem">
  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:.5rem">
    <div style="font-size:1.05rem;font-weight:700">⭐ Mein Team: {my_team.get("name","")}</div>
    <span style="background:rgba(139,92,246,.15);color:{role_badge_color};padding:.2rem .7rem;border-radius:20px;font-size:.72rem;font-weight:600">{my_role}</span>
  </div>
  {f'<div style="font-size:.8rem;color:#9ca3af;margin-bottom:.75rem">{my_team.get("bio","")}</div>' if my_team.get("bio") else ""}
  {member_list}
  {leader_tools}
</div>'''
    elif my_uid:
        my_panel = '<div style="background:#13121f;border:1px solid #1e1b2e;border-radius:14px;padding:1rem;margin-bottom:1.5rem;color:#6b7280;font-size:.85rem">Du bist aktuell in keinem RL Team auf diesem Server.</div>'

    return f'''<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RL Teams — {g.get("name","")}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:system-ui,sans-serif;background:#07070d;color:#e5e7eb;min-height:100vh}}
</style>
</head>
<body>
<div style="background:#0a0a14;border-bottom:1px solid #211e35;padding:.9rem 1.5rem;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:.75rem">
  <div style="font-size:1.1rem;font-weight:800;background:linear-gradient(90deg,#a78bfa,#8b5cf6);-webkit-background-clip:text;background-clip:text;color:transparent">🚗 RL Teams — {g.get("name","")}</div>
  {acct_bar}
</div>
<div style="padding:1.5rem;max-width:1100px;margin:0 auto">
  {my_panel}
  <div style="color:#4b5563;font-size:.78rem;margin-bottom:.75rem">{len(teams_raw)} Teams &bull; {season_name}</div>
  <input id="pubsearch" placeholder="🔍 Team suchen..." oninput="filterPub(this.value)" style="width:100%;padding:.6rem .9rem;background:#13121f;border:1px solid #211e35;border-radius:8px;color:#fff;font-size:.85rem;margin-bottom:.9rem">
  <div id="pubgrid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:1rem">
    {cards or '<div style="color:#4b5563;text-align:center;padding:3rem;grid-column:1/-1">Keine Teams</div>'}
  </div>
</div>
<div style="text-align:center;padding:1rem;color:#211e35;font-size:.75rem;margin-top:2rem">RLD Dashboard &mdash; Made by Rezyel</div>
<script>
function filterPub(q){{
  q=q.toLowerCase();
  document.querySelectorAll('#pubgrid > div[data-name]').forEach(el=>{{
    el.style.display = el.dataset.name.includes(q) ? 'block' : 'none';
  }});
}}
</script>
</body>
</html>'''
