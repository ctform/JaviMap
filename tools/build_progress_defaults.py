"""Build the standalone 1.0.2.1 mappings from pinned public data and JaviMap data.json.

Run python -m tools.build_progress_defaults --data DATA_JSON --sources SOURCE_FOLDER.
The sources folder contains three CompletionistVI files and collectibles.tsv.
No reference code is executed. No player state or local mod configuration is read.
"""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from .build_auto_mapping import match_style, parse_style_spots
from .import_weapon_discovery import parse_weapon_list

DIGESTS = {
    "completionist_data.luau": "9757684d92c0eae2a4061568026fa6c08b0eefe2025e29b443fcd7cf2c0dfe84",
    "completionist_extra.luau": "d10742f88b8b04cb520d85f4cbbc62aa1ee1ef6cbbf001d53f5fb7602fd3390a",
    "completionist_lists.luau": "7c57fc9c0083f86932b90bfdd5c27881ce353d6ad384a91a03c7f2f5ee3a7d13",
    "collectibles.tsv": "5e27596465cee21f1de9cdd16e861ad7b4bf5cd4b21a0eb01c10257dc73528b9",
}
CARD = re.compile(
    r'^\{ "c-[^"]+", ([-.\d]+), ([-.\d]+), [-.\d]+, ("(?:[^"\\]|\\.)+"), '
    r'(?:key = 0x([a-fA-F0-9]{1,8}), )?note = "Set: ([^."]+)', re.MULTILINE
)
DELIGHTS = {"Cleo": "0x800d7c8a", "Lucky": "0x3ff90023"}
OUTPUT = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker/auto_progress.defaults.json"


def pinned(path, digest):
    payload = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError(f"Unexpected source revision for {path.name}")
    return payload.decode("utf-8")


def card_records(source, catalog):
    catalog_keys = {"0x" + line.split("\t")[0] for line in catalog.splitlines()
                    if line.endswith("\tcollectible cards")}
    known = set()
    rows = []
    for x, y, label, key, group in CARD.findall(source):
        name = json.loads(label)
        if key:
            identity = "0x" + key.lower().zfill(8)
            known.add(identity)
        elif group == "Delights" and name in DELIGHTS:
            identity = DELIGHTS[name]
        else:
            raise ValueError("Unexpected unkeyed card")
        rows.append((group, name, float(x), float(y), identity))
    if len(known) != 478 or len(rows) != 480 or catalog_keys != known | set(DELIGHTS.values()):
        raise ValueError("Public card catalog and reference rows disagree")
    return rows


def card_markers(pins, records):
    index = {}
    for row in pins:
        group, _, title = row[7].partition(" card: ")
        identity = group.casefold(), title.removesuffix(" (Standard)").casefold()
        index.setdefault(identity, []).append(row)
    matched = {}
    used = set()
    for group, name, x, y, key in records:
        candidates = index.get((group.casefold(), name.casefold()), ())
        nearby = [row[0] for row in candidates if math.hypot(row[5] - x, row[6] - y) <= 15]
        if len(nearby) != 1 or nearby[0] in matched or key in used:
            raise ValueError(f"Unmatched or ambiguous card in {group}: {name}")
        matched[nearby[0]] = key
        used.add(key)
    return matched


def variant_markers(rows, keys):
    first, entries, links = {}, {}, {}
    for row in rows:
        marker, name, image = row[0], row[7], row[9]
        if name not in keys:
            raise ValueError("Variant name missing from source")
        if name in first:
            primary, thumb = first[name]
            if not thumb or image != thumb:
                raise ValueError("Alternate variant thumbnails disagree")
            links[marker] = primary
        else:
            first[name] = marker, image
            entries[marker] = keys[name]
    return entries, links


def variant_keys(source):
    section = source.split('id = "variant"')[1].split('\n} },')[0]
    pairs = re.findall(r'^\{ "[^"]+", "([^"]+)", .*?keys = \{ 0x([a-fA-F0-9]{1,8}) ', section, re.M)
    keys = {name: "0x" + key.lower().zfill(8) for name, key in pairs}
    if len(keys) != 130 or len(set(keys.values())) != 130:
        raise ValueError("Unexpected variant list")
    return keys


# Laxa pickup order observed in a controlled session. LC groups these keys
# under the wreck without assigning individual treasure names.
LAXA_TREASURES = {
    "mk_cp4dbw23": ("Ceremonial Spoon", "0xa539f30a"),
    "mk_eg18j6xq": ("Golden Pendant", "0xa2f04a0d"),
    "mk_kn1xn1dx": ("Golden Chalice", "0xee45df9f"),
    "mk_yfqv8mpx": ("Ancient Snuff Box", "0x74265e93"),
    "mk_fejepmfh": ("Battered Doubloon", "0x52b83662"),
}

# Cinco Torres and Lujuriosa pickups in observed order. Positions are
# player coordinates at the recorded transitions.
OTHER_WRECK_TREASURES = {
    "mk_sq6h06aw": ("Captain's Whistle", "0xea7cbef6"),
    "mk_rykv8rxb": ("Pirate's Buckle", "0x23fa401d"),
    "mk_s17364g2": ('Ivory Sundial', "0x4c26fa50"),
    "mk_rww9qhfe": ('Astrolabe', "0xfbb85986"),
    "mk_cam3t1zx": ('Ceramic Pirate', "0x742f68c2"),
    "mk_kfhdjekv": ('Naval Hourglass', "0xa437d1c4"),
    "mk_qyf8arfz": ('Ancient Ingot', "0xe2e7de31"),
    "mk_vsfajy20": ('Avian Plate', "0x9d0dbea0"),
    "mk_fwgg89rn": ('Golden Fish', "0xb2c303c7"),
    "mk_mvmwmx8f": ("Lover's Grail", "0x3a2885ac"),
    "mk_bavp1545": ('Ancient Bracelet', "0x7be487ae"),
    'mk_wnw18630': ('Ceremonial Plate', "0x6c8870a3"),
    'mk_g8br9g1k': ('Golden Glove', "0x4254a188"),
    'mk_t7vnte30': ('Ancient Ceremonial Mask', "0x82c98b2b"),
    'mk_zwy45d16': ('Rusty Doubloon', "0x28b6d5cb"),
    'mk_f5csrhn3': ('Sacred Necklace', "0xeed658e3"),
    'mk_zw7te55w': ('Jade-Eye Cup', "0x52ca3266"),
    'mk_k0y4e52p': ('Jade-Lobe Tankard', "0x653a219b"),
    'mk_k04d7hgy': ('Shiny Doubloon', "0x2e399177"),
    'mk_qsfxffqc': ('Ceremonial Knife', "0x6dab17f2"),
    'mk_cz9ak3yf': ('Golden Statuette', "0xcb19ec97"),
    'mk_xzcxctx9': ('Golden Llama', "0x691fe532"),
    'mk_z0ec2k87': ('Ceremonial Bowl', "0x97b48f8b"),
}

OTHER_WRECK_COORDINATES = {
    "mk_sq6h06aw": {"x": -7047.8, "y": -2568.9, "z": -22.1},
    "mk_rykv8rxb": {"x": -7056.5, "y": -2581.8, "z": -21.4},
    "mk_s17364g2": {"x": -7076.8, "y": -2579.1, "z": -19.7},
    "mk_rww9qhfe": {"x": -7064.1, "y": -2545.2, "z": -20.4},
    "mk_cam3t1zx": {"x": -7090.8, "y": -2542.8, "z": -16.2},
    "mk_kfhdjekv": {"x": -7101, "y": -2574.2, "z": -16.5},
    "mk_qyf8arfz": {"x": -7623.558, "y": -867.647, "z": -31.007},
    "mk_vsfajy20": {"x": -7603.536, "y": -865.834, "z": -29.617},
    "mk_fwgg89rn": {"x": -7620.759, "y": -877.831, "z": -31.436},
    "mk_mvmwmx8f": {"x": -7638.945, "y": -846.532, "z": -26.784},
    "mk_bavp1545": {"x": -7658.853, "y": -855.027, "z": -24.558},
    'mk_wnw18630': {"x": -2575.534, "y": -6797.115, "z": -4.618},
    'mk_g8br9g1k': {"x": -2563.53, "y": -6805.219, "z": -5.527},
    'mk_t7vnte30': {"x": -2574.545, "y": -6820.788, "z": -7.06},
    'mk_zwy45d16': {"x": -2577.172, "y": -6811.221, "z": -6.337},
    'mk_f5csrhn3': {"x": -2564.449, "y": -6815.87, "z": -6.391},
    'mk_zw7te55w': {"x": -2586.706, "y": -6806.949, "z": -5.495},
    'mk_k0y4e52p': {"x": -2795.779, "y": -6904.748, "z": -9.338},
    'mk_k04d7hgy': {"x": -2816.429, "y": -6895.848, "z": -8.334},
    'mk_qsfxffqc': {"x": -2795.686, "y": -6888.001, "z": -8.238},
    'mk_cz9ak3yf': {"x": -2783.105, "y": -6896.726, "z": -9.154},
    'mk_xzcxctx9': {"x": -2771.704, "y": -6905.157, "z": -9.386},
    'mk_z0ec2k87': {"x": -2763.538, "y": -6920.351, "z": -10.472},
}


# Santa Sierra pickups in observed order. Coordinates are player positions
# at the recorded native transition, used as interaction-position estimates.
SIERRA_TREASURES = {
    "mk_dgm0mpg1": ("Santa Sierra Bell", "0x2b02365a"),
    "mk_fw7sx7m8": ("Dividing Compass", "0x68e510ef"),
    "mk_prh4gwtr": ("Ornate Pocket Watch", "0x521b7e54"),
    "mk_by1zde2p": ("Worn Doubloon", "0x0f8ac5dd"),
    "mk_vje8e08b": ("Silver Hip Flask", "0xc138c2c1"),
    "mk_n8cd4r40": ("Brass Spyglass", "0x2708959b"),
}

SIERRA_COORDINATES = {
    "mk_dgm0mpg1": {"x": -1881.109, "y": -7013.377, "z": -15.064},
    "mk_fw7sx7m8": {"x": -1882.388, "y": -7021.268, "z": -14.649},
    "mk_prh4gwtr": {"x": -1870.659, "y": -6998.555, "z": -14.843},
    "mk_by1zde2p": {"x": -1867.208, "y": -6984.474, "z": -14.840},
    "mk_vje8e08b": {"x": -1866.293, "y": -7027.200, "z": -16.782},
    "mk_n8cd4r40": {"x": -1875.962, "y": -7034.730, "z": -15.550},
}


# Noche pickup order observed in game. IDs and interaction coordinates were
# cross-referenced with the named Kenton records in GTAVIMap / LootGoblin.
NOCHE_TREASURES = {
    "mk_wf98sfm2": ("Ivory Saint", "0xad2576d1"),
    "mk_svzeqzz9": ("Purple Gemstone", "0x2b67b3f1"),
    "mk_yc44j55c": ("Stained Doubloon", "0x5e98f6be"),
    "mk_qyaf416f": ("Dragon Pipe", "0xab4a4eeb"),
    "mk_pak42f4r": ("Antique Candlestick", "0xd6057100"),
    "mk_f0x9ngef": ("Serpentine Statue", "0xdf7ca845"),
    "mk_w6m71wzr": ("Pewter Gauntlet", "0x6582624d"),
}

NOCHE_COORDINATES = {
    "mk_wf98sfm2": {"x": -2631.42, "y": -7153.31, "z": -47.8},
    "mk_svzeqzz9": {"x": -2614.01, "y": -7159.39, "z": -53.31},
    "mk_yc44j55c": {"x": -2596.62, "y": -7158.15, "z": -55.25},
    "mk_qyaf416f": {"x": -2625.56, "y": -7166.15, "z": -51.69},
    "mk_pak42f4r": {"x": -2642.56, "y": -7166.95, "z": -48.23},
    "mk_f0x9ngef": {"x": -2650.88, "y": -7159.93, "z": -44.28},
    "mk_w6m71wzr": {"x": -2641.51, "y": -7153.02, "z": -44.45},
}


def other_wreck_treasures(groups):
    rows = {row[0]: row for row in groups["kenton-treasure"]}
    result = {}
    for marker, (name, key) in OTHER_WRECK_TREASURES.items():
        if marker not in rows or rows[marker][7] != name:
            raise ValueError("Wreck treasure marker changed: " + marker)
        result[marker] = key
    return result


def sierra_treasures(groups):
    rows = {row[0]: row for row in groups["kenton-treasure"]}
    result = {}
    for marker, (name, key) in SIERRA_TREASURES.items():
        if marker not in rows or rows[marker][7] != name:
            raise ValueError("Santa Sierra treasure marker changed: " + marker)
        result[marker] = key
    return result


def noche_treasures(groups):
    rows = {row[0]: row for row in groups["kenton-treasure"]}
    result = {}
    for marker, (name, key) in NOCHE_TREASURES.items():
        if marker not in rows or rows[marker][7] != name:
            raise ValueError("Noche treasure marker changed: " + marker)
        result[marker] = key
    return result


# Interaction coordinates matched by collectible key in local story metadata.
LAXA_COORDINATES = {'mk_cp4dbw23': {'x': -3226.562, 'y': -7506.3145, 'z': -10.985514}, 'mk_eg18j6xq': {'x': -3246.2546, 'y': -7498.403, 'z': -11.041376}, 'mk_kn1xn1dx': {'x': -3250.493, 'y': -7490.6226, 'z': -10.993749}, 'mk_yfqv8mpx': {'x': -3262.332, 'y': -7498.878, 'z': -8.943}, 'mk_fejepmfh': {'x': -3243.1274, 'y': -7519.742, 'z': -9.853969}}


def laxa_treasures(groups):
    rows = {row[0]: row for row in groups["kenton-treasure"]}
    result = {}
    for marker, (name, key) in LAXA_TREASURES.items():
        if marker not in rows or rows[marker][7] != name:
            raise ValueError("Laxa treasure marker changed: " + marker)
        result[marker] = key
    return result


def extra_markers(source, groups, review=None):
    # Restrict to categories with matching individual collectible semantics.
    mapping = {"art": ["ahol-street-art"], "tag": ["noflusher-tag"],
               "mural": ["mural"], "underwater": ["underwater-discovery"],
               "waink": ["waink-curiosity", "waink-landmark", "waink-sculpture"]}
    result = {}
    for family, slugs in mapping.items():
        section = source.split('id = "' + family + '"')[1].split('} },')[0]
        rows = re.findall(r'^\{ "[^"]+", ([-.\d]+), ([-.\d]+), [-.\d]+, (?:"([^"]*)",)?\s*key = 0x([a-fA-F0-9]{1,8})', section, re.M)
        if not rows:
            raise ValueError("Missing source family " + family)
        pins = [(slug, row) for slug in slugs for row in groups[slug]]
        edges = [[j for j,(x,y,name,k) in enumerate(rows)
                  if math.hypot(row[5]-float(x), row[6]-float(y)) <= 5]
                 for slug,row in pins]
        reverse = {}
        for matches in edges:
            for j in matches: reverse[j] = reverse.get(j,0)+1
        for (slug,row), matches in zip(pins,edges):
            if review is not None:
                review.append({"group": slug, "marker": row[0],
                               "status": "unmatched" if not matches else "needs_identity_review"})
            if len(matches)==1 and reverse[matches[0]]==1:
                x,y,name,key = rows[matches[0]]
                title = row[7].split(": ",1)[-1]
                if name and title.casefold() == name.casefold():
                    result.setdefault(slug,{})[row[0]] = "0x"+key.lower().zfill(8)
                    if review is not None: review[-1]["status"] = "name_and_location_match"
    return result


def build(data, folder):
    sources = {name: pinned(folder / name, digest) for name, digest in DIGESTS.items()}
    groups = {}
    for row in data["t"]:
        groups.setdefault(data["g"][row[1]][0], []).append(row)
    card_groups = {slug: rows for slug, rows in groups.items() if slug.startswith("card-")}
    records = card_records(sources["completionist_data.luau"], sources["collectibles.tsv"])
    matched = card_markers([row for rows in card_groups.values() for row in rows], records)
    cards = {slug: {row[0]: matched[row[0]] for row in rows if row[0] in matched}
             for slug, rows in card_groups.items()}
    spots = parse_style_spots(sources["completionist_extra.luau"])
    styles = {row["marker_id"]: row["key"] for row in match_style(data, spots, 5)
              if row["status"] == "candidate_review"}
    lists = sources["completionist_lists.luau"]
    models, names = parse_weapon_list(lists)
    variants, links = variant_markers(groups["unique-weapon"], variant_keys(lists))
    if (len(cards), len(styles), len(variants), len(links)) != (18, 45, 123, 4):
        raise ValueError("JaviMap groups do not match expected release")
    collectibles = extra_markers(sources["completionist_extra.luau"], groups)
    # Unique nearby marker, corroborated by the recorded LC key and pickup.
    collectibles["meteorite"] = {"mk_zqvevgv2": "0x7f37a11f", "mk_wzvetxjq": "0x9285cc47", "mk_tvba5rx5": "0x4aef3f47"}
    collectibles["meteorite"]["mk_hvhj7def"] = "0xa31e6f88"
    collectibles["meteorite"]["mk_a7hq5gdm"] = "0x0243adf1"
    collectibles["meteorite"]["mk_fpz182pt"] = "0xa680766c"
    collectibles["meteorite"]["mk_mgef4dn9"] = "0x9f152003"
    collectibles["meteorite"]["mk_awh22vda"] = "0xcee94869"
    collectibles["meteorite"]["mk_x6hmxbvz"] = "0x0f7d4864"
    collectibles["meteorite"]["mk_jcxqvrzt"] = "0x5934dbd2"
    collectibles["meteorite"]["mk_c9593a9x"] = "0x4fdd72cd"
    collectibles["meteorite"]["mk_jt10h7gp"] = "0xf2fa0f5e"
    collectibles["meteorite"]["mk_dkfycqf6"] = "0x042133bf"
    collectibles["meteorite"]["mk_xb04b0rf"] = "0x603b6c32"
    collectibles["meteorite"]["mk_y2hrjjvm"] = "0x811b2cce"
    collectibles["meteorite"]["mk_tbe3stgp"] = "0x33e01129"
    collectibles["meteorite"]["mk_m2zhte1v"] = "0x5dc8e4fa"
    card_coordinate_overrides = {
        "mk_y65p383t": {"x": -40.271, "y": 3231.670, "z": 3.962},
        "mk_sfrqhf50": {"x": 1545.236, "y": 1601.165, "z": 5.741},
        "mk_y2qw3w4m": {"x": -6655.678, "y": 601.517, "z": 5.275},
        "mk_dh9pk0e5": {"x": -842.790, "y": -553.692, "z": 2.913},
        "mk_htxdjzxw": {"x": 1186.421, "y": -1506.851, "z": 4.252},
        "mk_s8g7qb89": {"x": -194.599, "y": -38.944, "z": 3.295},
        "mk_azhcg2cm": {"x": 2158.712, "y": -703.028, "z": 5.381},
        "mk_j9mjbcfh": {"x": -1164.751, "y": -202.527, "z": 6.019},
        "mk_dt6ejbds": {"x": -3254.186, "y": 4058.664, "z": 29.233},
        "mk_hxcef3b0": {"x": -2043.085, "y": 2843.536, "z": 21.308},
        "mk_bzw6f1t2": {"x": -773.143, "y": 409.651, "z": 27.714},
        "mk_rr8ch0a0": {"x": 150.715, "y": 3564.885, "z": 3.618},
        "mk_b6m6d1jf": {"x": 1605.712, "y": 387.718, "z": 4.704},
        "mk_px54rqs5": {"x": -1740.162, "y": -1877.927, "z": 4.971},
        "mk_dmmsjd0m": {"x": -6645.139, "y": -252.929, "z": 9.562},
        "mk_wv2qpx7d": {"x": -1372.805, "y": -2333.246, "z": 4.267},
        "mk_crdtxe0p": {"x": 1142.590, "y": 2313.065, "z": 5.077},
        "mk_j5rfae2d": {"x": -865.851, "y": 1584.022, "z": 5.152},
        "mk_gt6p9vrr": {"x": -1876.622, "y": 7023.221, "z": 54.145},
        "mk_a47jnea7": {"x": -591.398, "y": -731.248, "z": 14.628},
        "mk_zaa64xhv": {"x": -3278.718, "y": 6308.237, "z": 355.171},
        "mk_t3n72x67": {"x": -3282.377, "y": 6307.727, "z": 355.171},
        "mk_dsgvv9z4": {"x": -2657.120, "y": 463.486, "z": 4.031},
        "mk_zepd9y0y": {"x": -6841.032, "y": 3618.209, "z": 6.920},
        "mk_h5y8j0x1": {"x": -6190.302, "y": -618.353, "z": 6.396},
        "mk_s4h15qw6": {"x": -2206.299, "y": -2307.253, "z": 4.376},
    }
    meteorite_coordinates = {
        "mk_jcxqvrzt": {"x": -801.1, "y": -6361.5, "z": -48.2},
        "mk_c9593a9x": {"x": -5865.4, "y": -3755.9, "z": -9.0},
        "mk_jt10h7gp": {"x": -1290.8, "y": -6179.4, "z": -57.7},
        "mk_dkfycqf6": {"x": -8011.1, "y": 1888.3, "z": -11.1},
        "mk_xb04b0rf": {"x": -7988.4, "y": 1940.0, "z": -8.8},
        "mk_y2hrjjvm": {"x": -1471.3, "y": -5974.9, "z": -16.4},
        "mk_tbe3stgp": {"x": -1403.6, "y": -5671.4, "z": -31.1},
        "mk_m2zhte1v": {"x": -2425.5, "y": -7026.6, "z": -59.7},
        "mk_x6hmxbvz": {"x": -1103.4, "y": -5465.2, "z": -14.5},
        "mk_awh22vda": {"x": -776.4, "y": -6590.8, "z": -36.2},
        "mk_mgef4dn9": {"x": -3003.2, "y": -6283.6, "z": -6.2},
        "mk_fpz182pt": {"x": -947.1, "y": -6247.7, "z": -51.1},
        "mk_hvhj7def": {"x": -1003.8, "y": -5749.7, "z": -37.5},
        "mk_a7hq5gdm": {"x": -1526.2, "y": -7083.2, "z": -47.2},
    }
    collectibles["kenton-treasure"] = {**laxa_treasures(groups), **noche_treasures(groups), **sierra_treasures(groups), **other_wreck_treasures(groups)}
    return dict(build="1.0.2.1", cards=cards, styles=styles, variants=variants, links=links,
                weapon_discovery=models, weapon_names=names,
                collectibles=collectibles, coordinates={**LAXA_COORDINATES, **NOCHE_COORDINATES, **SIERRA_COORDINATES, **OTHER_WRECK_COORDINATES, **card_coordinate_overrides, **meteorite_coordinates, "mk_zqvevgv2": {"x": -7762.3, "y": -511.0, "z": -5.0}, "mk_wzvetxjq": {"x": -5745.7, "y": -2983.0, "z": -2.3}, "mk_tvba5rx5": {"x": -600.2, "y": -5465.1, "z": -9.5}})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--review-output", type=Path, help="Write unmatched marker statuses for local review")
    args = parser.parse_args()
    data = json.loads(args.data.read_text(encoding="utf-8-sig"))
    result = build(data, args.sources)
    if args.review_output:
        groups = {}
        for row in data["t"]:
            groups.setdefault(data["g"][row[1]][0], []).append(row)
        review = []
        extra_markers(pinned(args.sources / "completionist_extra.luau", DIGESTS["completionist_extra.luau"]), groups, review)
        args.review_output.write_text(json.dumps(review, indent=2), encoding="utf8")
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
