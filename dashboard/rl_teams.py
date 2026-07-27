from flask import Blueprint, session, redirect, url_for, request, flash, current_app
from functools import wraps
from datetime import datetime, timezone
from app import pg, alerts, guild_nav, dget, bguilds, uguilds, runasync, get_member_name

bp = Blueprint("rl_teams", __name__)

RL_CSS = """
:root{--p:#8b5cf6;--pd:#7c3aed;--p2:rgba(139,92,246,.12);--p3:rgba(139,92,246,.25)}
.rl-nav{background:#0d0d14;border-bottom:1px solid #1e1b2e;padding:.875rem 1.5rem;display:flex;justify-content:space-between;align-items:center;position:sticky;top:0;z-index:100}
.rl-logo{font-size:1.1rem;font-weight:700;color:var(--p)}
.rl-wrap{display:flex;gap:1.5rem;padding:1.5rem;min-height:calc(100vh - 53px);background:#0a0a12}
.rl-main{flex:1}
.rl-card{background:#111120;border:1px solid #1e1b2e;border-radius:12px;padding:1.25rem;margin-bottom:1.25rem}
.rl-card-header{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:1rem;flex-wrap:wrap;gap:.75rem}
.rl-team-name{font-size:1.15rem;font-weight:700;color:#fff}
.rl-team-meta{font-size:.8rem;color:#6b7280;margin-top:.2rem}
.rl-actions{display:flex;gap:.5rem;flex-wrap:wrap}
.pb{background:var(--p);color:#fff;border:none;padding:.45rem .9rem;border-radius:7px;font-size:.82rem;font-weight:500;cursor:pointer;transition:all .15s}
.pb:hover{background:var(--pd)}
.pbd{background:#3b1f1f;color:#f87171;border:none;padding:.45rem .9rem;border-radius:7px;font-size:.82rem;font-weight:500;cursor:pointer;transition:all .15s}
.pbd:hover{background:#4c2626}
.pbs{background:#1e1b2e;color:#d1d5db;border:none;padding:.45rem .9rem;border-radius:7px;font-size:.82rem;font-weight:500;cursor:pointer;transition:all .15s}
.pbs:hover{background:#2a2740}
.rl-tbl{width:100%;border-collapse:collapse;margin-top:.75rem}
.rl-tbl th{text-align:left;padding:.6rem .875rem;color:#6b7280;font-size:.72rem;text-transform:uppercase;letter-spacing:.04em;border-bottom:1px solid #1e1b2e}
.rl-tbl td{padding:.75rem .875rem;border-bottom:1px solid #111120;font-size:.875rem}
.rl-tbl tr:hover td{background:rgba(139,92,246,.04)}
.rl-inp{width:100%;padding:.55rem .8rem;background:#1a1a2e;border:1px solid #2d2b4e;border-radius:7px;color:#fff;font-size:.85rem}
.rl-inp:focus{outline:none;border-color:var(--p)}
.rl-sel{padding:.55rem .8rem;background:#1a1a2e;border:1px solid #2d2b4e;border-radius:7px;color:#fff;font-size:.85rem}
.rl-sel:focus{outline:none;border-color:var(--p)}
.rl-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:.75rem;margin-bottom:1rem}
.rl-stat{background:#0d0d1a;border:1px solid #1e1b2e;border-top:3px solid var(--p);border-radius:10px;padding:.875rem;text-align:center}
.rl-stat-v{font-size:1.5rem;font-weight:700;color:var(--p)}
.rl-stat-l{font-size:.75rem;color:#6b7280;margin-top:.2rem}
.badge{display:inline-flex;padding:.2rem .6rem;border-radius:20px;font-size:.72rem;font-weight:600}
.badge-captain{background:rgba(234,179,8,.15);color:#eab308}
.badge-leader{background:rgba(139,92,246,.2);color:#a78bfa}
.badge-trainer{background:rgba(59,130,246,.15);color:#60a5fa}
.badge-player{background:rgba(107,114,128,.15);color:#9ca3af}
.rl-section{font-size:.8rem;font-weight:600;color:#6b7280;text-transform:uppercase;letter-spacing:.06em;margin:.875rem 0 .5rem}
.rl-add-row{display:flex;gap:.5rem;flex-wrap:wrap;align-items:flex-end;margin-top:.75rem;padding-top:.75rem;border-top:1px solid #1e1b2e}
.rl-alert{padding:.75rem 1rem;border-radius:8px;margin-bottom:1rem;font-size:.875rem}
.rl-ok{background:rgba(34,197,94,.1);border:1px solid rgba(34,197,94,.2);color:#22c55e}
.rl-err{background:rgba(239,68,68,.1);border:1px solid rgba(239,68,68,.2);color:#f87171}
.rl-winrate{font-size:.8rem;color:#a78bfa;font-weight:600}
.season-tab{display:inline-flex;padding:.35rem .8rem;border-radius:6px;font-size:.8rem;font-weight:500;cursor:pointer;border:1px solid #2d2b4e;color:#6b7280;background:#111120;margin-right:.35rem;margin-bottom:.5rem}
.season-tab.active{background:var(--p2);border-color:var(--p);color:var(--p)}
.rl-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:1rem}
.tcard{background:#111120;border:1px solid #1e1b2e;border-radius:14px;padding:1.1rem;cursor:pointer;transition:border-color .15s}
.tcard:hover{border-color:var(--p)}
.tcard-top{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:.75rem;gap:.5rem}
.ring{width:52px;height:52px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:.78rem;flex-shrink:0}
.tcard-mini{display:flex;gap:.4rem;margin-bottom:.6rem}
.mini-box{flex:1;background:#0d0d1a;border:1px solid #1e1b2e;border-radius:8px;padding:.4rem;text-align:center}
.mini-v{font-size:1rem;font-weight:700}
.mini-l{font-size:.6rem;color:#6b7280}
.tcard-foot{font-size:.75rem;color:#6b7280;display:flex;justify-content:space-between;align-items:center}
.modal-overlay{display:none;position:fixed;inset:0;background:rgba(0,0,0,.65);z-index:200;align-items:flex-start;justify-content:center;padding:2.5rem 1rem;overflow-y:auto}
.modal-overlay.open{display:flex}
.modal-box{background:#111120;border:1px solid #1e1b2e;border-radius:14px;max-width:720px;width:100%;padding:1.5rem;max-height:88vh;overflow-y:auto}
.modal-box.wide{max-width:920px}
.modal-close{float:right;background:#1e1b2e;color:#d1d5db;border:none;border-radius:6px;padding:.35rem .65rem;cursor:pointer;font-size:.8rem}
.tabbar{display:flex;gap:.35rem;margin:.75rem 0 1rem;border-bottom:1px solid #1e1b2e;padding-bottom:.6rem;flex-wrap:wrap}
.tabbtn{background:none;border:none;color:#6b7280;padding:.4rem .8rem;border-radius:6px;cursor:pointer;font-size:.83rem;font-weight:500}
.tabbtn.active{background:var(--p2);color:var(--p)}
.tabpane{display:none}
.tabpane.active{display:block}
.tmodal{--p:#f97316;--pd:#c2410c;--p2:rgba(249,115,22,.14);--p3:rgba(249,115,22,.28);background:#150e08;border-color:#3a2412}
.tmodal .rl-stat{border-top-color:var(--p)}
.tmodal .modal-close{background:#3a2412;color:#fdba74}
.rl-flex{display:flex;gap:1.25rem;align-items:flex-start;flex-wrap:wrap}
.rl-flex-tbl{flex:2;min-width:340px}
.rl-flex-list{flex:1;min-width:240px;max-height:640px;overflow-y:auto;background:#111120;border:1px solid #1e1b2e;border-radius:12px;padding:1rem}
.searchbox{width:100%;padding:.55rem .8rem;background:#0d0d1a;border:1px solid #2d2b4e;border-radius:7px;color:#fff;font-size:.85rem;margin-bottom:.75rem}
.searchbox:focus{outline:none;border-color:var(--p)}
.mti{display:flex;justify-content:space-between;align-items:center;padding:.6rem .7rem;border-radius:8px;cursor:pointer;margin-bottom:.4rem;border:1px solid #1e1b2e}
.mti:hover{border-color:var(--p)}
.mti-form span{font-weight:700;font-size:.78rem;margin-left:.1rem}
.stbl-pos{font-weight:700;color:#6b7280;width:28px;display:inline-block}
.stbl-pts{font-weight:700;color:var(--p)}
.sortbar{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap;margin-top:.5rem}
.mdrow{display:grid;grid-template-columns:1fr 60px 20px 60px 1fr;gap:.5rem;align-items:center;margin-bottom:.5rem;background:#0d0d1a;padding:.5rem .7rem;border-radius:8px;border:1px solid #1e1b2e}
.mdrow input[type=number]{text-align:center}
"""

ROLE_BADGES = {
    "Captain": "badge-captain",
    "Team Leader": "badge-leader",
    "Trainer": "badge-trainer",
    "Spieler": "badge-player",
}

POINTS = {"win": 3, "draw": 1, "loss": 0}

def _lreq(f):
    @wraps(f)
    def dec(*a, **kw):
        if "user_id" not in session: return redirect(url_for("auth.login"))
        return f(*a, **kw)
    return dec

def _greq(f):
    @wraps(f)
    def dec(*a, **kw):
        gid = kw.get("gid")
        if not gid: return redirect(url_for("auth.dash"))
        ug = uguilds(session.get("access_token", ""))
        bg = {g["id"] for g in bguilds()}
        ug2 = next((g for g in ug if g["id"] == gid), None)
        if not ug2: flash("Kein Zugriff.", "error"); return redirect(url_for("auth.dash"))
        if gid not in bg: flash("Bot nicht auf diesem Server.", "error"); return redirect(url_for("auth.dash"))
        p = int(ug2.get("permissions", 0))
        if not (p & 0x8 or p & 0x20): flash("Keine Rechte.", "error"); return redirect(url_for("auth.dash"))
        return f(*a, **kw)
    return dec

def _winrate(w, l, d=0):
    total = w + l + d
    return f"{round(w/total*100)}%" if total else "—"

def _wr_pct(w, l, d=0):
    total = w + l + d
    return round(w/total*100) if total else 0

def _wr_color(pct):
    return "#22c55e" if pct >= 60 else ("#eab308" if pct >= 40 else "#f87171")

def _match_history_rows(matches):
    if not matches: return '<tr><td colspan="5" style="color:#6b7280;text-align:center">Keine Matches</td></tr>'
    rows = ""
    for m in reversed(matches[-20:]):
        res = m.get("result","?")
        color = "#22c55e" if res == "W" else ("#f87171" if res == "L" else "#f59e0b")
        rows += (
            f'<tr>'
            f'<td style="color:{color};font-weight:700">{res}</td>'
            f'<td>{m.get("opponent","—")}</td>'
            f'<td>{m.get("score","—")}</td>'
            f'<td>{m.get("season","—")}</td>'
            f'<td style="color:#6b7280;font-size:.78rem">{str(m.get("date",""))[:10]}</td>'
            f'</tr>'
        )
    return rows

def _form_dots(matches, season_num):
    ms = [m for m in matches if str(m.get("season")) == str(season_num)][-5:]
    if not ms: return "—"
    out = ""
    for m in ms:
        res = m.get("result","?")
        color = "#22c55e" if res == "W" else ("#f87171" if res == "L" else "#eab308")
        out += f'<span style="color:{color};font-weight:700">{res}</span>'
    return out

def _sort_key_order(row, is_first):
    if is_first:
        return (0, row["t"].get("created") or datetime.min, row["t"].get("name",""))
    placement = row["t"].get("last_season_placement")
    return (0 if placement else 1, placement or 0, row["t"].get("created") or datetime.min, row["t"].get("name",""))

def _sort_key_table(row):
    return (-row["pts"], -row["diff"], -row["gf"], row["t"].get("name",""))

@bp.route("/g/<gid>/rl", methods=["GET","POST"])
@_lreq
@_greq
def grl(gid):
    from utils import col, _find
    bot = current_app.bot
    nav, g = guild_nav(gid, bot)
    rls = dget(f"/guilds/{gid}/roles", isbot=True) or []
    season = request.args.get("season", "all")

    seasons = runasync(_find(col("rl_seasons"), {"guild_id": int(gid)}, sort=("num", -1), limit=100), bot) or []
    seasons = [s for s in seasons if isinstance(s, dict)]
    if not seasons:
        async def _boot_season():
            await col("rl_seasons").insert_one({
                "guild_id": int(gid), "num": 1, "name": "Season 1",
                "active": True, "start": datetime.now(timezone.utc).isoformat(), "end": None,
                "table_mode": "order"
            })
        runasync(_boot_season(), bot)
        seasons = runasync(_find(col("rl_seasons"), {"guild_id": int(gid)}, sort=("num", -1), limit=100), bot) or []
    active_season = next((s for s in seasons if s.get("active")), seasons[0])
    active_num = str(active_season.get("num", 1))
    sel_season = next((s for s in seasons if str(s.get("num")) == season), active_season)

    if request.method == "POST":
        action = request.form.get("action", "")
        tid = request.form.get("team_id", "")

        if action == "add_member" and tid:
            from bson import ObjectId
            from utils import rl_user_team
            uid = request.form.get("uid","").strip()
            epic = request.form.get("epic","").strip()
            rolle = request.form.get("rolle","Spieler")
            if uid.isdigit():
                other = runasync(rl_user_team(int(gid), int(uid)), bot)
                if other and str(other.get("_id")) != tid:
                    flash(f"❌ Spieler ist bereits im Team {other.get('name','?')}. Nutze Transfer.", "error")
                    return redirect(url_for("rl_teams.grl", gid=gid, season=season))
                user_str = get_member_name(gid, uid, bot).split(" / ")[0]
                async def _add():
                    t = await col("rl_teams").find_one({"_id": ObjectId(tid)})
                    if not t: return
                    field = "trainers" if rolle == "Trainer" else "members"
                    if rolle == "Trainer" and len(t.get("trainers",[])) >= 2: return
                    await col("rl_teams").update_one(
                        {"_id": ObjectId(tid)},
                        {"$push": {field: {"user_id": int(uid), "username": user_str, "epic": epic, "rolle": rolle, "since": datetime.now(timezone.utc).isoformat()[:10]}}}
                    )
                runasync(_add(), bot)
                flash(f"Mitglied hinzugefügt!", "success")

        elif action == "remove_member" and tid:
            from bson import ObjectId
            uid = request.form.get("uid","")
            is_trainer = request.form.get("is_trainer","0") == "1"
            async def _rem():
                field = "trainers" if is_trainer else "members"
                await col("rl_teams").update_one({"_id": ObjectId(tid)}, {"$pull": {field: {"user_id": int(uid)}}})
            runasync(_rem(), bot)
            flash("Mitglied entfernt!", "success")

        elif action == "update_epic" and tid:
            from bson import ObjectId
            uid = request.form.get("uid","")
            epic = request.form.get("epic","")
            async def _upd():
                await col("rl_teams").update_one({"_id": ObjectId(tid), "members.user_id": int(uid)}, {"$set": {"members.$.epic": epic}})
            runasync(_upd(), bot)
            flash("Epic Name aktualisiert!", "success")

        elif action == "matchday":
            from bson import ObjectId
            snum = request.form.get("season_num", active_num)
            pairs_to_record = []
            for key in list(request.form.keys()):
                if not key.startswith("ga_"): continue
                rid = key[3:]
                gaw = request.form.get(f"ga_{rid}","").strip()
                gbw = request.form.get(f"gb_{rid}","").strip()
                aid = request.form.get(f"ta_{rid}","").strip()
                bid = request.form.get(f"tb_{rid}","").strip()
                if not (gaw and gbw and aid and bid and aid != bid): continue
                try: gai, gbi = int(gaw), int(gbw)
                except: continue
                pairs_to_record.append((aid, bid, gai, gbi))

            async def _matchday():
                for aid, bid, gai, gbi in pairs_to_record:
                    ta = await col("rl_teams").find_one({"_id": ObjectId(aid)})
                    tb = await col("rl_teams").find_one({"_id": ObjectId(bid)})
                    if not ta or not tb: continue
                    now = datetime.now(timezone.utc).isoformat()
                    if gai > gbi: ra, rb = "W", "L"
                    elif gai < gbi: ra, rb = "L", "W"
                    else: ra, rb = "D", "D"
                    fa = {"W":"wins","L":"losses","D":"draws"}[ra]
                    fb = {"W":"wins","L":"losses","D":"draws"}[rb]
                    await col("rl_teams").update_one({"_id": ta["_id"]}, {
                        "$inc": {fa: 1, f"season_stats.{snum}.{fa}": 1, f"season_stats.{snum}.gf": gai, f"season_stats.{snum}.ga": gbi},
                        "$push": {"matches": {"result": ra, "opponent": tb.get("name",""), "opponent_team_id": str(tb["_id"]), "score": f"{gai}-{gbi}", "season": snum, "date": now}}
                    })
                    await col("rl_teams").update_one({"_id": tb["_id"]}, {
                        "$inc": {fb: 1, f"season_stats.{snum}.{fb}": 1, f"season_stats.{snum}.gf": gbi, f"season_stats.{snum}.ga": gai},
                        "$push": {"matches": {"result": rb, "opponent": ta.get("name",""), "opponent_team_id": str(ta["_id"]), "score": f"{gbi}-{gai}", "season": snum, "date": now}}
                    })
            if pairs_to_record:
                runasync(_matchday(), bot)
                flash(f"{len(pairs_to_record)} Ergebnis(se) eingetragen!", "success")
            else:
                flash("Keine gültigen Ergebnisse übermittelt.", "error")

        elif action == "toggle_sort":
            snum = request.form.get("season_num","")
            new_mode = request.form.get("mode","order")
            if snum:
                runasync(col("rl_seasons").update_one({"guild_id": int(gid), "num": int(snum)}, {"$set": {"table_mode": new_mode}}), bot)
                flash("Sortier-Modus geändert!", "success")

        elif action == "set_role" and tid:
            from bson import ObjectId
            role_id = request.form.get("role_id","")
            if role_id:
                async def _role():
                    t = await col("rl_teams").find_one({"_id": ObjectId(tid)})
                    if not t: return
                    guild_obj = bot.get_guild(int(gid))
                    if not guild_obj: return
                    r = guild_obj.get_role(int(role_id))
                    if not r: return
                    for m in t.get("members",[]):
                        if not isinstance(m, dict): continue
                        member = guild_obj.get_member(m["user_id"])
                        if member:
                            try: await member.add_roles(r)
                            except: pass
                runasync(_role(), bot)
                flash("Rolle vergeben!", "success")

        elif action == "announce" and tid:
            from bson import ObjectId
            msg = request.form.get("msg","").strip()
            ch_id = request.form.get("announce_channel","")
            if msg and ch_id:
                async def _ann():
                    import discord
                    ch = bot.get_channel(int(ch_id))
                    if not ch: return
                    t = await col("rl_teams").find_one({"_id": ObjectId(tid)})
                    name = t.get("name","Team") if t else "Team"
                    embed = discord.Embed(title=f"📢 {name}", description=msg, color=0x8b5cf6)
                    await ch.send(embed=embed)
                runasync(_ann(), bot)
                flash("Ankündigung gesendet!", "success")

        elif action == "rename" and tid:
            from bson import ObjectId
            new_name = request.form.get("new_name","").strip()
            if new_name:
                runasync(col("rl_teams").update_one({"_id": ObjectId(tid)}, {"$set": {"name": new_name}}), bot)
                flash("Team umbenannt!", "success")

        elif action == "delete" and tid:
            from bson import ObjectId
            runasync(col("rl_teams").delete_one({"_id": ObjectId(tid)}), bot)
            flash("Team gelöscht!", "success")

        elif action == "new_season":
            name = request.form.get("name", "").strip()
            async def _newseason():
                old = await col("rl_seasons").find_one({"guild_id": int(gid), "active": True})
                if old:
                    all_teams = await _find(col("rl_teams"), {"guild_id": int(gid)})
                    all_teams = [x for x in all_teams if isinstance(x, dict)]
                    rows = []
                    for t in all_teams:
                        ss = t.get("season_stats", {}).get(str(old["num"]), {})
                        w, l, d = ss.get("wins",0), ss.get("losses",0), ss.get("draws",0)
                        gf, ga = ss.get("gf",0), ss.get("ga",0)
                        rows.append({"t": t, "pts": w*3+d, "diff": gf-ga, "gf": gf})
                    rows.sort(key=_sort_key_table)
                    for idx, r in enumerate(rows, start=1):
                        await col("rl_teams").update_one({"_id": r["t"]["_id"]}, {"$set": {"last_season_placement": idx}})
                await col("rl_seasons").update_many(
                    {"guild_id": int(gid), "active": True},
                    {"$set": {"active": False, "end": datetime.now(timezone.utc).isoformat()}}
                )
                last = await col("rl_seasons").find_one({"guild_id": int(gid)}, sort=[("num", -1)])
                n = (last["num"] + 1) if last else 1
                await col("rl_seasons").insert_one({
                    "guild_id": int(gid), "num": n, "name": name or f"Season {n}",
                    "active": True, "start": datetime.now(timezone.utc).isoformat(), "end": None,
                    "table_mode": "order"
                })
            runasync(_newseason(), bot)
            flash("Season beendet, Platzierungen gespeichert & neue Season gestartet!", "success")

        elif action == "rename_season":
            num = request.form.get("season_num", "")
            new_name = request.form.get("new_name", "").strip()
            if num and new_name:
                runasync(col("rl_seasons").update_one(
                    {"guild_id": int(gid), "num": int(num)}, {"$set": {"name": new_name}}
                ), bot)
                flash("Season umbenannt!", "success")

        elif action == "delete_season":
            num = request.form.get("season_num", "")
            if num:
                runasync(col("rl_seasons").delete_one({"guild_id": int(gid), "num": int(num)}), bot)
                flash("Season gelöscht!", "success")
                season = "all"

        elif action == "transfer":
            from bson import ObjectId
            uid = request.form.get("uid","").strip()
            from_tid = request.form.get("from_team","")
            to_tid = request.form.get("to_team","")
            new_rolle = request.form.get("new_rolle","Spieler")
            ann_ch = request.form.get("transfer_channel","")
            if uid.isdigit() and from_tid and to_tid and from_tid != to_tid:
                user_str = get_member_name(gid, uid, bot).split(" / ")[0]
                async def _transfer():
                    ft = await col("rl_teams").find_one({"_id": ObjectId(from_tid)})
                    tt = await col("rl_teams").find_one({"_id": ObjectId(to_tid)})
                    if not ft or not tt: return
                    await col("rl_teams").update_one({"_id": ObjectId(from_tid)}, {
                        "$pull": {"members": {"user_id": int(uid)}, "trainers": {"user_id": int(uid)}}
                    })
                    field = "trainers" if new_rolle == "Trainer" else "members"
                    await col("rl_teams").update_one({"_id": ObjectId(to_tid)}, {
                        "$push": {field: {"user_id": int(uid), "username": user_str, "epic": "", "rolle": new_rolle, "since": datetime.now(timezone.utc).isoformat()[:10]}}
                    })
                    await col("rl_transfers").insert_one({
                        "guild_id": int(gid), "user_id": int(uid), "username": user_str,
                        "from_team": ft.get("name","?"), "to_team": tt.get("name","?"),
                        "rolle": new_rolle, "date": datetime.now(timezone.utc).isoformat()
                    })
                    if ann_ch:
                        import discord
                        ch = bot.get_channel(int(ann_ch))
                        if ch:
                            embed = discord.Embed(
                                title="🔄 Transfer",
                                description=f"**{user_str}** wechselt von **{ft.get('name','?')}** zu **{tt.get('name','?')}** als *{new_rolle}*.",
                                color=0x8b5cf6
                            )
                            try: await ch.send(embed=embed)
                            except: pass
                runasync(_transfer(), bot)
                flash("Transfer durchgeführt!", "success")

        return redirect(url_for("rl_teams.grl", gid=gid, season=season))

    teams = runasync(_find(col("rl_teams"), {"guild_id": int(gid)}, sort=("created",-1)), bot) or []
    teams = [t for t in teams if isinstance(t, dict)]

    channels = dget(f"/guilds/{gid}/channels", isbot=True) or []
    text_channels = [c for c in channels if c.get("type") == 0]
    ch_opts = "".join(f'<option value="{c["id"]}">#{c["name"]}</option>' for c in text_channels)

    role_opts = '<option value="">-- Keine --</option>' + "".join(
        f'<option value="{r["id"]}">@{r["name"]}</option>'
        for r in sorted(rls, key=lambda x: x.get("position",0), reverse=True)
        if not r.get("managed") and r["name"] != "@everyone"
    )

    team_opts = "".join(f'<option value="{str(t["_id"])}">{t.get("name","?")}</option>' for t in teams)
    transfers = runasync(_find(col("rl_transfers"), {"guild_id": int(gid)}, sort=("date",-1), limit=30), bot) or []
    transfers = [tr for tr in transfers if isinstance(tr, dict)]
    transfer_rows = "".join(
        f'<tr><td>{tr.get("username","?")}</td><td>{tr.get("from_team","?")}</td>'
        f'<td>→</td><td>{tr.get("to_team","?")}</td><td>{tr.get("rolle","—")}</td>'
        f'<td style="color:#6b7280;font-size:.78rem">{str(tr.get("date",""))[:10]}</td></tr>'
        for tr in transfers
    ) or '<tr><td colspan="6" style="color:#6b7280;text-align:center">Noch keine Transfers</td></tr>'

    flash_html = ""
    from flask import get_flashed_messages
    for cat, msg in get_flashed_messages(with_categories=True):
        flash_html += f'<div class="rl-alert {"rl-ok" if cat=="success" else "rl-err"}">{msg}</div>'

    season_tabs = f'<a href="?season=all" class="season-tab{" active" if season=="all" else ""}">Gesamt</a>'
    for s in seasons:
        n = str(s.get("num"))
        label = s.get("name", f"Season {n}")
        live = " 🟢" if s.get("active") else ""
        season_tabs += f'<a href="?season={n}" class="season-tab{" active" if season==n else ""}">{label}{live}</a>'

    season_del_opts = "".join(f'<option value="{s.get("num")}">{s.get("name","Season "+str(s.get("num")))}</option>' for s in seasons)

    sort_mode = sel_season.get("table_mode", "order")
    is_first = sel_season.get("num") == 1
    sort_label = "🔀 Modus: Live-Tabelle (Punkte/Diff)" if sort_mode == "table" else "🔀 Modus: Reihenfolge (Erstellung/Platzierung)"
    next_mode = "order" if sort_mode == "table" else "table"
    matchday_btn = '<button class="pb" onclick="openModal(&#39;matchday&#39;)">📊 Spiele eintragen</button>' if season != "all" else ""

    season_panel = f'''<div class="rl-card">
  <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:.75rem">
    <div>
      <div class="rl-section" style="margin:0 0 .5rem">Season &bull; Aktiv: {active_season.get("name","Season "+active_num)}</div>
      <div>{season_tabs}</div>
      {f'<div class="sortbar"><form method="POST"><input type="hidden" name="action" value="toggle_sort"><input type="hidden" name="season_num" value="{sel_season.get("num")}"><input type="hidden" name="mode" value="{next_mode}"><button class="pbs">{sort_label} (klicken zum Wechseln)</button></form></div>' if season != "all" else ""}
    </div>
    <div style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:flex-start">
      <form method="POST" style="display:flex;gap:.5rem;flex-wrap:wrap">
        <input type="hidden" name="action" value="new_season">
        <input name="name" class="rl-inp" placeholder="Name (optional)" style="max-width:160px">
        <button class="pb" onclick="return confirm('Aktuelle Season beenden, Platzierungen speichern und neue starten?')">🏁 Neue Season starten</button>
      </form>
      <form method="POST" style="display:flex;gap:.5rem">
        <input type="hidden" name="action" value="delete_season">
        <select name="season_num" class="rl-sel">{season_del_opts}</select>
        <button class="pbd" onclick="return confirm('Season wirklich löschen?')">🗑️ Season löschen</button>
      </form>
      {matchday_btn}
    </div>
  </div>
</div>'''

    # ── Collect per-team stats for the selected season/all ──────────
    team_rows = []
    for t in teams:
        tid = str(t["_id"])
        if season == "all":
            w = t.get("wins",0); l = t.get("losses",0); d = t.get("draws",0)
            gf = 0; ga = 0
            matches = t.get("matches",[])
        else:
            ss = t.get("season_stats",{}).get(season,{})
            w = ss.get("wins",0); l = ss.get("losses",0); d = ss.get("draws",0)
            gf = ss.get("gf",0); ga = ss.get("ga",0)
            matches = [m for m in t.get("matches",[]) if str(m.get("season")) == season]
        team_rows.append({"t": t, "tid": tid, "w": w, "l": l, "d": d, "gf": gf, "ga": ga,
                           "pts": w*3+d, "sp": w+l+d, "diff": gf-ga, "matches": matches})

    # ── Standings table (only for a concrete season) ────────────────
    standings_html = ""
    if season != "all" and team_rows:
        rows = list(team_rows)
        if sort_mode == "table":
            rows.sort(key=_sort_key_table)
        else:
            rows.sort(key=lambda r: _sort_key_order(r, is_first))
        body = ""
        for pos, r in enumerate(rows, start=1):
            body += (
                f'<tr>'
                f'<td><span class="stbl-pos">{pos}</span></td>'
                f'<td style="cursor:pointer" onclick="openModal(\'{r["tid"]}\')">🚗 {r["t"].get("name","")}</td>'
                f'<td>{r["sp"]}</td><td style="color:#22c55e">{r["w"]}</td><td style="color:#f59e0b">{r["d"]}</td><td style="color:#f87171">{r["l"]}</td>'
                f'<td>{r["gf"]}:{r["ga"]}</td><td>{r["diff"]:+d}</td>'
                f'<td class="stbl-pts">{r["pts"]}</td>'
                f'<td>{_form_dots(r["t"].get("matches",[]), season)}</td>'
                f'</tr>'
            )
        standings_html = f'''<div class="rl-flex-tbl rl-card">
  <div class="rl-section" style="margin-top:0">📋 Tabelle — {sel_season.get("name","Season "+season)}</div>
  <table class="rl-tbl">
    <thead><tr><th>#</th><th>Team</th><th>Sp</th><th>S</th><th>U</th><th>N</th><th>Tore</th><th>Diff</th><th>Pkt</th><th>Form</th></tr></thead>
    <tbody>{body}</tbody>
  </table>
</div>'''

    # ── Right-side searchable team list (season view) ───────────────
    team_list_html = ""
    if season != "all":
        items = ""
        for r in team_rows:
            items += (
                f'<div class="mti" data-name="{r["t"].get("name","").lower()}" onclick="openModal(\'{r["tid"]}\')">'
                f'<span>🚗 {r["t"].get("name","")}</span>'
                f'<span class="mti-form">{_form_dots(r["t"].get("matches",[]), season)}</span>'
                f'</div>'
            )
        team_list_html = f'''<div class="rl-flex-list">
  <input class="searchbox" placeholder="🔍 Team suchen..." oninput="filterTeams(this.value)">
  <div id="team-list">{items or '<p style="color:#6b7280;text-align:center">Keine Teams</p>'}</div>
</div>'''

    # ── Full card grid (Gesamt view) ────────────────────────────────
    grid_cards = ""
    for r in team_rows:
        t, tid, w, l, d, matches = r["t"], r["tid"], r["w"], r["l"], r["d"], r["matches"]
        members = [m for m in t.get("members",[]) if isinstance(m, dict)]
        wr_pct = _wr_pct(w, l, d)
        wr_col = _wr_color(wr_pct)
        last5 = _form_dots(matches, season) if season != "all" else "".join(
            f'<span style="color:{"#22c55e" if m.get("result")=="W" else "#f87171" if m.get("result")=="L" else "#eab308"};font-weight:700;margin-right:.15rem">{m.get("result","?")}</span>'
            for m in reversed(matches[-5:])
        )
        grid_cards += f'''
<div class="tcard" data-name="{t.get("name","").lower()}" onclick="openModal('{tid}')">
  <div class="tcard-top">
    <div>
      <div class="rl-team-name">🚗 {t.get("name","")}</div>
      <div class="rl-team-meta">{t.get("format","?")} &bull; {len(members)} Spieler</div>
    </div>
    <div class="ring" style="background:conic-gradient({wr_col} {wr_pct}%,#1c1a2e {wr_pct}%);color:{wr_col}">{wr_pct}%</div>
  </div>
  <div class="tcard-mini">
    <div class="mini-box"><div class="mini-v" style="color:#22c55e">{w}</div><div class="mini-l">Siege</div></div>
    <div class="mini-box"><div class="mini-v" style="color:#f87171">{l}</div><div class="mini-l">Niederl.</div></div>
    <div class="mini-box"><div class="mini-v" style="color:#f59e0b">{d}</div><div class="mini-l">Unent.</div></div>
  </div>
  <div class="tcard-foot"><span>Letzte 5: {last5 or "—"}</span><span>Details →</span></div>
</div>'''

    # ── Matchday modal (prefilled unplayed pairings) ─────────────────
    matchday_modal = ""
    if season != "all":
        played_pairs = set()
        for t in teams:
            for m in t.get("matches", []):
                if str(m.get("season")) == season and m.get("opponent_team_id"):
                    played_pairs.add(tuple(sorted([str(t["_id"]), m["opponent_team_id"]])))
        md_rows = ""
        for i in range(len(teams)):
            for j in range(i+1, len(teams)):
                a, b = teams[i], teams[j]
                key = tuple(sorted([str(a["_id"]), str(b["_id"])]))
                if key in played_pairs: continue
                rid = f"{a['_id']}_{b['_id']}"
                md_rows += (
                    f'<div class="mdrow">'
                    f'<span>🚗 {a.get("name","")}</span>'
                    f'<input type="number" min="0" name="ga_{rid}" class="rl-inp" placeholder="0">'
                    f'<span style="text-align:center;color:#6b7280">:</span>'
                    f'<input type="number" min="0" name="gb_{rid}" class="rl-inp" placeholder="0">'
                    f'<span>🚗 {b.get("name","")}</span>'
                    f'<input type="hidden" name="ta_{rid}" value="{a["_id"]}">'
                    f'<input type="hidden" name="tb_{rid}" value="{b["_id"]}">'
                    f'</div>'
                )
        extra_rows = ""
        for k in range(3):
            extra_rows += (
                f'<div class="mdrow">'
                f'<select name="ta_extra{k}" class="rl-sel"><option value="">Team A...</option>{team_opts}</select>'
                f'<input type="number" min="0" name="ga_extra{k}" class="rl-inp" placeholder="0">'
                f'<span style="text-align:center;color:#6b7280">:</span>'
                f'<input type="number" min="0" name="gb_extra{k}" class="rl-inp" placeholder="0">'
                f'<select name="tb_extra{k}" class="rl-sel"><option value="">Team B...</option>{team_opts}</select>'
                f'</div>'
            )
        matchday_modal = f'''<div class="modal-overlay" id="modal-matchday">
  <div class="modal-box wide" onclick="event.stopPropagation()">
    <button class="modal-close" onclick="closeModal('matchday')">✕ Schließen</button>
    <div class="rl-team-name">📊 Spieltag eintragen — {sel_season.get("name","Season "+season)}</div>
    <div class="rl-team-meta">Nur ausgefüllte Zeilen werden gespeichert. Offene Paarungen sind vorbefüllt, unten kannst du zusätzliche Spiele eintragen.</div>
    <form method="POST">
      <input type="hidden" name="action" value="matchday">
      <input type="hidden" name="season_num" value="{season}">
      <div class="rl-section" style="margin-top:1rem">Offene Paarungen</div>
      {md_rows or '<p style="color:#6b7280">Alle Paarungen dieser Season wurden bereits gespielt.</p>'}
      <div class="rl-section">Zusätzliche Spiele</div>
      {extra_rows}
      <div style="text-align:right;margin-top:1rem"><button class="pb">💾 Ergebnisse speichern</button></div>
    </form>
  </div>
</div>'''

    modals = matchday_modal
    for r in team_rows:
        t, tid, w, l, d, matches = r["t"], r["tid"], r["w"], r["l"], r["d"], r["matches"]
        wr = _winrate(w, l, d)
        members = [m for m in t.get("members",[]) if isinstance(m, dict)]
        trainers = [m for m in t.get("trainers",[]) if isinstance(m, dict)]

        member_rows = ""
        for m in members:
            mname = get_member_name(gid, m.get("user_id",""), bot)
            rolle = m.get("rolle","Spieler")
            badge_cls = ROLE_BADGES.get(rolle, "badge-player")
            member_rows += (
                f'<tr>'
                f'<td>{mname}</td>'
                f'<td><span class="badge {badge_cls}">{rolle}</span></td>'
                f'<td>'
                f'<form method="POST" style="display:flex;gap:.35rem">'
                f'<input type="hidden" name="action" value="update_epic">'
                f'<input type="hidden" name="team_id" value="{tid}">'
                f'<input type="hidden" name="uid" value="{m.get("user_id","")}">'
                f'<input name="epic" class="rl-inp" value="{m.get("epic","")}" placeholder="Epic Name" style="max-width:130px">'
                f'<button class="pb" style="white-space:nowrap">💾 Speichern</button>'
                f'</form>'
                f'</td>'
                f'<td style="color:#6b7280;font-size:.78rem">{m.get("since","—")}</td>'
                f'<td>'
                f'<form method="POST" style="display:inline">'
                f'<input type="hidden" name="action" value="remove_member">'
                f'<input type="hidden" name="team_id" value="{tid}">'
                f'<input type="hidden" name="uid" value="{m.get("user_id","")}">'
                f'<input type="hidden" name="is_trainer" value="0">'
                f'<button class="pbd" onclick="return confirm(\'Entfernen?\')">🗑️ Entfernen</button>'
                f'</form>'
                f'</td></tr>'
            )

        for tr in trainers:
            trname = get_member_name(gid, tr.get("user_id",""), bot)
            member_rows += (
                f'<tr>'
                f'<td>{trname}</td>'
                f'<td><span class="badge badge-trainer">Trainer</span></td>'
                f'<td style="color:#6b7280">{tr.get("epic","—")}</td>'
                f'<td style="color:#6b7280;font-size:.78rem">{tr.get("since","—")}</td>'
                f'<td>'
                f'<form method="POST" style="display:inline">'
                f'<input type="hidden" name="action" value="remove_member">'
                f'<input type="hidden" name="team_id" value="{tid}">'
                f'<input type="hidden" name="uid" value="{tr.get("user_id","")}">'
                f'<input type="hidden" name="is_trainer" value="1">'
                f'<button class="pbd" onclick="return confirm(\'Entfernen?\')">🗑️ Entfernen</button>'
                f'</form>'
                f'</td></tr>'
            )

        placement = t.get("last_season_placement")
        modals += f'''
<div class="modal-overlay" id="modal-{tid}">
  <div class="modal-box tmodal" onclick="event.stopPropagation()">
    <button class="modal-close" onclick="closeModal('{tid}')">✕ Schließen</button>
    <div class="rl-team-name">🚗 {t.get("name","")} <span style="font-size:.8rem;color:#6b7280">({t.get("format","?")})</span></div>
    <div class="rl-team-meta">Captain: {get_member_name(gid, t.get("captain_id",""), bot)} &bull; Aktive Season: {active_season.get("name","Season "+active_num)}{f" &bull; Letzte Platzierung: #{placement}" if placement else ""}</div>

    <div class="rl-stats" style="margin-top:1rem">
      <div class="rl-stat"><div class="rl-stat-v">{w}</div><div class="rl-stat-l">Siege</div></div>
      <div class="rl-stat"><div class="rl-stat-v" style="color:#f87171">{l}</div><div class="rl-stat-l">Niederlagen</div></div>
      <div class="rl-stat"><div class="rl-stat-v" style="color:#f59e0b">{d}</div><div class="rl-stat-l">Unentschieden</div></div>
      <div class="rl-stat"><div class="rl-stat-v">{wr}</div><div class="rl-stat-l">Winrate</div></div>
      <div class="rl-stat"><div class="rl-stat-v">{r["pts"]}</div><div class="rl-stat-l">Punkte</div></div>
    </div>

    <div class="tabbar">
      <button class="tabbtn active" id="btn-{tid}-kader" onclick="showTab('{tid}','kader')">👥 Kader</button>
      <button class="tabbtn" id="btn-{tid}-matches" onclick="showTab('{tid}','matches')">🥅 Matches</button>
      <button class="tabbtn" id="btn-{tid}-verwalten" onclick="showTab('{tid}','verwalten')">⚙️ Verwalten</button>
    </div>

    <div class="tabpane active" id="pane-{tid}-kader">
      <table class="rl-tbl">
        <thead><tr><th>Spieler</th><th>Rolle</th><th>Epic Games</th><th>Dabei seit</th><th></th></tr></thead>
        <tbody>{member_rows or '<tr><td colspan="5" style="color:#6b7280;text-align:center">Keine Mitglieder</td></tr>'}</tbody>
      </table>
      <div class="rl-add-row">
        <form method="POST" style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:flex-end">
          <input type="hidden" name="action" value="add_member">
          <input type="hidden" name="team_id" value="{tid}">
          <input name="uid" class="rl-inp" placeholder="User ID" style="max-width:120px" required>
          <input name="epic" class="rl-inp" placeholder="Epic Name" style="max-width:120px">
          <select name="rolle" class="rl-sel">
            <option>Spieler</option><option>Captain</option><option>Team Leader</option><option>Trainer</option>
          </select>
          <button class="pb">➕ Hinzufügen</button>
        </form>
      </div>
    </div>

    <div class="tabpane" id="pane-{tid}-matches">
      <div class="rl-section" style="margin-top:0">Match Historie ({("Season " + season) if season != "all" else "Gesamt"})</div>
      <table class="rl-tbl">
        <thead><tr><th>Ergebnis</th><th>Gegner</th><th>Score</th><th>Saison</th><th>Datum</th></tr></thead>
        <tbody>{_match_history_rows(matches)}</tbody>
      </table>
      <div class="rl-team-meta" style="margin-top:.5rem">Neue Ergebnisse trägst du oben rechts über "📊 Spiele eintragen" ein.</div>
    </div>

    <div class="tabpane" id="pane-{tid}-verwalten">
      <div class="rl-section" style="margin-top:0">Team</div>
      <div style="display:flex;gap:.5rem;flex-wrap:wrap">
        <form method="POST" style="display:flex;gap:.35rem">
          <input type="hidden" name="action" value="rename">
          <input type="hidden" name="team_id" value="{tid}">
          <input name="new_name" class="rl-inp" placeholder="Neuer Name" style="max-width:140px">
          <button class="pbs">✏️ Umbenennen</button>
        </form>
        <form method="POST" style="display:inline">
          <input type="hidden" name="action" value="delete">
          <input type="hidden" name="team_id" value="{tid}">
          <button class="pbd" onclick="return confirm('Team löschen?')">🗑️ Löschen</button>
        </form>
      </div>

      <div class="rl-section">Rolle vergeben</div>
      <form method="POST" style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:center">
        <input type="hidden" name="action" value="set_role">
        <input type="hidden" name="team_id" value="{tid}">
        <select name="role_id" class="rl-sel">{role_opts}</select>
        <button class="pbs">🎭 Allen Mitgliedern vergeben</button>
      </form>

      <div class="rl-section">📢 Ankündigung</div>
      <form method="POST" style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:center">
        <input type="hidden" name="action" value="announce">
        <input type="hidden" name="team_id" value="{tid}">
        <select name="announce_channel" class="rl-sel" style="max-width:180px">{ch_opts}</select>
        <input name="msg" class="rl-inp" placeholder="Nachricht..." style="max-width:260px" required>
        <button class="pb">📤 Senden</button>
      </form>

      <div style="margin-top:1rem;text-align:right">
        <a href="/g/{gid}/rl-bracket?team={tid}" target="_blank" class="pbs" style="display:inline-flex;align-items:center;gap:.4rem;padding:.45rem .9rem;border-radius:7px;font-size:.82rem;font-weight:500;text-decoration:none">🏆 Turnier Bracket</a>
      </div>
    </div>
  </div>
</div>'''

    transfer_panel = f'''<div class="rl-card">
  <div class="rl-section" style="margin-top:0">🔄 Transfer durchführen</div>
  <form method="POST" style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:center">
    <input type="hidden" name="action" value="transfer">
    <input name="uid" class="rl-inp" placeholder="User ID" style="max-width:120px" required>
    <select name="from_team" class="rl-sel" required><option value="">Von Team...</option>{team_opts}</select>
    <select name="to_team" class="rl-sel" required><option value="">Zu Team...</option>{team_opts}</select>
    <select name="new_rolle" class="rl-sel">
      <option>Spieler</option><option>Captain</option><option>Team Leader</option><option>Trainer</option>
    </select>
    <select name="transfer_channel" class="rl-sel" style="max-width:170px"><option value="">Nicht ankündigen</option>{ch_opts}</select>
    <button class="pb">🔄 Transfer</button>
  </form>
  <div class="rl-section" style="margin-top:1.25rem">Transfer-Log (letzte 30)</div>
  <table class="rl-tbl">
    <thead><tr><th>Spieler</th><th>Von</th><th></th><th>Zu</th><th>Rolle</th><th>Datum</th></tr></thead>
    <tbody>{transfer_rows}</tbody>
  </table>
</div>'''

    if season != "all":
        main_body = f'<div class="rl-flex">{standings_html}{team_list_html}</div>'
    else:
        empty_grid = '<div class="rl-card" style="grid-column:1/-1"><p style="color:#6b7280;text-align:center;padding:2rem">Keine RL Teams vorhanden.</p></div>'
        grid_content = grid_cards or empty_grid
        main_body = f'<input class="searchbox" placeholder="🔍 Team suchen..." oninput="filterCards(this.value)"><div class="rl-grid" id="team-grid">{grid_content}</div>'

    html = f'''<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RL Teams — {g.get("name","")}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
:root{{--p:#8b5cf6;--pd:#7c3aed;--p2:rgba(139,92,246,.12)}}
body{{font-family:system-ui,sans-serif;background:#0a0a12;color:#e5e7eb;min-height:100vh;line-height:1.6}}
a{{color:inherit;text-decoration:none}}
{RL_CSS}
</style>
</head>
<body>
<nav class="rl-nav">
  <div class="rl-logo">🚗 RL Teams — {g.get("name","")}</div>
  <div style="display:flex;gap:.75rem;align-items:center;color:#6b7280">
    <a href="/g/{gid}/rl-bracket" target="_blank" class="pb">🏆 Turnier</a>
    <a href="javascript:window.close()" class="pbs">✕ Schließen</a>
  </div>
</nav>
<div style="padding:1.5rem;max-width:1300px;margin:0 auto">
  {flash_html}
  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:1.25rem;flex-wrap:wrap;gap:.75rem">
    <div>
      <div style="font-size:1.5rem;font-weight:700">🚗 RL Teams</div>
      <div style="color:#6b7280;font-size:.875rem">{len(teams)} Teams &bull; {g.get("name","")}</div>
    </div>
    <div style="color:#6b7280;font-size:.8rem">Teams werden mit <code style="background:#1a1a2e;padding:.1rem .4rem;border-radius:4px">/rl-team-erstellen</code> angelegt</div>
  </div>
  {season_panel}
  {main_body}
  {transfer_panel if teams else ""}
</div>
{modals}
<div style="text-align:center;padding:1rem;color:#374151;font-size:.78rem;border-top:1px solid #1e1b2e;margin-top:2rem">RLD Dashboard &mdash; Made by Rezyel &bull; &copy; 2026</div>
<script>
function openModal(tid){{document.getElementById('modal-'+tid).classList.add('open')}}
function closeModal(tid){{document.getElementById('modal-'+tid).classList.remove('open')}}
function showTab(tid,tab){{
  document.querySelectorAll('#modal-'+tid+' .tabpane').forEach(p=>p.classList.remove('active'));
  document.querySelectorAll('#modal-'+tid+' .tabbtn').forEach(b=>b.classList.remove('active'));
  document.getElementById('pane-'+tid+'-'+tab).classList.add('active');
  document.getElementById('btn-'+tid+'-'+tab).classList.add('active');
}}
function filterTeams(q){{
  q=q.toLowerCase();
  document.querySelectorAll('#team-list .mti').forEach(el=>{{
    el.style.display = el.dataset.name.includes(q) ? 'flex' : 'none';
  }});
}}
function filterCards(q){{
  q=q.toLowerCase();
  document.querySelectorAll('#team-grid .tcard').forEach(el=>{{
    el.style.display = el.dataset.name.includes(q) ? 'block' : 'none';
  }});
}}
</script>
</body>
</html>'''

    return html
