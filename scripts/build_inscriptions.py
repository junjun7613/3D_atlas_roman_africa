"""Build web/data/inscriptions.geojson: dated inscriptions that record building work or a dedication to a
god or an emperor, grouped by findspot, for the trip cards ("建築・奉献の碑文").

Input:
  raw/lire/LIRE_v3-0.parquet   LIRE v3.0 (Kaše, Heřmánková, Sobotková et al.), Zenodo 10.5281/zenodo.8431452 (CC BY 4.0).
                               Latin inscriptions from EDCS and EDH that have both a location and a date.

Selection (atlas area as in build_milestones.py):
  building     EDCS "tituli operum" or EDH "building/dedicatory inscription"
  god          EDCS "tituli sacri" or EDH "votive inscription"
  emperor      EDCS "Augusti/Augustae" together with an honorific, building or sacred class
  Milestones and epitaphs are left out. Only inscriptions dated to a span of at most MAX_SPAN years are kept,
  so that the trip can match them to its year (±15 years in the page).

Each inscription gets a short Japanese headline read automatically from the expanded text
(clean_text_interpretive_word): the gods named, the emperor (a name that fits the date: "Antoninus" is Pius,
Marcus, Caracalla or Elagabalus by the years), the buildings and whether they were built or restored, and who
paid. These are pattern readings, not translations; the page says so and shows the Latin.

Where the roman_atlas SPARQL endpoint has benefaction statements for the inscription (raw/himiko_benefactions.json,
from fetch_benefactions.py), they take precedence for the buildings, built or restored, and the funding, and add
gifts (money, banquets, shows, oil) and costs in sesterces. Gods and emperors stay text readings: the endpoint's
divinities are mostly the deified forebears of imperial filiation, and its emperor links do not say whether the
emperor is the dedicatee.

Run: uv run --with pandas --with pyarrow python scripts/build_inscriptions.py
"""
import json
import math
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
WEST, SOUTH, EAST, NORTH = 7.0, 29.5, 19.5, 37.7
MAX_SPAN = 25
CLUSTER_M = 1500
MERGE_M = 5000

COLS = ["EDCS-ID", "EDH-ID", "Longitude", "Latitude", "place", "status", "type_of_inscription_clean",
        "inscription", "clean_text_interpretive_word", "not_before", "not_after", "findspot_ancient_clean",
        "inscr_process"]

# Gods: pattern on the expanded text (any case form) → Japanese name. Order is the order shown.
GODS = [
    (r"\bIov(i|is|em)\b|\bIupp?iter\b|\bIuppiter\b", "ユッピテル"),
    (r"\bIunon(i|is|em)\b|\bIuno\b", "ユノ"),
    (r"\bMinerva(e|m)?\b", "ミネルウァ"),
    (r"\bSaturn(o|i|us|um)\b", "サトゥルヌス"),
    (r"\bCaelest(i|is)\b", "カエレスティス"),
    (r"\bMercuri(o|i|us|um)?\b", "メルクリウス"),
    (r"\bHercul(i|is|em)\b|\bHercules\b", "ヘルクレス"),
    (r"\bLiber(o|i)? Patr(i|is)\b|\bLiber Pater\b", "リベル・パテル"),
    (r"\bMart(i|is)\b|\bMars\b", "マルス"),
    (r"\bApollin(i|is)\b|\bApollo\b", "アポロ"),
    (r"\bAesculapi(o|i|us)\b", "アエスクラピウス"),
    (r"\bNeptun(o|i|us)\b", "ネプトゥヌス"),
    (r"\bVener(i|is)\b|\bVenus\b", "ウェヌス"),
    (r"\bCerer(i|is|ibus|es)\b|\bCeres\b", "ケレス"),
    (r"\bPluton(i|is)\b|\bPluto\b", "プルト"),
    (r"\bSilvan(o|i|us)\b", "シルウァヌス"),
    (r"\bDiana(e|m)?\b", "ディアナ"),
    (r"\bSol(i|is)? Invict(o|i|us)\b|\bMithra(e|s)?\b|\bdei Invicti\b", "ソル・インウィクトゥス"),
    (r"\bIsid(i|is)\b|\bSerap(i|is)\b", "イシス／セラピス"),
    (r"\bMatr(i|is) Magna(e)?\b|\bMatr(i|is) Deum\b", "大地母神（マグナ・マテル）"),
    (r"\bTellur(i|is)\b", "テッルス"),
    (r"\bNymph(is|ae|arum)\b", "ニンフ"),
    (r"\bBacac(i|is)\b|\bBacax\b", "バカクス（土地の神）"),
    (r"^\W*Dis Augustis\b", "アウグストゥスの神々"),
    (r"\bAntino(o|us|i)\b", "アンティノウス"),
    (r"\bFrugifer(o|i)\b", "フルギフェル"),
    (r"\bAesculap", "アエスクラピウス"),
    (r"\bVictoria(e|m)? (August|Parthic|Germanic|Britannic|Arabic|sacr|perpetu|aetern)|\bdea(e)? Victoria", "ウィクトリア"),
    (r"\bFortuna(e|m)? (August|Reduc|sacr|Redu)|\bdea(e)? Fortuna|^\W*Fortunae\b", "フォルトゥナ"),
    (r"\bConcordia(e|m)? (August|sacr|ordinis|perpetu)|^\W*Concordiae\b", "コンコルディア"),
    (r"\bPietat(i|is)\b", "ピエタス"),
    (r"\bGeni(o|i|us) (coloniae|municipii|civitatis|populi|loci|senatus|patriae|castrorum|legionis|pagi|curiae|Thugg|Uchi)", "（町・土地の）ゲニウス"),
    (r"\bDis Mauris\b|\bMaur(is|orum) (sacrum|Augustis)\b", "マウリの神々"),
    (r"\bNumin(i|e) (Augusti|Augustorum|domus)|\bNumini (eius|eorum)\b", "皇帝のヌーメン"),
    (r"\bDomus divinae\b|\bdomui divinae\b|\bdomus divina\b", "皇帝家"),
]

# Emperors: pattern, Japanese name, reign (first, last year). A name counts only when the reign overlaps
# the inscription's date, so a bare "Antoninus" is read by its years.
EMPERORS = [
    (r"\bAugust(o|i|us) [Dd]ivi (Iuli )?f|\bCaesar(i|e)? Augusto [Dd]ivi\b|\bCaesar(i|e)? [Dd]ivi filio Augusto", "アウグストゥス", -27, 14),
    (r"\bTiberi(o|us)? Caesar|\bCaesar(i|e)? Augusti filio Augusto", "ティベリウス", 14, 37),
    (r"\bTiberi(o|us)? Claudi(o|us)? Caesar|\bClaudi(o|us)? Caesar(i|e)? Augusto Germanico", "クラウディウス", 41, 54),
    (r"\bNeron(i|e|is)\b|\bNero\b", "ネロ", 54, 68),
    (r"\bVespasian", "ウェスパシアヌス", 69, 79),
    (r"\bTit(o|us|i) .{0,40}Vespasian|\bdivi Vespasiani f", "ティトゥス", 79, 81),
    (r"\bDomitian", "ドミティアヌス", 81, 96),
    (r"\bNerva(e)?\b", "ネルウァ", 96, 98),
    (r"\bTraian", "トラヤヌス", 98, 117),
    (r"\bHadrian", "ハドリアヌス", 117, 138),
    (r"\bAntonin", "アントニヌス・ピウス", 138, 161),
    (r"\bAntonin|\bMarc(o|us|i) Aureli", "マルクス・アウレリウス", 161, 180),
    (r"\bVer(o|us|i) Augusti?\b|\bLuci(o|us)? Aureli(o|us)? Ver", "ルキウス・ウェルス", 161, 169),
    (r"\bCommod", "コンモドゥス", 177, 192),
    (r"\bPertinac", "ペルティナクス", 193, 193),
    (r"\bSeptimi(o|us)? Sever|\bSever(o|us|i) Pi(o|us|i) Pertinac|\bSever(o|i|us) Augusti? .{0,60}Arabic", "セプティミウス・セウェルス", 193, 211),
    (r"\bAntonin", "カラカラ", 198, 217),
    (r"\bGeta(e)?\b", "ゲタ", 209, 211),
    (r"\bMacrin", "マクリヌス", 217, 218),
    (r"\bAntonin", "ヘリオガバルス", 218, 222),
    (r"\bSever(o|us|i) Alexandr|\bAlexandr(o|i|us) Pi(o|i|us)\b|\bSeveri Alexandri\b", "セウェルス・アレクサンデル", 222, 235),
    (r"\bMaximin", "マクシミヌス", 235, 238),
    (r"\bGordian", "ゴルディアヌス3世", 238, 244),
    (r"\bPhilipp(o|us|i|is|orum)\b", "フィリップス・アラブス", 244, 249),
    (r"\bDeci(o|us|i)\b|\bTraian(o|us|i) Deci", "デキウス", 249, 251),
    (r"\bGall(o|us|i) .{0,30}Volusian|\bTreboniano", "トレボニアヌス・ガッルス", 251, 253),
    (r"\bValerian", "ウァレリアヌス", 253, 260),
    (r"\bGallien", "ガッリエヌス", 253, 268),
    (r"\bClaudi(o|us|i)\b", "クラウディウス・ゴティクス", 268, 270),
    (r"\bAurelian", "アウレリアヌス", 270, 275),
    (r"\bTacit(o|us|i)\b", "タキトゥス", 275, 276),
    (r"\bProb(o|us|i)\b", "プロブス", 276, 282),
    (r"\bCar(o|us|i) .{0,10}(Aug|Pio|Invicto)|\bCarin", "カルス／カリヌス", 282, 285),
    (r"\bDiocletian", "ディオクレティアヌス", 284, 305),
    (r"\bMaximian", "マクシミアヌス", 286, 310),
    (r"\bConstanti(o|us|i) .{0,20}(nobilissimo|Caesar|Augusto)|\bValeri(o|us|i) Constanti", "コンスタンティウス1世", 293, 306),
    (r"\bGaleri", "ガレリウス", 293, 311),
    (r"\bMaxenti", "マクセンティウス", 306, 312),
    (r"\bConstantin", "コンスタンティヌス", 306, 337),
    (r"\bLicini", "リキニウス", 308, 324),
    (r"\bConstanti(o|us|i)\b", "コンスタンティウス2世", 337, 361),
    (r"\bConstant(i|e)\b|\bConstans\b", "コンスタンス", 337, 350),
    (r"\bIulian", "ユリアヌス", 360, 363),
    (r"\bValentinian", "ウァレンティニアヌス", 364, 392),
    (r"\bValent(i|e|is)\b|\bValens\b", "ウァレンス", 364, 378),
    (r"\bGratian", "グラティアヌス", 367, 383),
    (r"\bTheodosi", "テオドシウス", 379, 450),
    (r"\bArcadi", "アルカディウス", 383, 408),
    (r"\bHonori", "ホノリウス", 393, 423),
]
IMPERIAL = re.compile(r"\b(Imperator|Imperatori|Imperatoris|Imperatorum|Augusti|Augusto|Augustus|Augustorum|Augustis|Auggustis|Caesar|Caesari|Caesaris|d+omin(o|i|orum|is) n+ostr|divi|divo|principi)\b")

# Buildings and works (accusative or nominative in the text) → Japanese.
WORKS = [
    (r"\btempl(um|a|i|o|orum)\b|\baed(em|es|is|i)\b", "神殿"),
    (r"\bcapitoli", "カピトリウム（主神殿）"),
    (r"\bcell(am|ae|as)\b", "神殿の内陣"),
    (r"\barc(um|us|us)\b|\barcus\b", "記念門"),
    (r"\bportic(um|us|ibus)\b", "柱廊"),
    (r"\btherm(as|ae|arum)\b|\bbalne(um|i|as|ae)\b|\bbalineum\b", "浴場"),
    (r"\baqu(am|ae) (adduxit|perduxit|induxit)|\baquaeduct|\baqua(m)? .{0,30}(perduc|induc|addux)", "水道"),
    (r"\bnymphae|\bfont(em|is)\b|\blac(um|us)\b", "泉水堂"),
    (r"\bcistern", "貯水槽"),
    (r"\bfor(um|i)\b", "フォルム（広場）"),
    (r"\bbasilic(am|a|ae)\b", "バシリカ"),
    (r"\bcuri(am|a|ae)\b", "評議会堂"),
    (r"\bmacell", "市場"),
    (r"\btheatr(um|i|o)\b", "劇場"),
    (r"\bamphitheatr", "円形闘技場"),
    (r"\bcirc(um|i)\b", "競走場"),
    (r"\bscaen(am|ae)\b|\bproscaeni", "劇場の舞台"),
    (r"\bport(am|as|ae)\b", "門"),
    (r"\bmur(um|os|i|orum)\b|\bmoenia\b", "城壁"),
    (r"\bpont(em|is)\b", "橋"),
    (r"\bvi(am|as)\b", "道"),
    (r"\bcastr(a|um)\b|\bburg(um|us)\b|\bcenteneri", "砦"),
    (r"\bhorre(um|a)\b", "倉庫"),
    (r"\bschol(am|a)\b", "集会所（スコラ）"),
    (r"\bexedr", "エクセドラ"),
    (r"\bstatu(am|as)\b|\bsign(um|a)\b|\bsimulacr|\bimagin(em|es)\b", "像"),
    (r"\bar(am|ae)\b", "祭壇"),
    (r"\bpaganic", "パグスの集会所"),
    (r"\bmarket|\bmensa(m|s)? ponderari", "度量衡台"),
    (r"\bpavi?ment|\bstrav(it|erunt)\b|\bpolivit\b", "舗装"),
]
RESTORE = re.compile(r"\b(restitu|refec|reficiend|restaur|reparav|renovav|instaurav|in melius reformat|vetustate)", re.I)
BUILD = re.compile(r"\b(fecit|fecerunt|faciend|aedificav|exstrux|extrux|construx|constitu|posuit|posuerunt|perfec|adduxit|perduxit|ornav|excoluit|dedit|donav|dedicav)", re.I)

PAYERS = [
    (r"\bsua pecunia\b|\bde suo\b|\bsumptu suo\b|\bsua liberalitate\b", "自費で"),
    (r"\bpecunia publica\b|\bpublice\b", "公費で"),
    (r"\bdecreto decurionum\b|\bdecurionum decreto\b|\bordo\b", "町の評議会の議決で"),
    (r"\bres ?publica\b|\bcivitas\b|\bcolonia\b|\bmunicipium\b|\bpagus\b", "町が"),
    (r"\blegio(nis)? III Augusta|\blegio tertia Augusta|\bvexillati", "第3軍団アウグスタが"),
    (r"\bproconsul", "属州総督（プロコンスル）のもとで"),
    (r"\bcultores\b|\bcollegi", "信徒・組合が"),
]


def first(pats, text):
    return [ja for pat, ja in pats if re.search(pat, text)]


# Filiation names the emperor's forebears ("divi Hadriani filio divi Traiani Parthici nepoti",
# "Imperatoris Antonini Augusti filio"); they are not the emperor of the inscription.
FILIATION = re.compile(r"\b(divi|divae|Imperatoris( Caesaris)?)( [A-Z][a-z]+| Pii| Augusti){1,5} "
                       r"(filio|filius|filii|filiae|nepoti|nepos|nepotis|pronepoti|pronepos|abnepoti|abnepos|adnepoti|atnepoti|fratri|frater)\b")
# A dedication to an empress or princess: the text opens with her name in the dative and calls her Augusta,
# mother of the camp, or a Caesar's daughter.
EMPRESS = re.compile(r"^\W*(Divae )?([A-Z][a-z]+ae ){1,4}.{0,40}\b(Augustae|matri castrorum|Caesaris filiae|Augusti filiae|coniugi)\b|^\W*Divae [A-Z]")


def emperors(text, nb, na):
    text = FILIATION.sub(" ", text)
    if not IMPERIAL.search(text):
        return []
    out = []
    for pat, ja, a, b in EMPERORS:
        if a <= na + 1 and b >= nb - 1 and re.search(pat, text) and ja not in out:
            out.append(ja)
    # A bare "Antoninus" matched several reigns: keep the ones the date range fits best.
    ant = [j for j in out if j in ("アントニヌス・ピウス", "マルクス・アウレリウス", "カラカラ", "ヘリオガバルス")]
    if len(ant) > 1:
        reign = {ja: (a, b) for _, ja, a, b in EMPERORS}
        mid = (nb + na) / 2
        best = min(ant, key=lambda j: 0 if reign[j][0] <= mid <= reign[j][1] else min(abs(mid - reign[j][0]), abs(mid - reign[j][1])))
        out = [j for j in out if j not in ant or j == best]
    # Antoninus Pius was "Titus Aelius Hadrianus Antoninus": his own name, not Hadrian's.
    if "ハドリアヌス" in out and "アントニヌス・ピウス" in out and re.search(r"\bHadrian\w* Antonin", text):
        out.remove("ハドリアヌス")
    if "マルクス・アウレリウス" in out and "アントニヌス・ピウス" in out and nb >= 161:
        out.remove("アントニヌス・ピウス")
    return out[:3]


def unique(xs):
    seen = []
    for x in xs:
        if x not in seen:
            seen.append(x)
    return seen


def join(names):
    """Names that may contain ・ themselves: 「AとB」, 「A、BとC」."""
    return names[0] if len(names) == 1 else "、".join(names[:-1]) + "と" + names[-1]


# Benefaction statements from the roman_atlas SPARQL endpoint (raw/himiko_benefactions.json, fetched by
# fetch_benefactions.py; LLM-extracted, not reviewed). Object subtypes that are works → building names, those that
# are gifts of money, food or shows → "x" (gifts), funding types → payer labels.
BEN_WORK = {
    "structure.temple": "神殿", "structure.portico": "柱廊", "structure.arch": "記念門", "structure.bath": "浴場",
    "structure.wall": "城壁", "structure.basilica": "バシリカ", "structure.forum": "フォルム（広場）",
    "structure.theater": "劇場", "structure.civic": "公共建築", "structure.water": "水利施設",
    "infrastructure.water": "水利施設", "infrastructure.aqueduct": "水道", "infrastructure.road": "道",
    "infrastructure.bridge": "橋", "infrastructure.military": "砦", "structure.utility": "付属の建物",
    "structure.element": "建物の部分（柱・扉など）", "structure.domestic": "住宅", "structure.church": "教会",
    "monument.statue": "像", "monument.altar": "祭壇", "monument.decoration": "装飾", "monument.vessel": "器",
}
# In African inscriptions "gymnasium" is nearly always a free distribution of oil for the baths, not a building.
BEN_GIFT = {
    "distribution.money": "金銭の分配", "distribution.banquet": "宴会", "distribution.sportulae": "祝儀（スポルトゥラ）",
    "distribution.food": "食料の分配", "distribution.largesse": "施与", "structure.gymnasium": "油の配布（ギュムナシウム）",
    "spectacle.gladiatorial": "剣闘士の見世物", "spectacle.theatrical": "劇の上演", "offering.sacrifice": "供犠",
    "privilege.land": "土地の付与", "privilege.legal_status": "法的地位の付与",
}
BEN_GIFT_TYPE = {"games": "見世物", "feast": "宴会", "donation": "寄付"}
FUNDING = {"private": "自費で", "public": "公費で", "honorarium": "就任の寄付金（summa honoraria）で",
           "bequest": "遺贈で", "interest": "基金の利子で"}


def load_benefactions():
    path = ROOT / "raw" / "himiko_benefactions.json"
    if not path.exists():
        print("raw/himiko_benefactions.json not found: run scripts/fetch_benefactions.py (building only from LIRE)")
        return {}
    return json.loads(path.read_text())["benefactions"]


def from_benefactions(stmts):
    """Works, act, gifts, payers and costs read from an inscription's benefaction statements."""
    works, acts, gifts, funds, costs = [], set(), [], [], {}
    for s in stmts:
        subs = s["subs"]
        works += [BEN_WORK[x] for x in subs if x in BEN_WORK]
        gifts += [BEN_GIFT[x] for x in subs if x in BEN_GIFT]
        if not subs and s["bt"] in BEN_GIFT_TYPE:
            gifts.append(BEN_GIFT_TYPE[s["bt"]])
        if s["bt"] in ("construction", "repair"):
            acts.add("restore" if s["bt"] == "repair" else "build")
        if s["fund"] in FUNDING:
            funds.append(FUNDING[s["fund"]])
        if s["cost"] and s["unit"] == "sesterces":
            costs.setdefault(int(s["cost"]), s["costText"])
    return {"works": unique(works), "act": ("restore" if acts == {"restore"} else "build") if acts else None,
            "gifts": unique(gifts), "funds": unique(funds),
            "costs": [{"n": n, "t": t} for n, t in sorted(costs.items(), reverse=True)]}


def headline(text, kinds, nb, na, ben=None):
    t = re.sub(r"\s+", " ", text or "")
    gods = unique(first(GODS, t))
    emps = emperors(t, nb, na)
    works = unique(first(WORKS, t)) if "build" in kinds or re.search(r"\b(templum|aedem|arcum|porticum|thermas)\b", t) else []
    if gods and "像" in works and len(works) == 1 and not re.search(r"\bstatu", t):
        works = []  # "signum" alone with a god is usually the god's image, kept only when it says statua
    payers = unique(first(PAYERS, t))
    if "自費で" in payers and "公費で" in payers:
        payers.remove("公費で")
    act = "restore" if RESTORE.search(t) else "build" if BUILD.search(t) else "record"
    # The endpoint's benefactions take precedence for works, act and funding; the text readings fill in where
    # it has none. src lists the fields that come from it, for the page to say so.
    b = from_benefactions(ben) if ben else None
    src = []
    if b:
        if b["works"]:
            works = b["works"]; src.append("w")
        if b["act"]:
            act = b["act"]; src.append("w")
        if b["funds"]:
            payers = b["funds"] + [p for p in payers if p not in ("自費で", "公費で")]; src.append("by")
        if b["gifts"]:
            src.append("x")
        if b["costs"]:
            src.append("cost")
    parts = []
    # The same readings, kept as fields for the counts in the page: g gods; e emperors with er their relation
    # ("to" dedicated to, "salus" for their welfare, "empress" to a woman of the house, "era" only dated by);
    # w buildings with wa "build", "restore" or "record" (named without a verb); wa alone for an unnamed work.
    info = {}
    if gods:
        info["g"] = gods
    pro_salute = re.search(r"\bpro salute\b", t, re.I)
    if gods:
        parts.append(join(gods[:3]) + "に奉献")
    empress = EMPRESS.search(t) and not pro_salute
    if empress:
        parts.append("皇帝家の女性に奉献" + (f"（皇帝{join(emps)}の時代）" if emps else ""))
        info.update(er="empress", e=emps)
    elif emps:
        names = join(emps)
        if pro_salute:
            parts.append(f"皇帝{names}の安寧のため")
            info.update(er="salus", e=emps)
        elif re.match(r"^\W*(Imperatori|Imperatoribus|Caesari|domino nostro|dominis nostris|divo|Augustae|Iuliae Domnae)", t) or ("emperor" in kinds and not gods and not works):
            parts.append(f"皇帝{names}に奉献")
            info.update(er="to", e=emps)
        else:
            parts.append(f"皇帝{names}の時代")
            info.update(er="era", e=emps)
    elif "emperor" in kinds and not gods and not empress:
        parts.append("皇帝に奉献" if not pro_salute else "皇帝の安寧のため")
        info.update(er="salus" if pro_salute else "to", e=[])
    if works:
        parts.append("・".join(works[:3]) + {"restore": "を修復", "build": "を建設", "record": "の記録"}[act])
        info.update(w=works, wa=act)
    elif "build" in kinds or (b and b["act"]):
        parts.append("建物の修復" if act == "restore" else "建築の記録")
        info.update(w=[], wa=act)
    if b and b["gifts"]:
        parts.append("・".join(b["gifts"][:3]))
        info["x"] = b["gifts"]
    if b and b["costs"]:
        info["cost"] = b["costs"]
    if src:
        info["src"] = unique(src)
    if not parts:
        parts.append("神への奉献" if "god" in kinds else "奉献")
    return " · ".join(parts), payers[:2], info


def select():
    """The LIRE inscriptions of the layer, with boolean columns build, god, emp (also used by fetch_benefactions.py)."""
    df = pd.read_parquet(ROOT / "raw" / "lire" / "LIRE_v3-0.parquet", columns=COLS)
    df = df[df.Longitude.between(WEST, EAST) & df.Latitude.between(SOUTH, NORTH)]
    df = df[~((df.Longitude > 11.3) & (df.Latitude > 35.4))]  # Sicily, Malta, Pantelleria (as in build_data.py)
    st, ty = df.status.fillna(""), df.type_of_inscription_clean.fillna("")
    build = st.str.contains("tituli operum") | ty.eq("building/dedicatory inscription")
    god = st.str.contains("tituli sacri") | ty.eq("votive inscription")
    emp = st.str.contains("Augusti/Augustae") & (st.str.contains("tituli honorarii") | ty.eq("honorific inscription") | build | god)
    keep = (build | god | emp) & ~st.str.contains("miliaria|sepulcrales") & ~ty.str.contains("mile|epitaph")
    keep &= df.not_before.notna() & df.not_after.notna() & ((df.not_after - df.not_before) <= MAX_SPAN)
    # The ostraca of the fort at Bu Njem (Gholaia), daily reports of AD 253–259, are classed by EDCS as
    # "tituli operum"; they are not building inscriptions.
    keep &= ~(df.place.fillna("").str.contains("Bu Njem") & (df.not_before >= 253) & (df.not_after <= 260)
              & ~st.str.contains("Augusti"))
    # Placeholder coordinates on whole or half degrees (e.g. Gemellae at 8.5, 34.5) are not findspots.
    keep &= ~(((df.Longitude * 2) % 1 == 0) & ((df.Latitude * 2) % 1 == 0))
    # Stamps and maker's marks (tile stamps "opus doliare", amphora labels, quarry marks of Simitthus
    # "numero … officina"): EDCS often also classes them as tituli operum, but they record no building.
    keep &= ~(st.str.contains("tituli fabricationis") | df.inscr_process.fillna("").str.contains("sigilla impressa")
              | df.clean_text_interpretive_word.fillna("").str.contains(r"\b[Nn]umero\b.{0,40}\bofficina\b"))
    # Texts with too few legible letters to say anything.
    keep &= df.clean_text_interpretive_word.fillna("").str.count(r"[A-Za-z]") >= 25
    return df.assign(build=build, god=god, emp=emp)[keep]


def main():
    df = select()
    ben = load_benefactions()

    # Findspots within CLUSTER_M of each other (one town recorded at slightly different points, e.g. Thugga)
    # become one feature, placed at the findspot with most inscriptions.
    df = df.assign(lon4=df.Longitude.round(4), lat4=df.Latitude.round(4))
    spots = df.groupby(["lon4", "lat4"]).size().sort_values(ascending=False)
    centres, member = [], {}
    for (lon, lat), _ in spots.items():
        kx = 111320 * math.cos(math.radians(lat))
        c = next((i for i, (x, y) in enumerate(centres) if math.hypot((lon - x) * kx, (lat - y) * 110950) <= CLUSTER_M), None)
        if c is None:
            c = len(centres); centres.append((lon, lat))
        member[(lon, lat)] = c
    df["spot"] = [member[k] for k in zip(df.lon4, df.lat4)]

    feats = []
    for c, g in df.groupby("spot"):
        lon, lat = centres[c]
        items = []
        for _, r in g.sort_values(["not_before", "not_after"]).iterrows():
            kinds = [k for k, on in (("build", r.build), ("god", r.god), ("emperor", r.emp)) if on]
            nb, na = int(r.not_before), int(r.not_after)
            head, payers, info = headline(r.clean_text_interpretive_word, kinds, nb, na, ben.get(r["EDCS-ID"]))
            items.append({"edcs": r["EDCS-ID"] or None, "edh": r["EDH-ID"] or None, "nb": nb, "na": na,
                          "kinds": kinds, "head": head, "by": payers, **info,
                          "text": (r.inscription or "").strip()})
        places = g.place.dropna().value_counts().index.tolist()
        ancient = [p for p in g.findspot_ancient_clean.dropna().value_counts().index if p and p != "NULL"]
        # LIRE's place lists modern names first and the ancient name last ("Dougga / Thugga").
        label = ancient[0] if ancient else places[0].split(" / ")[-1] if places else ""
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
                      "properties": {"n": len(items), "label": label, "names": places[0].split(" / ") if places else [],
                                     "placeFull": places[0] if places else "",
                                     "ancientKnown": bool(ancient),
                                     "place": " / ".join(places[0].split(" / ")[:3]) if places else "",
                                     "items": items}})
    feats.sort(key=lambda f: -f["properties"]["n"])

    def metres(f, g):
        (lon, lat), (x, y) = f["geometry"]["coordinates"], g["geometry"]["coordinates"]
        return math.hypot((lon - x) * 111320 * math.cos(math.radians(lat)), (lat - y) * 110950)

    # Conflicting coordinates for one site: a findspot named after a Pleiades place but more than 10 km from it,
    # while another findspot with the same LIRE place lies within 3 km of the place (Uchi Maius: 14 stones
    # 23 km south-west of the site, 12 at it). The far one joins the near one. Stones LIRE places at one town
    # and locates at another (e.g. found at Carthage) have different place names and are left alone.
    pleiades = {}
    for f in json.loads((ROOT / "web" / "data" / "places.geojson").read_text())["features"]:
        pleiades.setdefault(f["properties"]["title"], []).append({"geometry": f["geometry"]})
    gone = set()
    for f in feats:
        p = f["properties"]
        for pt in pleiades.get(p["label"], []) if p["ancientKnown"] else []:
            if metres(f, pt) <= 10000:
                continue
            g = next((g for g in feats if g is not f and id(g) not in gone and g["properties"]["placeFull"] == p["placeFull"]
                      and metres(g, pt) <= 3000), None)
            if g:
                print(f"  {p['label']}: {p['n']} at {f['geometry']['coordinates']} joined to {g['geometry']['coordinates']}")
                items = g["properties"]["items"] + p["items"]
                items.sort(key=lambda i: (i["nb"], i["na"]))
                g["properties"].update(items=items, n=len(items), ancientKnown=True, label=p["label"])
                gone.add(id(f))
                break
    feats = sorted((f for f in feats if id(f) not in gone), key=lambda f: -f["properties"]["n"])
    # Without an ancient name, the label is the last of LIRE's place names, which can be an alias of the
    # neighbouring town ("Al-Khums / … / Lepcis Magna / Neapolis"): prefer one that labels a findspot within 10 km.
    for f in feats:
        p = f["properties"]
        if not p["ancientKnown"]:
            near = {g["properties"]["label"] for g in feats if g is not f and g["properties"]["ancientKnown"] and metres(f, g) <= 10000}
            p["label"] = next((nm for nm in p["names"] if nm in near), p["label"])
    # A label already used by a larger findspot more than 10 km away (e.g. one stone near Utica that LIRE
    # assigns to Simitthus, an inland town) gives way to the modern place name.
    for k, f in enumerate(feats):
        p = f["properties"]
        if any(g["properties"]["label"] == p["label"] and metres(f, g) > 10000 for g in feats[:k]) and p["names"]:
            p["label"] = p["names"][0]
    for f in feats:
        del f["properties"]["names"], f["properties"]["ancientKnown"], f["properties"]["placeFull"]
    # Findspots of one town under the same name within MERGE_M (e.g. Thugga, Lepcis Magna, the fort at Gholaia)
    # become one, at the larger: otherwise a trip passing the town shows two cards for it one after the other.
    kept = []
    for f in feats:
        g = next((g for g in kept if g["properties"]["label"] == f["properties"]["label"] and metres(f, g) <= MERGE_M), None)
        if g is None:
            kept.append(f)
            continue
        items = g["properties"]["items"] + f["properties"]["items"]
        items.sort(key=lambda i: (i["nb"], i["na"]))
        g["properties"].update(items=items, n=len(items))
    feats = sorted(kept, key=lambda f: -f["properties"]["n"])
    out = {"type": "FeatureCollection",
           "source": "LIRE v3.0 (CC BY 4.0), doi:10.5281/zenodo.8431452; texts from EDCS / EDH; benefactions from "
                     "https://roman-atlas.vercel.app/sparql (himiko_epigraphy, LLM-extracted, not reviewed)",
           "maxSpan": MAX_SPAN, "features": feats}
    (ROOT / "web" / "data" / "inscriptions.geojson").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    items = [i for f in feats for i in f["properties"]["items"]]
    print(f"inscriptions: {len(items)} at {len(feats)} findspots; "
          + ", ".join(f"{k} {sum(k in i['kinds'] for i in items)}" for k in ("build", "god", "emperor"))
          + f"; with endpoint benefactions {sum(1 for i in items if i.get('src'))}")


if __name__ == "__main__":
    main()
