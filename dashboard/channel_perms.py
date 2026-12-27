from flask import Blueprint, session, redirect, url_for, request, flash, current_app
from functools import wraps
import json, os
import requests as hr
from concurrent.futures import ThreadPoolExecutor
from app import pg, alerts, sidebar, guild_nav, dget, bguilds, uguilds, runasync

bp = Blueprint("channel_perms", __name__)

DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")
DAPI = "https://discord.com/api/v10"

_SESSION = hr.Session()
_SESSION.headers.update({"Content-Type": "application/json"})

def _discord_put(url, headers, payload, timeout=8):
    return _SESSION.put(url, headers=headers, json=payload, timeout=timeout)

def _discord_patch(url, headers, payload, timeout=8):
    return _SESSION.patch(url, headers=headers, json=payload, timeout=timeout)


PBITS = {
    "VIEW_CHANNEL": 0x400, "SEND_MESSAGES": 0x800, "READ_MESSAGE_HISTORY": 0x10000,
    "ADD_REACTIONS": 0x40, "ATTACH_FILES": 0x8000, "EMBED_LINKS": 0x4000,
    "USE_EXTERNAL_EMOJIS": 0x40000, "MENTION_EVERYONE": 0x20000,
    "MANAGE_MESSAGES": 0x2000, "MANAGE_CHANNELS": 0x10,
    "CONNECT": 0x100000, "SPEAK": 0x200000, "MUTE_MEMBERS": 0x400000,
    "DEAFEN_MEMBERS": 0x800000, "MOVE_MEMBERS": 0x1000000,
    "USE_APPLICATION_COMMANDS": 0x80000000, "SEND_MESSAGES_IN_THREADS": 0x4000000000,
    "MANAGE_THREADS": 0x400000000, "CREATE_INSTANT_INVITE": 0x1,
    "KICK_MEMBERS": 0x2, "BAN_MEMBERS": 0x4, "ADMINISTRATOR": 0x8,
    "MANAGE_GUILD": 0x20, "VIEW_AUDIT_LOG": 0x80, "MANAGE_ROLES": 0x10000000,
    "MANAGE_WEBHOOKS": 0x20000000, "MODERATE_MEMBERS": 0x10000000000,
    "SEND_TTS_MESSAGES": 0x800,
    "PIN_MESSAGES": 0x8000000000000,
    "BYPASS_SLOWMODE": 0x10000000000000,
    "USE_EXTERNAL_STICKERS": 0x2000000000,
    "CREATE_PUBLIC_THREADS": 0x800000000,
    "CREATE_PRIVATE_THREADS": 0x1000000000,
    "SEND_VOICE_MESSAGES": 0x400000000000,
    "USE_SOUNDBOARD": 0x40000000000,
    "USE_EXTERNAL_SOUNDS": 0x200000000000,
    "USE_VAD": 0x2000000,
    "PRIORITY_SPEAKER": 0x100,
    "STREAM": 0x200,
    "SET_VOICE_CHANNEL_STATUS": 0x1000000000000,
    "USE_EMBEDDED_ACTIVITIES": 0x8000000000,
    "USE_EXTERNAL_APPS": 0x4000000000000,
    "CREATE_EVENTS": 0x200000000,
    "MANAGE_EVENTS": 0x400000000,
}

PERM_LABELS = {'SEND_TTS_MESSAGES': 'Text-zu-Sprache-Nachrichten senden', 'PIN_MESSAGES': 'Nachrichten anpinnen', 'BYPASS_SLOWMODE': 'Slow-Modus umgehen', 'USE_EXTERNAL_STICKERS': 'Externe Sticker verwenden', 'CREATE_PUBLIC_THREADS': 'Öffentliche Threads erstellen', 'CREATE_PRIVATE_THREADS': 'Private Threads erstellen', 'SEND_VOICE_MESSAGES': 'Sprachnachrichten senden', 'USE_SOUNDBOARD': 'Soundboard verwenden', 'USE_EXTERNAL_SOUNDS': 'Externe Sounds verwenden', 'USE_VAD': 'Sprachaktivierung verwenden', 'PRIORITY_SPEAKER': 'Very Important Speaker', 'STREAM': 'Video', 'SET_VOICE_CHANNEL_STATUS': 'Status des Sprachkanals festlegen', 'USE_EMBEDDED_ACTIVITIES': 'Aktivitäten nutzen', 'USE_EXTERNAL_APPS': 'Externe App verwenden', 'CREATE_EVENTS': 'Events erstellen', 'MANAGE_EVENTS': 'Events verwalten'}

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

def _run_db(coro, bot, label="DB-Operation"):
    """Führt eine Async-DB-Operation über runasync aus und macht Fehler sichtbar."""
    try:
        res = runasync(coro, bot, raise_errors=True)
        return True, res, None
    except Exception as ex:
        return False, None, f"{label} fehlgeschlagen: {type(ex).__name__}: {ex}"

@bp.route("/g/<gid>/chperms", methods=["GET", "POST"])
@_lreq
@_greq
def gchperms(gid):
    from utils import col, _findone, _update, ivcfg
    bot = current_app.bot
    nav, g = guild_nav(gid, bot)
    chs = dget(f"/guilds/{gid}/channels", isbot=True) or []
    rls = dget(f"/guilds/{gid}/roles", isbot=True) or []

    cats    = sorted([c for c in chs if c.get("type") == 4], key=lambda c: c.get("position", 0))
    tchs    = [c for c in chs if c.get("type") in [0, 5]]
    vchs    = [c for c in chs if c.get("type") in [2, 13]]
    all_chs = sorted(tchs + vchs, key=lambda c: c.get("position", 0))

    if request.method == "POST":
        action = request.form.get("action", "apply")

        if action == "apply":
            cid2  = request.form.get("channel_id")
            rid   = request.form.get("role_id")
            pdata = request.form.get("perms", "{}")
            if cid2 and rid:
                try:
                    pd = json.loads(pdata)
                    al = 0; dn = 0
                    for pn, st in pd.items():
                        if pn in PBITS:
                            if st == "allow": al |= PBITS[pn]
                            elif st == "deny": dn |= PBITS[pn]
                    r2 = hr.put(
                        f"{DAPI}/channels/{cid2}/permissions/{rid}",
                        headers={"Authorization": f"Bot {DISCORD_BOT_TOKEN}", "Content-Type": "application/json"},
                        json={"allow": str(al), "deny": str(dn), "type": 0},
                        timeout=8
                    )
                    if r2.ok: flash("✅ Berechtigungen gespeichert!", "success")
                    else: flash(f"❌ Discord Fehler: {r2.status_code}", "error")
                except Exception as ex:
                    flash(f"❌ Fehler: {ex}", "error")

        elif action == "save_preset":
            preset_name = request.form.get("preset_name", "").strip()
            role_id     = request.form.get("preset_role", "").strip() or None
            for_cats    = request.form.get("preset_for_cats") == "1" or (role_id is None)
            preset_cats = request.form.getlist("preset_cats")
            pdata       = request.form.get("preset_perms", "{}")
            if not preset_name:
                flash("❌ Bitte einen Preset-Namen eingeben.", "error")
            else:
                try:
                    pd = json.loads(pdata or "{}")
                    if not isinstance(pd, dict):
                        raise ValueError("Ungültiges Rechte-Format.")
                    if not pd:
                        flash("⚠️ Hinweis: Es wurden keine Rechte geändert (leeres Preset) – wird trotzdem gespeichert.", "warning")

                    ok_load, cfg, err_load = _run_db(
                        _findone(col("config"), {"guild_id": int(gid)}), bot, "Preset laden"
                    )
                    if not ok_load:
                        flash(f"❌ {err_load}", "error")
                    else:
                        cfg = cfg or {}
                        presets = list(cfg.get("channel_presets") or [])
                        if len(presets) >= 60:
                            flash("❌ Maximal 60 Presets!", "error")
                        else:
                            presets = [p for p in presets if p.get("name") != preset_name]
                            presets.append({
                                "name": preset_name,
                                "role_id": role_id,
                                "for_categories": bool(for_cats),
                                "category_ids": preset_cats,
                                "perms": pd
                            })
                            ok_save, res_save, err_save = _run_db(
                                _update(
                                    col("config"),
                                    {"guild_id": int(gid)},
                                    {"$set": {"channel_presets": presets}},
                                    upsert=True
                                ),
                                bot,
                                "Preset speichern"
                            )
                            if not ok_save:
                                flash(f"❌ {err_save}", "error")
                            else:
                                matched = getattr(res_save, "matched_count", None)
                                upserted = getattr(res_save, "upserted_id", None)
                                if matched == 0 and upserted is None:
                                    flash("❌ Speichern fehlgeschlagen: Kein Config-Dokument gefunden/angelegt.", "error")
                                else:
                                    ivcfg(int(gid))
                                    mode_txt = " (ohne Rolle / Kategorie-Preset)" if not role_id else ""
                                    flash(f"✅ Preset '{preset_name}' gespeichert{mode_txt}!", "success")
                except Exception as ex:
                    flash(f"❌ Fehler beim Speichern des Presets: {ex}", "error")

        elif action == "apply_preset":
            preset_name   = request.form.get("preset_name_apply", "")
            channel_id    = request.form.get("preset_channel", "").strip()
            selected_cats = request.form.getlist("apply_cats")
            override_role = request.form.get("apply_role_override", "").strip()
            if not preset_name:
                flash("❌ Bitte ein Preset auswählen.", "error")
            elif not channel_id and not selected_cats:
                flash("❌ Bitte mindestens ein Ziel (Channel oder Kategorie ankreuzen) auswählen.", "error")
            else:
                ok_load, cfg, err_load = _run_db(
                    _findone(col("config"), {"guild_id": int(gid)}), bot, "Preset laden"
                )
                if not ok_load:
                    flash(f"❌ {err_load}", "error")
                else:
                    presets = (cfg or {}).get("channel_presets") or []
                    preset = next((p for p in presets if p.get("name") == preset_name), None)
                    if not preset:
                        flash(f"❌ Preset '{preset_name}' wurde nicht gefunden.", "error")
                    else:
                        rid = override_role or preset.get("role_id") or ""
                        if not rid:
                            flash("❌ Dieses Preset hat keine gespeicherte Rolle. Bitte wähle beim Anwenden eine Ziel-Rolle aus.", "error")
                        else:
                            pd = preset.get("perms", {})
                            al = 0; dn = 0
                            for pn, st in pd.items():
                                if pn in PBITS:
                                    if st == "allow": al |= PBITS[pn]
                                    elif st == "deny": dn |= PBITS[pn]

                            targets = []
                            if channel_id:
                                targets.append(channel_id)
                            for cid_cat in selected_cats:
                                if cid_cat not in targets:
                                    targets.append(cid_cat)

                            ok_count = 0
                            errors = []
                            hdrs = {"Authorization": f"Bot {DISCORD_BOT_TOKEN}", "Content-Type": "application/json"}
                            payload = {"allow": str(al), "deny": str(dn), "type": 0}
                            def _apply_one(tid):
                                try:
                                    r2 = _discord_put(f"{DAPI}/channels/{tid}/permissions/{rid}", hdrs, payload, timeout=8)
                                    if r2.ok:
                                        return True, None
                                    return False, f"{tid}: HTTP {r2.status_code}"
                                except Exception as ex:
                                    return False, f"{tid}: {ex}"
                            with ThreadPoolExecutor(max_workers=min(8, max(1, len(targets)))) as ex_pool:
                                for ok_one, err_one in ex_pool.map(_apply_one, targets):
                                    if ok_one:
                                        ok_count += 1
                                    else:
                                        errors.append(err_one)

                            if ok_count and not errors:
                                flash(f"✅ Preset '{preset_name}' auf {ok_count} Ziel(e) angewendet!", "success")
                            elif ok_count and errors:
                                flash(f"⚠️ Teilweise angewendet ({ok_count} OK), Fehler: {', '.join(errors)}", "warning")
                            else:
                                flash(f"❌ Discord Fehler: {', '.join(errors)}", "error")

        elif action == "delete_preset":
            preset_name = request.form.get("preset_name_del", "")
            if preset_name:
                ok_load, cfg, err_load = _run_db(
                    _findone(col("config"), {"guild_id": int(gid)}), bot, "Preset laden"
                )
                if not ok_load:
                    flash(f"❌ {err_load}", "error")
                else:
                    presets = [p for p in ((cfg or {}).get("channel_presets") or []) if p.get("name") != preset_name]
                    ok_del, res_del, err_del = _run_db(
                        _update(
                            col("config"),
                            {"guild_id": int(gid)},
                            {"$set": {"channel_presets": presets}},
                            upsert=True
                        ),
                        bot,
                        "Preset löschen"
                    )
                    if not ok_del:
                        flash(f"❌ {err_del}", "error")
                    else:
                        matched = getattr(res_del, "matched_count", None)
                        upserted = getattr(res_del, "upserted_id", None)
                        if matched == 0 and upserted is None:
                            flash("❌ Löschen fehlgeschlagen: Kein Config-Dokument gefunden.", "error")
                        else:
                            ivcfg(int(gid))
                            flash(f"✅ Preset '{preset_name}' gelöscht!", "success")

        elif action == "sync_category":
            selected_tchs = request.form.getlist("sync_channels")
            if not selected_tchs:
                flash("❌ Bitte mindestens einen Textkanal auswählen.", "error")
            else:
                ch_map = {str(c["id"]): c for c in chs}
                cat_map = {str(c["id"]): c for c in cats}
                hdrs = {"Authorization": f"Bot {DISCORD_BOT_TOKEN}", "Content-Type": "application/json"}
                ok_count = 0
                skipped = 0
                errors = []
                def _sync_one(cid_s):
                    ch_obj = ch_map.get(str(cid_s))
                    if not ch_obj:
                        return "err", f"{cid_s}: Kanal nicht gefunden"
                    pid = ch_obj.get("parent_id")
                    if not pid or str(pid) not in cat_map:
                        return "skip", None
                    cat_overwrites = cat_map[str(pid)].get("permission_overwrites") or []
                    try:
                        r2 = _discord_patch(
                            f"{DAPI}/channels/{cid_s}",
                            hdrs,
                            {"permission_overwrites": cat_overwrites},
                            timeout=8
                        )
                        if r2.ok:
                            return "ok", None
                        return "err", f"#{ch_obj.get('name', cid_s)}: HTTP {r2.status_code}"
                    except Exception as ex:
                        return "err", f"#{ch_obj.get('name', cid_s)}: {ex}"
                with ThreadPoolExecutor(max_workers=min(8, max(1, len(selected_tchs)))) as ex_pool:
                    for status, msg in ex_pool.map(_sync_one, selected_tchs):
                        if status == "ok":
                            ok_count += 1
                        elif status == "skip":
                            skipped += 1
                        else:
                            errors.append(msg)
                if ok_count and not errors:
                    extra = f" ({skipped} ohne Kategorie übersprungen)" if skipped else ""
                    flash(f"✅ {ok_count} Textkanal/kanäle mit ihrer Kategorie synchronisiert!{extra}", "success")
                elif ok_count and errors:
                    flash(f"⚠️ {ok_count} synchronisiert, Fehler: {', '.join(errors)}", "warning")
                elif skipped and not errors:
                    flash(f"⚠️ {skipped} ausgewählte Kanäle haben keine Kategorie.", "warning")
                else:
                    flash(f"❌ Fehler beim Synchronisieren: {', '.join(errors)}", "error")

    # Load presets visibly
    ok_cfg, cfg, err_cfg = _run_db(
        _findone(col("config"), {"guild_id": int(gid)}), bot, "Presets laden"
    )
    if not ok_cfg:
        flash(f"❌ {err_cfg}", "error")
        presets = []
    else:
        presets = (cfg or {}).get("channel_presets") or []

    cat_opts = '<option value="">Alle Kategorien</option>' + "".join(
        f'<option value="{c["id"]}">{c["name"]}</option>' for c in cats
    )
    ch_opts = '<option value="">Channel wählen...</option>' + "".join(
        f'<option value="{c["id"]}" data-cat="{c.get("parent_id","")}">'
        f'{"#" if c.get("type") == 0 else "🔊 "}{c["name"]}</option>'
        for c in all_chs
    )
    # Ziel-Dropdown für Preset anwenden (optional, zusätzlich zu den Kategorie-Checkboxen)
    target_opts = '<option value="">— Kein einzelnes Ziel —</option>'
    if cats:
        target_opts += '<optgroup label="Kategorien">' + "".join(
            f'<option value="{c["id"]}">📁 {c["name"]}</option>' for c in cats
        ) + '</optgroup>'
    if all_chs:
        target_opts += '<optgroup label="Kanäle">' + "".join(
            f'<option value="{c["id"]}">{"#" if c.get("type") == 0 else "🔊 "}{c["name"]}</option>'
            for c in all_chs
        ) + '</optgroup>'

    role_opts = '<option value="">Rolle wählen...</option>' + "".join(
        f'<option value="{r["id"]}">@{r["name"]}</option>'
        for r in sorted(rls, key=lambda x: x.get("position", 0), reverse=True)
    )
    preset_role_opts = '<option value="">— Nichts auswählen (ohne Rolle / Kategorie) —</option>' + "".join(
        f'<option value="{r["id"]}">@{r["name"]}</option>'
        for r in sorted(rls, key=lambda x: x.get("position", 0), reverse=True)
    )
    override_role_opts = '<option value="">Preset-Rolle nutzen (Standard)</option>' + "".join(
        f'<option value="{r["id"]}">@{r["name"]}</option>'
        for r in sorted(rls, key=lambda x: x.get("position", 0), reverse=True)
    )

    # Checkboxen für Kategorien (mit Alle auswählen / Abwählen)
    def _cat_checkboxes(field_name, box_id):
        if not cats:
            return '<span style="color:var(--tx2);font-size:.82rem">Keine Kategorien vorhanden.</span>'
        btns = (
            f'<div style="display:flex;gap:.4rem;margin-top:.35rem;margin-bottom:.15rem">'
            f'<button type="button" class="btn bs bsm" onclick="toggleCats(\'{box_id}\',true)">☑️ Alle auswählen</button>'
            f'<button type="button" class="btn bs bsm" onclick="toggleCats(\'{box_id}\',false)">☐ Alle abwählen</button>'
            f'</div>'
        )
        return btns + f'<div id="{box_id}" style="display:flex;flex-wrap:wrap;gap:.5rem;margin-top:.35rem">' + "".join(
            f'<label style="display:inline-flex;align-items:center;gap:.35rem;background:var(--bg3);'
            f'border:1px solid var(--bdr);border-radius:6px;padding:.35rem .65rem;font-size:.82rem;cursor:pointer">'
            f'<input type="checkbox" name="{field_name}" value="{c["id"]}">'
            f'<span>📁 {c["name"]}</span></label>'
            for c in cats
        ) + '</div>'


    # Checkboxen für Textkanäle (mit Alle auswählen / Abwählen)
    def _tch_checkboxes(field_name, box_id):
        sorted_tchs = sorted(tchs, key=lambda c: c.get("position", 0))
        if not sorted_tchs:
            return '<span style="color:var(--tx2);font-size:.82rem">Keine Textkanäle vorhanden.</span>'
        btns = (
            f'<div style="display:flex;gap:.4rem;margin-top:.35rem;margin-bottom:.15rem">'
            f'<button type="button" class="btn bs bsm" onclick="toggleCats(\'{box_id}\',true)">☑️ Alle auswählen</button>'
            f'<button type="button" class="btn bs bsm" onclick="toggleCats(\'{box_id}\',false)">☐ Alle abwählen</button>'
            f'</div>'
        )
        return btns + f'<div id="{box_id}" style="display:flex;flex-wrap:wrap;gap:.5rem;margin-top:.35rem">' + "".join(
            f'<label style="display:inline-flex;align-items:center;gap:.35rem;background:var(--bg3);'
            f'border:1px solid var(--bdr);border-radius:6px;padding:.35rem .65rem;font-size:.82rem;cursor:pointer">'
            f'<input type="checkbox" name="{field_name}" value="{c["id"]}">'
            f'<span># {c["name"]}</span></label>'
            for c in sorted_tchs
        ) + '</div>'

    perm_items = "".join(
        f'<div class="perm-item">'
        f'<span>{PERM_LABELS.get(pn, pn.replace("_"," ").title())}</span>'
        f'<div class="pbtns" data-p="{pn}">'
        f'<button type="button" class="pb pa" onclick="sp(\'{pn}\',\'allow\')">✓</button>'
        f'<button type="button" class="pb pn on" onclick="sp(\'{pn}\',\'neutral\')">−</button>'
        f'<button type="button" class="pb pd" onclick="sp(\'{pn}\',\'deny\')">✕</button>'
        f'</div></div>'
        for pn in PBITS
    )

    def _role_label(p):
        rid = p.get("role_id")
        if not rid:
            return "ohne Rolle / Kategorie"
        return "@" + next((r["name"] for r in rls if r["id"] == rid), "?")

    if presets:
        preset_opts = '<option value="">Preset wählen...</option>' + "".join(
            f'<option value="{p["name"]}">{p["name"]} ({_role_label(p)})</option>'
            for p in presets
        )
        preset_empty_warn = ""
    else:
        preset_opts = '<option value="">Keine Presets gespeichert</option>'
        preset_empty_warn = (
            '<div class="al awn" style="margin-bottom:.75rem">'
            '⚠️ Aktuell sind keine Presets für diesen Server gespeichert.'
            '</div>'
        )

    def _cat_badge(p):
        return ' <span class="tag tag-blue" style="font-size:.7rem">Kategorie</span>' if p.get("for_categories") else ""
    preset_rows = "".join(
        f'<tr>'
        f'<td><b>{p["name"]}</b>'
        f'{_cat_badge(p)}</td>'
        f'<td>{_role_label(p)}</td>'
        f'<td>{len(p.get("perms",{}))} Rechte</td>'
        f'<td>'
        f'<form method="POST" style="display:inline">'
        f'<input type="hidden" name="action" value="delete_preset">'
        f'<input type="hidden" name="preset_name_del" value="{p["name"]}">'
        f'<button class="btn bd bsm" onclick="return confirm(\'Preset löschen?\')">🗑️</button>'
        f'</form>'
        f'</td></tr>'
        for p in presets
    )

    body = (
        nav + '<div class="wrap">' + sidebar(gid, "chperms") +
        '<main class="main">' + alerts() +
        '<div class="pt">🔐 Channel-Rechte</div>'
        f'<p class="ps">Berechtigungen pro Channel & Rolle &bull; {len(presets)}/60 Presets</p>'

        # Apply perms
        '<div class="card"><div class="ct">Rechte direkt setzen</div>'
        '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:.75rem;margin-bottom:.875rem">'
        f'<div class="fg" style="margin:0"><label class="lbl">Kategorie filtern</label><select class="sel" onchange="filterCat(this.value)">{cat_opts}</select></div>'
        f'<div class="fg" style="margin:0"><label class="lbl">Channel</label><select class="sel" id="chsel" onchange="document.getElementById(\'perm-ch\').value=this.value">{ch_opts}</select></div>'
        f'<div class="fg" style="margin:0"><label class="lbl">Rolle</label><select class="sel" onchange="document.getElementById(\'perm-role\').value=this.value">{role_opts}</select></div>'
        '</div>'
        '<form method="POST" id="pf">'
        '<input type="hidden" name="action" value="apply">'
        '<input type="hidden" name="channel_id" id="perm-ch">'
        '<input type="hidden" name="role_id" id="perm-role">'
        '<input type="hidden" name="perms" id="perm-data">'
        '<div class="perm-grid">' + perm_items + '</div>'
        '<div style="display:flex;gap:.75rem;margin-top:1rem">'
        '<button type="submit" class="btn bp">💾 Speichern</button>'
        '<button type="button" class="btn bs" onclick="resetPerms()">🔄 Reset</button>'
        '</div></form></div>'

        # Save preset
        '<div class="card"><div class="ct">💾 Als Preset speichern</div>'
        '<form method="POST">'
        '<input type="hidden" name="action" value="save_preset">'
        '<input type="hidden" name="preset_perms" id="preset-perm-data">'
        '<div style="display:grid;grid-template-columns:1fr 1fr auto;gap:.75rem;align-items:flex-end">'
        '<div class="fg" style="margin:0"><label class="lbl">Preset Name</label><input name="preset_name" class="inp" placeholder="z.B. nur-lesen" required></div>'
        f'<div class="fg" style="margin:0"><label class="lbl">Für Rolle (optional)</label><select name="preset_role" class="sel">{preset_role_opts}</select></div>'
        '<button class="btn bp" onclick="syncPresetPerms()">💾 Speichern</button>'
        '</div>'
        '<div style="margin-top:.75rem">'
        '<label style="display:inline-flex;align-items:center;gap:.45rem;font-size:.84rem;cursor:pointer">'
        '<input type="checkbox" name="preset_for_cats" value="1"> Für Kategorien vormerken</label>'
        + _cat_checkboxes("preset_cats", "preset-cats-box") +
        '</div></form></div>'

        # Apply preset
        '<div class="card"><div class="ct">⚡ Preset anwenden</div>'
        + preset_empty_warn +
        '<form method="POST">'
        '<input type="hidden" name="action" value="apply_preset">'
        '<div style="display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:.75rem;align-items:flex-end">'
        f'<div class="fg" style="margin:0"><label class="lbl">Preset</label><select name="preset_name_apply" class="sel" required>{preset_opts}</select></div>'
        f'<div class="fg" style="margin:0"><label class="lbl">Einzelnes Ziel (optional)</label><select name="preset_channel" class="sel">{target_opts}</select></div>'
        f'<div class="fg" style="margin:0"><label class="lbl">Ziel-Rolle (bei Preset ohne Rolle)</label><select name="apply_role_override" class="sel">{override_role_opts}</select></div>'
        '<button class="btn bp">⚡ Anwenden</button>'
        '</div>'
        '<div style="margin-top:.75rem">'
        '<div class="lbl" style="margin-bottom:.25rem">Oder Kategorien ankreuzen (mehrfach auswählbar):</div>'
        + _cat_checkboxes("apply_cats", "apply-cats-box") +
        '</div></form></div>'


        # Sync text channels with category
        '<div class="card"><div class="ct">🔄 Textkanäle mit Kategorie synchronisieren</div>'
        '<p style="color:var(--tx2);font-size:.82rem;margin-bottom:.6rem">'
        'Wähle Textkanäle aus – ihre Berechtigungen werden exakt auf die ihrer jeweiligen Kategorie zurückgesetzt.'
        '</p>'
        '<form method="POST">'
        '<input type="hidden" name="action" value="sync_category">'
        + _tch_checkboxes("sync_channels", "sync-tchs-box") +
        '<div style="margin-top:.85rem">'
        '<button type="submit" class="btn bp">🔄 Ausgewählte Textkanäle synchronisieren</button>'
        '</div></form></div>'

        # Preset list
        '<div class="card"><div class="ct">📋 Gespeicherte Presets</div>'
        '<table class="tbl"><thead><tr><th>Name</th><th>Rolle</th><th>Rechte</th><th></th></tr></thead><tbody>'
        + (preset_rows or '<tr><td colspan="4" style="color:var(--tx2);text-align:center">Keine Presets</td></tr>')
        + '</tbody></table></div>'
        '</main></div>'

        '<script>'
        'var ps={};'
        'function sp(n,s){ps[n]=s;var g=document.querySelector(\'[data-p="\'+n+\'"]\');'
        'g.querySelectorAll(".pb").forEach(b=>b.classList.remove("on"));'
        'g.querySelector(".p"+s[0]).classList.add("on");upd()}'
        'function upd(){var d=JSON.stringify(ps);document.getElementById("perm-data").value=d;}'
        'function resetPerms(){ps={};document.querySelectorAll(".pb").forEach(b=>b.classList.remove("on"));'
        'document.querySelectorAll(".pn").forEach(b=>b.classList.add("on"));upd()}'
        'function filterCat(cv){document.getElementById("chsel").querySelectorAll("option").forEach(o=>'
        '{o.style.display=(!cv||o.dataset.cat==cv||!o.value)?"":"none"})}'
        'function toggleCats(id,state){var el=document.getElementById(id);if(!el)return;el.querySelectorAll(\'input[type="checkbox"]\').forEach(cb=>cb.checked=state);}'+'function syncPresetPerms(){document.getElementById("preset-perm-data").value=JSON.stringify(ps)}'
        'resetPerms();'
        '</script>'
    )
    return pg(body)
