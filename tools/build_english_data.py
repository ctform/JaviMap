# -*- coding: utf-8 -*-
"""Build native English group names, category guides and per-item descriptions for in-game EN mode.

Sources (all cached locally from gta6map.io official English pages + GTA6Help English data):
- raw/gta6map.io/en_pages/*.html            -> card English name & description per marker id
- raw/gta6map.io/weapon_pages_en/*.html     -> weapon "How to get it" + Details specs
- raw/gta6map.io/sv_vehicle_en/*.html       -> vehicle Location description + official "Base model"
- data/places.json / data/events.json       -> GTA6Help English note fallback

Output: data/english_extra.json
  { "g_en": {slug: name_en}, "u_en": {slug: {intro_en, how_en, tip_en}}, "t_desc_en": {task_id: desc_en} }
"""
import html
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "raw" / "gta6map.io"
DATA = BASE / "data"


def clean(x):
    return html.unescape(re.sub(r"<[^>]+>", "", x or "")).strip()


GROUP_EN = {
    "random-event": "Random Events",
    "easter-egg": "Easter Eggs",
    "yellow-loot-box": "Yellow Loot Boxes",
    "scoop-container": "Scoop Containers",
    "meteorite": "Meteorites",
    "safe": "Safes & Codes",
    "unique-weapon": "Weapon Variants",
    "cocaine-flamingo": "Cocaine Flamingos",
    "magazine": "Magazines",
    "ahol-street-art": "Ahol Street Art",
    "gold-doubloon": "Gold Doubloons",
    "style-magazine": "Magazine Styles",
    "kenton-treasure": "Kenton's Treasure",
    "rare-animal": "Rare Animals",
    "luxury-watch": "Luxury Watches",
    "card-right-wing": "Cards · Right Wing",
    "card-nine1nine": "Cards · 919",
    "card-ed-comics": "Cards · Ed Comics",
    "card-jack-of-hearts": "Cards · Jack of Hearts",
    "card-legends-of-ratface": "Cards · Ratface Legends",
    "waink-curiosity": "Waink Curiosities",
    "underwater-discovery": "Underwater Discoveries",
    "waink-landmark": "Waink Landmarks",
    "card-vice-city-club-de-futbol": "Cards · VC Futbol Club",
    "card-americas-next-top-hooker": "Cards · America's Next Top Hooker",
    "card-los-santos-corkers": "Cards · LS Corkers",
    "card-vice-city-narcos": "Cards · VC Narcos",
    "card-los-santos-panic": "Cards · LS Panic",
    "card-los-santos-pounders": "Cards · LS Pounders",
    "card-vice-city-manatees": "Cards · VC Manatees",
    "card-vice-city-flamingos": "Cards · VC Flamingos",
    "card-liberty-city-swingers": "Cards · LC Swingers",
    "card-liberty-city-wrath": "Cards · LC Wrath",
    "card-liberty-city-penetrators": "Cards · LC Penetrators",
    "souvenir-swimwear": "Souvenir & Swimwear Shops",
    "waink-sculpture": "Waink Sculptures",
    "kitty-litter-lab": "Kitty Litter Labs",
    "card-delights": "Cards · Delights",
    "noflusher-tag": "NoFlushers Codes",
    "wyman-car": "Wyman's Project Parts",
    "other-animal": "Other Animals",
    "card-backyard-wrestling": "Cards · Backyard Wrestling",
    "unique-animal": "Unique Animals",
    "book-swap": "Book Swaps",
    "playlist": "Unique Playlists",
    "mural": "1010 Murals",
    "peewee-billboard": "Peewee Billboards",
    "standout-vehicle": "Standout Vehicles",
    "under-the-bridge": "Under the Bridges",
    "stunt-jump": "Stunt Jumps",
    "basketball": "Basketball Hoops",
    "race": "Races",
    "drone-race": "Drone Races",
    "knife-flight": "Knife Flights",
    "gang-operation": "Gang Compounds",
    "smash-n-grab": "Smash & Grab Robberies",
    "fishing": "Fishing Spots",
    "arcade": "Arcade Machines",
    "base-jump": "Base Jumps",
    "pool": "Pool Tables",
    "shooting-range": "Shooting Ranges",
    "vehicle-request-randy": "Randy's Vehicle Requests",
    "meditation": "Meditation Spots",
    "vehicle-request-moses": "Moses's Vehicle Requests",
    "golf": "Golf Courses",
    "hidden-package": "Hidden Packages",
}

SPECIAL_GUIDES = {
    "random-event": {
        "intro_en": "Dynamic street encounters and limited-time incidents across Leonida. Most can be replayed at marked spawn points.",
        "how_en": "Go to the marked spot and stay in the area until the event starts. Check Background for chapter unlocks, character requirements and time-of-day windows (and whether you must not approach too early or leave the zone).",
        "tip_en": "If nothing spawns, drive 500m away, save/reload, or adjust in-game time to the window written in Background. Random events can conflict with each other when nearby ones are active.",
    },
    "easter-egg": {
        "intro_en": "Hidden secrets, references and unusual set pieces tucked away around Leonida.",
        "how_en": "Follow the marked coordinates to the exact spot and read Background for chapter or time-of-day prerequisites, passwords and special triggers.",
        "tip_en": "Some props or NPCs only spawn at specific hours or after certain story chapters. Check the last line of Background before making a trip.",
    },
    "unique-weapon": {
        "intro_en": "127 unique weapons on one list. Colored tags show how each one is obtained (Field Pickup, Gun Store, Gang Compound, Special Condition, Mission), sorted by source and weapon class.",
        "how_en": "Open Weapon Variants and group by the colored source tags: Field Pickup needs no fight, Gun Store items are bought at specific shops, Gang Compound items require raiding hideouts, Special Condition items need passwords or timed events, and Mission items come from missions. Read Background for exact steps.",
        "tip_en": "Weapons marked for Ultimate Edition stores or specific chapters have that noted in Background. Once picked up, hold A / Space or click the button to mark done so you do not revisit them.",
    },
    "style-magazine": {
        "intro_en": "45 style magazines scanned with the phone's AI-sukui camera to unlock hairstyles, beards, makeup and tattoos. Tagged by Jason Hair / Jason Beard / Lucia Hair / Lucia Makeup / Tattoo.",
        "how_en": "Go to the magazine, open the phone's AI-sukui camera and scan the magazine to unlock the style, then equip it at a barber / salon / tattoo shop. Same tag items are grouped together.",
        "tip_en": "You only need to scan the magazine once to unlock the style permanently; you do not have to apply every tattoo if you just want the collection complete.",
    },
    "magazine": {
        "intro_en": "Magazine collectibles grouped by magazine series, issue number and spawn point so every copy and variant stays next to each other.",
        "how_en": "Pick up the magazine at the marked position (usually on tables, beds, chairs or counters). Names like (i/n) mean several spawn locations for the same magazine — you only need one.",
        "tip_en": "Issue points sharing the same series and issue are alternative spawn spots, not different magazines.",
    },
    "standout-vehicle": {
        "intro_en": "Special factory/finish versions of vehicles parked around the map. Same base models are grouped together, with Drive tags where access rules apply (Direct Drive / Locked / Key Cloner).",
        "how_en": "Drive or walk to the marked parking spot. Locked cars require breaking in or a Key Cloner; cars tagged Direct Drive can be taken straight away. Steal it or store it in a garage depending on the note.",
        "tip_en": "If a specific car did not spawn, save and reload a save file while standing near the spot (classic workaround for Grady's Slamvan and other stubborn spawns).",
    },
    "souvenir-swimwear": {
        "intro_en": "24 souvenir, swimwear and summer-clothing stores — shop locations, not items lying on the ground.",
        "how_en": "Enter the shop and buy what you want from the racks and counter, then mark it done manually if you track shops.",
        "tip_en": "For hairstyle/outfit unlock magazines, see Magazine Styles in Collectibles instead.",
    },
    "vehicle-request-randy": {
        "intro_en": "Randy's 17-car export wish list (unlocks in Chapter 3 after 'Clonin' Keys, Makin' Gs'): 8 cars at fixed parking spots + 8 street-spawn models (any one you find counts) + the final Truffade Thrax from its own mission. Listed by Fixed Spot / Street Spawn / Mission Car, plus 3 bonus side-mission cars at the end (not part of the 17). Deliver to Leonida Auto World in Balsero; Randy has a daily buying budget. Reward for completing the list: a custom Pegassi Tempesta.",
        "how_en": "Fixed Spot: go to the garage/lot after Randy calls for that car. Street Spawn: not parked at one exact point — follow the waypoint to a known spawn area and drive around neighboring blocks (all official coordinates are listed in Background), or save/reload. Mission Car (Thrax): only spawns on Dalton Island during its mission after you deliver every other wish-list car and Randy calls you. A Key Cloner is needed for most cars.",
        "tip_en": "Mark done per model: deliver one copy of a street-spawn model and check it off. The 'Bonus / Side Car' tagged items (Zorrusso opening mission, Mamba GT '64 side mission) are NOT part of the 17 — don't grind them to fill the list.",
    },
    "vehicle-request-moses": {
        "intro_en": "Moses's vehicle request deliveries.",
        "how_en": "Find the requested vehicle and deliver it to the marked drop-off point described in Background.",
        "tip_en": "Save before handing over rare or modified vehicles in case you want to keep a personal copy.",
    },
    "safe": {
        "intro_en": "Safes and combination-locked loot boxes around Leonida. Known combinations are written directly in Background when available.",
        "how_en": "Go to the marked safe and enter the combination from Background, or crack it according to the note. Requires chapter prerequisites only where stated.",
        "tip_en": "Copy the password from Background into your memory before opening the dial UI.",
    },
    "gang-operation": {
        "intro_en": "Gang hideouts and illegal operations, tagged by security level (High / Medium / Low).",
        "how_en": "Approach or clear the compound and complete the loot objective. Check the security tag to pick easier targets first.",
        "tip_en": "Bring body armor and ammo for High security tags; watch for reinforcements after the alarm.",
    },
    "smash-n-grab": {
        "intro_en": "Smash & grab store robberies across Leonida, tagged by security level.",
        "how_en": "Break into or threaten the target store and grab the register/vault loot, then lose the cops. Security tag shows expected resistance.",
        "tip_en": "Smash & grab jobs have a short escape timer once started — park a fast getaway car facing the street before going in.",
    },
    "hidden-package": {
        "intro_en": "Hidden Packages: stashes of cash and supplies hidden in fixed indoor spots (cash boxes, lockboxes, fireplaces, crypts). Not counted toward game completion, but always worth a visit.",
        "how_en": "Go inside the marked building and look for the black cash box or container at the exact spot described in Background (room, floor, furniture). Check Background for shelf/floor hints when a stash isn't in plain sight.",
        "tip_en": "Several stashes respawn their supplies if you leave the area and come back later, though loot contents can be random.",
    },
}


def default_guide(slug, name_en):
    if slug.startswith("card-"):
        intro = f"{name_en.replace('Cards · ', '')} card set locations. Collect all cards in the series for completion."
        how = "Go to each marked spot and pick up the card (usually lying on a table, counter, shelf or window ledge). Names with (i/n) are different positions of cards in this series."
        tip = "Mark each card done in the panel so you only search for the ones still missing."
    elif slug in ("rare-animal", "unique-animal", "other-animal"):
        intro = f"{name_en} spawning at specific habitats across Leonida (tagged Mammal / Reptile / Bird where applicable)."
        how = "Go to the marked habitat and search nearby on foot. Check Background for active time-of-day and weather notes (some animals avoid heavy rain)."
        tip = "Approach quietly on foot without firing nearby, and move slowly through tall grass."
    elif slug in ("stunt-jump", "under-the-bridge", "knife-flight", "base-jump"):
        intro = f"{name_en} stunt/challenge spots around Leonida."
        how = "Use a suitable vehicle or parachute and perform the stunt as indicated in Background (direction and landing spot often matter for stunt jumps and knife flights)."
        tip = "For stunt jumps and knife flights, hit the ramp or gap straight and at high speed rather than sideways."
    elif slug in ("basketball", "pool", "golf", "arcade", "shooting-range", "fishing"):
        intro = f"{name_en} interactive activity locations."
        how = "Walk up to the marked spot and press the on-screen prompt to start the activity."
        tip = "Some activities require minimal story progression or unlock after a specific mission."
    else:
        intro = f"{name_en} collectibles and spots across the map."
        how = "Go to the marked coordinates and interact with or pick up the item shown in the photo. Check Background for any chapter or time conditions."
        tip = "If you arrive and see nothing, check Background for prerequisite chapter/time conditions, or reload a save nearby."
    return {"intro_en": intro, "how_en": how, "tip_en": tip}


def section_text(h, title_pat):
    m = re.search(r"<h2[^>]*>" + title_pat + r"</h2>(.*?)(?=<h2|</section>)", h, re.S)
    if not m:
        return ""
    ps = [clean(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", m.group(1), re.S)]
    ps = [p for p in ps if p]
    if not ps:
        ps = [clean(m.group(1))]
    txt = "\n".join(ps)
    txt = re.sub(r"\s*Show on map\s*$", "", txt).strip()
    return txt


def main():
    tasks_doc = json.loads((DATA / "tasks.json").read_text(encoding="utf-8"))
    slugs = [g["slug"] for g in tasks_doc["groups"]]
    assert set(GROUP_EN) == set(slugs), f"GROUP_EN mismatch: missing={set(slugs)-set(GROUP_EN)} extra={set(GROUP_EN)-set(slugs)}"

    # 1. English location cards: marker id -> English description
    page_desc = {}
    page_name = {}
    for fp in sorted((RAW / "en_pages").glob("*.html")):
        s = fp.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'<li id="([a-z0-9]+)"', s):
            iid = m.group(1)
            end = s.find("</li>", m.start())
            chunk = s[m.start():end if end > 0 else len(s)]
            h = re.search(r"<h3[^>]*>(.*?)</h3>", chunk, re.S)
            de = re.search(r'<p class="[^"]*lc-desc[^"]*"[^>]*>(.*?)</p>', chunk, re.S)
            if not de:
                de = re.search(r'whitespace-pre-line[^"]*"[^>]*>(.*?)</p>', chunk, re.S)
            if de:
                page_desc[iid] = clean(de.group(1))
            if h:
                page_name[iid] = clean(h.group(1))
    print("english location cards parsed:", len(page_desc))

    # English region label per marker id via <dt> index alignment with Chinese cards ("地区")
    zh_label_idx = {}
    for fp in sorted((RAW / "zh_pages").glob("*.html")):
        zs = fp.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'<li id="([a-z0-9]+)"', zs):
            iid = m.group(1)
            end = zs.find("</li>", m.start())
            chunk = zs[m.start():end if end > 0 else len(zs)]
            dts = [clean(d) for d in re.findall(r"<dt[^>]*>(.*?)</dt>", chunk, re.S)]
            for k, dname in enumerate(dts):
                if dname == "地区":
                    zh_label_idx[iid] = k
                    break
    en_area_by_mid = {}
    for fp in sorted((RAW / "en_pages").glob("*.html")):
        es = fp.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'<li id="([a-z0-9]+)"', es):
            iid = m.group(1)
            end = es.find("</li>", m.start())
            chunk = es[m.start():end if end > 0 else len(es)]
            # Prefer new <span class="lc-area"> label directly (no dt-index alignment needed)
            am = re.search(r'<span class="lc-area"[^>]*>(.*?)</span>', chunk, re.S)
            if am:
                area_txt = clean(re.sub(r"Show on map.*", "", am.group(1))).strip()
                if area_txt:
                    en_area_by_mid[iid] = area_txt
                    continue
            if iid not in zh_label_idx:
                continue
            dds = [clean(d) for d in re.findall(r"<dd[^>]*>(.*?)</dd>", chunk, re.S)]
            k = zh_label_idx[iid]
            if k < len(dds) and dds[k]:
                en_area_by_mid[iid] = dds[k]


    # 2. Weapon how + specs
    wmap = json.loads((DATA / "marker_weapon_map.json").read_text(encoding="utf-8"))
    w_en_cache = {}

    def weapon_desc(mid, tag):
        if mid in w_en_cache:
            return w_en_cache[mid]
        ws = (wmap.get(mid) or [{}])[0].get("id", "")
        p = RAW / "weapon_pages_en" / f"{ws}.html"
        out = ""
        if ws and p.exists():
            s = p.read_text(encoding="utf-8", errors="replace")
            how = section_text(s, r"How to get it")
            md = re.search(r"<h2[^>]*>Details</h2>(.*?)(?=<h2|</section>)", s, re.S)
            specs = []
            if md:
                dts = {clean(a): clean(b) for a, b in re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", md.group(1), re.S)}
                for k in ("Class", "Caliber", "Fire mode", "Manufacturer"):
                    if dts.get(k):
                        specs.append(f"{k}: {dts[k]}")
            parts = []
            if how:
                parts.append(how)
            else:
                parts.append(f"Unique weapon acquisition type: {tag}.")
            if specs:
                parts.append("Specs — " + " · ".join(specs))
            out = "\n".join(parts)
        w_en_cache[mid] = out
        return out

    # 3. Standout vehicle slug mapping from list page hrefs
    sv_html = (RAW / "zh_pages" / "standout-vehicle.html").read_text(encoding="utf-8")
    mid2sv = {}
    for m in re.finditer(r'<li id="([a-z0-9]+)"', sv_html):
        chunk = sv_html[m.start():sv_html.find("</li>", m.start())]
        h = re.search(r'href="/zh-CN/vehicle/([^"]+)"', chunk)
        if h:
            mid2sv[m.group(1)] = h.group(1)
    sv_en_cache = {}

    def sv_desc(mid):
        if mid in sv_en_cache:
            return sv_en_cache[mid]
        slug = mid2sv.get(mid, "")
        p = RAW / "sv_vehicle_en" / f"{slug}.html"
        out = ""
        if slug and p.exists():
            s = p.read_text(encoding="utf-8", errors="replace")
            txt = section_text(s, r"[^<]*Location")
            if not txt:
                for pm in re.finditer(r"<p[^>]*>(.*?)</p>", s, re.S):
                    t = clean(pm.group(1))
                    if t.startswith("Unique ") and ("found " in t or "parked" in t):
                        txt = t
                        break
            bm = re.search(r"<dt[^>]*>Base model</dt>\s*<dd[^>]*>(.*?)</dd>", s, re.S)
            base = clean(bm.group(1)) if bm else ""
            parts = [x for x in (txt,) if x]
            if base:
                parts.append("Base model: " + base)
            out = "\n".join(parts)
        sv_en_cache[mid] = out
        return out

    tasks = tasks_doc["tasks"]
    t_desc_en = {}
    hits_page, hits_weapon, hits_sv, hits_empty = 0, 0, 0, 0
    for t in tasks:
        tid, grp = t["id"], t["group"]
        mid = tid[3:] if tid.startswith("mk_") else tid
        de = ""
        if grp == "unique-weapon":
            de = weapon_desc(mid, t.get("tag_zh") or "")
            hits_weapon += 1 if de else 0
        elif grp == "standout-vehicle":
            de = sv_desc(mid) or page_desc.get(mid, "")
            hits_sv += 1 if de else 0
        else:
            de = page_desc.get(mid, "")
            if de:
                hits_page += 1
        extra_en = (t.get("_extra_desc_en") or "").strip()
        if extra_en:
            # For consolidated random events without official page text, append extra summary cleanly
            if de:
                if extra_en not in de:
                    de = de + extra_en
            else:
                de = extra_en
        if not de:
            if grp == "style-magazine":
                de = f"Style magazine unlocking: {t.get('name_en') or t['name_zh']}. Open the phone's AI-sukui camera and scan the magazine at this marked spot to unlock the style."
            elif grp == "random-event":
                # Never leave random-event EN background blank (avoid falling back to generic category blurb)
                de = f"{t.get('name_en') or 'Random event'} — random street encounter in Leonida. Check the Trigger section for spawn rules and drive through the area to find it."
            hits_empty += 1
        t_desc_en[tid] = de
        # per-task English area

    u_en = {}
    for g in tasks_doc["groups"]:
        slug = g["slug"]
        base = SPECIAL_GUIDES.get(slug) or default_guide(slug, GROUP_EN[slug])
        u_en[slug] = base
    u_en["vehicle-request-moses"] = {
        "intro_en": "Moses's vehicle-stealing jobs (unlocks in Chapter 2; meet Moses in Chapter 1). His base job 'Steal Vehicles for Moses' asks for 6 cars one by one in a fixed order via text message (~$18,610 total plus condition bonus). A 7th location on the map is a follow-up motorcycle request (Western Nightblade) that unlocks after main mission 'Afternoon Delight'.",
        "how_en": "Check Moses's texts to see which car he wants next — cars usually spawn only after he mentions them. Find the listed car (some garages use keypad code 2727, or require knocking out a guard / distracting a dog) and deliver it as instructed. Save/reload or try later if a car hasn't spawned yet.",
        "tip_en": "Finishing his chain unlocks the reward car 'Moses' Sultan' (in our Standout Vehicles category at (-6433, 3276) south of Moses's garage; search 'Moses' to find it). From Chapter 1 onward, cars without trackers can also be registered with him.",
    }
    u_en["wyman-car"] = {
        "intro_en": "ULTIMATE EDITION ONLY: Wyman's restoration parts hunt. These 15 points are PARTS pickups, NOT drivable cars! Wyman restores 4 classic cars in order: '67 Transgressor (3 parts), '70 Riata (3 parts), '64 Mamba GT (4 parts), Reynolds Kit Car (5 parts).",
        "how_en": "Start 'Help Wyman' by picking up Wyman's '67 Dominator Buggy at Paradise Garage in Watson Bay. Wyman asks for parts car-by-car in order. Each part has several spawn locations — you only need the required number of parts, not every marked spot. Some containers require the Chapter 3 Cut-Off Tool.",
        "tip_en": "Restored cars are at Wyman's scrapyard in Capri and are listed in our Standout Vehicles category (Axanthic Transgressor, Survivor Riata, Endurance Mamba GT, Reynolds Revival Kit Car — search their names to set a waypoint). Completing the chain rewards the finished cars and Wyman's buggy.",
    }
    u_en["noflusher-tag"] = {
        "intro_en": "NoFlushers secret markers (QR posters and a few ground chalk marks). Scanning them is required to unlock a special Thrax on Starfish Island.",
        "how_en": "Scan the QR code or chalk mark with your phone's AI-sukui scanner. There are 15 markers across the map, but you ONLY need to scan ANY 10 of them to start the task — after 10, remaining markers can no longer be scanned (expected).",
        "tip_en": "Once 10 are scanned, go to the mansion garage on Starfish Island for the 'Truffade Andrew Node's Thrax' (listed in Standout Vehicles at (826, 428)).",
    }
    u_en["mural"] = {
        "intro_en": "1010 Mural photo contract (5 large street murals). Completing all 5 gives you the code 1010 to unlock a garage holding the hidden '1010 Cheetah'.",
        "how_en": "First accept the 1010 mural contract from @1010's Snapmatic post in early Chapter 3. Then go to each marker (it marks where you STAND to photograph, often on the ground or a neighboring roof) and take a photo with the phone's regular Camera — NOT AI-sukui scan.",
        "tip_en": "After all 5 photos, use code 1010 at the warehouse garage in Salton (same spot as '1010 Cheetah' in Standout Vehicles at (-1410, -1277)) to claim the car.",
    }

    zh_area_map = json.loads((DATA / "labels_zh.json").read_text(encoding="utf-8"))
    en_area_rev = {v: k for k, v in zh_area_map.items()}
    t_area_en = {}
    for t in tasks:
        tid = t["id"]
        mid = tid[3:] if tid.startswith("mk_") else tid
        ae = en_area_by_mid.get(mid) or en_area_rev.get(t.get("area_zh", ""), "")
        # If area_zh already ASCII English keep it
        az = t.get("area_zh", "")
        if not ae and az and not re.search(r"[\u4e00-\u9fff]", az):
            ae = az
        # Compound like "X · Vice City": translate prefix if possible
        if not ae and " · " in az:
            pre = az.split(" · ", 1)[0]
            if pre in en_area_rev:
                ae = en_area_rev[pre] + " · Vice City"
        t_area_en[tid] = ae
    out = {"g_en": GROUP_EN, "u_en": u_en, "t_desc_en": t_desc_en, "t_area_en": t_area_en}
    (DATA / "english_extra.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"english_extra written: groups={len(GROUP_EN)} guides={len(u_en)} desc non-empty={sum(1 for v in t_desc_en.values() if v)}/{len(t_desc_en)} (page={hits_page}, weapon={hits_weapon}, sv={hits_sv})")


if __name__ == "__main__":
    main()
