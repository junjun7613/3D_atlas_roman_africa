"""Build web/data/sites/<site>.json: the city detail maps (web/site.html).

For each site, a curated list of buildings (SITES below): name, kind, date and a short description written from
the cited sources, an outline from OpenStreetMap where one is mapped, else the Wikidata point. The OSM ruins of
Uthina carry no names: an outline is given to a building when its Wikidata coordinates fall inside it (or
within OSM_MATCH_M of its centre), and the rest are shown as unidentified remains.

Inscriptions: LIRE v3.0 (dated inscriptions from EDCS/EDH) of the site, put on a building where the EDH findspot
names it (BUILDING["findspot"], a regex on findspot_clean), else listed for the city. Finds: Wikidata items whose
place of discovery (P189) is the site or a building, put on a building where a cited source says where in the
city they were found (BUILDING["finds"]).

Inputs: raw/sites/<site>/osm.json and wikidata.json (scripts/fetch_sites.py), raw/lire/LIRE_v3-0.parquet.
Run: uv run --with pandas --with pyarrow python scripts/build_sites.py
"""
import json
import math
import re
import struct
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OSM_MATCH_M = 40

FR_WIKI = "fr.wikipedia « Oudna » (2025)"
FRW = lambda t: f"fr.wikipedia « {t} » (2026)"
EN_WIKI = "en.wikipedia “Uthina”"

SITES = {
    "thugga": {
        "pleiades": "315223",
        "title": "Thugga",
        "title_ja": "トゥッガ（ドゥッガ）",
        "center": [9.2188, 36.4232], "zoom": 15.6,
        "box": [36.4150, 9.2080, 36.4300, 9.2290],
        "radius_km": 1.0,
        "wikidata": ["Q32378"],
        "lire_place": "Thugga",
        "osm_match": False,
        "osm_skip": ["way/204663468", "way/204663411", "way/204663413", "way/96369500", "way/204663407", "way/204663477", "way/204663434"],
        # "from": the year a building is shown from in look mode (its date above, a reign's first year, a century's
        # first quarter); buildings without stand with the Roman town.
        # Camps 1995's plan after Poinssot, read off in scripts/data/thugga_plan.json and fitted to OSM (plan_fit)
        "plan": "thugga_plan.json",
        # the Thugga Survey's sites round the town (web/data/thugga_survey.geojson, scripts/build_thugga_survey.py)
        "survey": {"file": "thugga_survey.geojson", "near_m": 1500,
                   "cite": "Rus Africum – Thugga Survey（トレント大学・チュニジア国立遺産研究所、監修 M. de Vos Raaijmakers・R. Attoui）, https://rusafricum.org/en/thuggasurvey/, CC BY-SA 4.0"},
        "plan_cite": "Plan de Dougga à l'époque romaine, d'après Cl. Poinssot (G. Camps, « Dougga », Encyclopédie berbère 16, 1995, doi:10.4000/encyclopedieberbere.2210)",
        "intro": ("テブルスク（チュニジア北西部、ベジャ県）の近く、ハレド川の平野を見下ろす台地の斜面の町。ヌミディア名 TBGG で、前6世紀にさかのぼるとされ、"
                  "ユネスコは「おそらく」ヌミディア王国の最初の都としている。前2世紀のアタバンの霊廟や、マシニッサの聖域が残る。"
                  "205年にセプティミウス・セウェルスのもとで自治市（ムニキピウム）、"
                  "261年にガリエヌスのもとで植民市になった。人口は多くて5,000人ほど。フォルムのまわりに神殿が集まり、劇場（3,500席）・浴場・貯水槽・凱旋門が残る。"
                  "ビザンツ時代にフォルムの上に小さな砦が築かれた。保存の良さから1997年に世界遺産（75ha）。"),
        "intro_src": [FRW("Dougga"), "G. Camps « Dougga », Encyclopédie berbère 16 (1995)"],
        "buildings": [
            {"id": "capitol", "from": 166, "name": "カピトリウム", "la": "Capitolium", "kind": "temple", "plan_no": "7",
             "wikidata": "Q11680511", "osm": "way/96369465", "date": "166–167年ごろ",
             "desc": "ユピテル・ユノ・ミネルウァのカピトリウムの三神の神殿。マルクス・アウレリウスとルキウス・ウェルスの安泰を祈る奉献があり、166–167年ごろに完成したとみられる。",
             "src": [FRW("Dougga")]},
            {"id": "forum", "name": "フォルム（広場）", "la": "Forum", "kind": "public", "plan_no": "8",
             "wikidata": "Q555365", "osm": "way/96369446",
             "desc": ("924m²の小さな広場で、保存の状態はまちまち。ビザンツ時代の砦がその多くを壊した。"
                      "カピトリウムの裏にマシニッサの聖域がある。"),
             "src": [FRW("Dougga"), "Camps 1995"]},
            {"id": "rose", "name": "風配図の広場", "la": "Place de la Rose des vents", "kind": "public", "plan_no": "4",
             "wikidata": "Q42608381",
             "desc": "舗石に風の向きの名が刻まれていることからの名。メルクリウスの神殿に面し、トガを着た人の像がある。",
             "src": [FRW("Dougga")]},
            {"id": "mercury", "name": "メルクリウスの神殿", "kind": "temple", "plan_no": "5",
             "wikidata": "Q35322666", "osm": "way/204663427",
             "desc": "テッルスにも捧げられた、三つの神室をもつ神殿。1904–1908年に発掘・補強された。",
             "src": [FRW("Dougga")]},
            {"id": "macellum", "from": 50, "name": "市場（マケッルム）", "la": "Macellum", "kind": "public", "plan_no": "6",
             "wikidata": "Q33994128", "osm": "way/204663422", "date": "1世紀半ば",
             "desc": "35.5×28m の柱廊に囲まれた市場。1世紀半ばのもので、1918–1919年に発掘された。ビザンツの砦のために大部分が壊された。",
             "src": [FRW("Dougga")]},
            {"id": "tellus", "name": "テッルスの神殿", "kind": "temple", "plan_no": "12",
             "wikidata": "Q35322622", "osm": "way/204663430",
             "desc": "OpenStreetMap・Wikidata の名前による神殿（fr.wikipedia の記事には単独の項目がない）。",
             "src": ["OpenStreetMap", "Wikidata"]},
            {"id": "lacheb", "from": 164, "name": "ダル・ラシェブ", "la": "Dar Lacheb", "kind": "temple", "plan_no": "11",
             "wikidata": "Q11916611", "osm": "way/96369429", "date": "164–166年",
             "desc": "カピトリウムと同じ頃（164–166年）の、50mほど離れた建物。何の建物かははっきりせず、アスクレピオスの聖域とする説と神殿とする説（プワンソ）がある。",
             "src": [FRW("Dougga")]},
            {"id": "piete", "from": 117, "name": "アウグストゥスの敬虔の神殿", "la": "Pietas Augusta", "kind": "temple",
             "wikidata": "Q33996482", "osm": "way/204663423", "date": "ハドリアヌス帝の時代",
             "desc": "ハドリアヌス帝の時代に、カイウス・ポンペイウス・ナハニウスの寄進で建てられた。1631年にトマ・ダルコスが同定した。",
             "src": [FRW("Dougga")]},
            {"id": "caelestis", "from": 222, "name": "ユノ・カエレスティスの神殿", "la": "Templum Caelestis", "kind": "temple", "plan_no": "10",
             "wikidata": "Q5397577", "osm": "way/96369380", "date": "222–235年",
             "desc": ("セウェルス・アレクサンデル帝の時代（222–235年）に、クィントゥス・ガビニウス・ルフス・フェリクスが費用を出して建てた（銀像2体とあわせて3万5千セステルティウス）。"
                      "図では半円形の囲いの中に立つ。神室は失われている。"),
             "src": [FRW("Dougga"), "Camps 1995"], "findspot": r"Caelestis"},
            {"id": "saturn", "from": 195, "name": "サトゥルヌスの神殿", "kind": "temple", "plan_no": "26",
             "wikidata": "Q11951246", "osm": "way/96369519", "date": "セプティミウス・セウェルス帝の時代",
             "desc": ("町の北東の端、崖の上の神殿。ルキウス・オクタウィウス・ウィクトル・ロスキアヌスの遺贈（少なくとも15万セステルティウス）で建てられ、"
                      "より古いバアル・ハモンの聖域の上にある。"),
             "src": [FRW("Dougga"), "Camps 1995"]},
            {"id": "minerva", "from": 90, "name": "ミネルウァの神殿（I・II）", "kind": "temple", "plan_no": "32",
             "wikidata": "Q9085741", "osm": ["way/96369463", "way/204663428"],
             "desc": "1世紀末の第1の神殿（町の保護者の寄進）と、アントニヌス・ピウス帝の時代に女神官ユリア・パウラ・ラエナティアナが建てた第2の神殿。アイン・ミゼブの貯水槽の近く。",
             "src": [FRW("Dougga"), "Camps 1995"]},
            {"id": "pluto", "name": "プルトンの神殿（とされる）", "kind": "temple", "plan_no": "23",
             "wikidata": "Q9085753", "osm": "way/96369434",
             "desc": "セプティミウス・セウェルスの凱旋門の近く。中庭で見つかった胸像1体によるだけで、帰属は「とても不確か」とされる。",
             "src": [FRW("Dougga")]},
            {"id": "neptune", "name": "ネプトゥヌスの神殿と地下室", "kind": "temple", "plan_no": "27",
             "osm": "way/204663429",
             "desc": "OpenStreetMap の名前による（fr.wikipedia の記事にはネプトゥヌスの神殿の項目がない）。",
             "src": ["OpenStreetMap"]},
            {"id": "victoires", "from": 214, "name": "カラカッラの勝利の神殿", "kind": "temple",
             "osm": "way/204663431", "date": "214年",
             "desc": "214年、カラカッラとユリア・ドムナの安泰のために、ガビニア・ヘルミオナの遺言による10万セステルティウスで建てられた。4世紀末に教会に変えられた。",
             "src": [FRW("Dougga")]},
            {"id": "liber", "name": "リベル・パテルの神殿", "kind": "temple",
             "osm": "relation/2746913",
             "desc": "リベル・パテルの神殿。付属の「講堂」は入信者の儀礼の場だったとされる（OSM の名はフルギフェルとリベル・パテルの神殿）。",
             "src": [FRW("Dougga"), "OpenStreetMap"]},
            {"id": "concorde", "name": "コンコルディアの神殿", "kind": "temple",
             "osm": "way/204663424",
             "desc": "OpenStreetMap の名前による。", "src": ["OpenStreetMap"]},
            {"id": "fortune", "name": "フォルトゥナの神殿", "kind": "temple",
             "osm": "way/204663425",
             "desc": "OpenStreetMap の名前による。", "src": ["OpenStreetMap"]},
            {"id": "theatre", "from": 168, "name": "劇場", "la": "Theatrum", "kind": "spectacle", "plan_no": "2",
             "wikidata": "Q2291068", "osm": "way/96369578", "date": "168–169年",
             "desc": "168年か169年に、プブリウス・マルキウス・クアドラトゥスが建てた。3,500席。",
             "src": [FRW("Dougga"), "Camps 1995"]},
            {"id": "licinian", "from": 200, "name": "リキニウス浴場（アントニヌス浴場）", "kind": "baths", "plan_no": "15",
             "wikidata": "Q9086160", "osm": "way/204663410", "date": "3世紀",
             "desc": "3世紀の大浴場。長くガリエヌス帝の時代のリキニウス浴場と呼ばれてきたが、カラカッラの時代とする説もある。",
             "src": [FRW("Dougga")]},
            {"id": "cyclops", "from": 200, "name": "キュクロプスの浴場", "kind": "baths", "plan_no": "19",
             "wikidata": "Q3625044", "osm": "way/96369393", "date": "3世紀",
             "desc": "床のキュクロプスのモザイク（バルド博物館）から3世紀のものとされる。",
             "src": [FRW("Dougga")], "finds": {"Q90490705": "床（キュクロプスのモザイク）"}},
            {"id": "aindoura", "from": 180, "name": "アイン・ドゥーラの浴場", "kind": "baths", "plan_no": "39",
             "wikidata": "Q9086155", "osm": ["way/96369554", "way/1083793327"], "date": "2世紀末〜3世紀初め",
             "desc": "モザイクの様式から2世紀末か3世紀初めのもので、4世紀にモザイクが改修された。",
             "src": [FRW("Dougga")]},
            {"id": "mizeb", "name": "アイン・ミゼブの貯水槽", "kind": "water", "plan_no": "33",
             "wikidata": "Q33996682", "osm": "way/96369481",
             "desc": "8つのヴォールトの貯水室、約9,000m³。ミネルウァの神殿の近く。",
             "src": [FRW("Dougga"), "Camps 1995"]},
            {"id": "hammam", "from": 180, "name": "アイン・エル・ハンマームの貯水槽", "kind": "water", "plan_no": "35",
             "wikidata": "Q33996717", "osm": "way/96369553",
             "desc": "6つの貯水槽、約6,000m³。コンモドゥス帝の時代の水道で水を引き、4世紀の第4四半期に修復された。カエレスティスの神殿の近く。",
             "src": [FRW("Dougga"), "Camps 1995"]},
            {"id": "doura-cisterns", "name": "アイン・ドゥーラの貯水槽", "kind": "water",
             "wikidata": "Q35322549", "osm": "way/96369540",
             "desc": "アイン・ドゥーラの浴場の上の貯水槽（Wikidata・OSM）。", "src": ["Wikidata", "OpenStreetMap"]},
            {"id": "arch-sept", "from": 205, "name": "セプティミウス・セウェルスの凱旋門", "kind": "public", "plan_no": "22",
             "wikidata": "Q2091585", "osm": "way/96369415", "date": "205年",
             "desc": "町が自治市になった205年に建てられた。傷みが激しい。町の南東、リビア・ポエニの霊廟の近く。",
             "src": [FRW("Dougga"), "Camps 1995"]},
            {"id": "arch-alex", "from": 222, "name": "セウェルス・アレクサンデルの凱旋門", "kind": "public", "plan_no": "36",
             "wikidata": "Q2024734", "osm": "way/204663408", "date": "222–235年",
             "desc": "幅4mのアーチ。",
             "src": [FRW("Dougga"), "Camps 1995"]},
            {"id": "mausoleum", "from": -200, "name": "アタバンの霊廟（リビア・ポエニの霊廟）", "kind": "necropolis",
             "wikidata": "Q1146714", "osm": "way/96369459", "date": "前2世紀",
             "desc": ("高さ約21mの霊廟。イエプマタトとパルの子アタバンに捧げられたとされる。"
                      "1842年に壊され、1908–1910年にルイ・プワンソが組み直した。二言語の碑文は大英博物館にある。"),
             "src": [FRW("Dougga"), "Camps 1995"], "finds": {"Q17014680": "二言語の碑文"}},
            {"id": "victoria", "from": 380, "name": "ウィクトリアの教会", "kind": "church", "plan_no": "28",
             "wikidata": "Q33996528", "osm": "way/96369470", "date": "4世紀末〜5世紀初め",
             "desc": "異教の墓地の中の小さな殉教者の教会。",
             "src": [FRW("Dougga"), "Camps 1995"]},
            {"id": "circus", "from": 225, "name": "戦車競技場（キルクス）", "la": "Circus", "kind": "spectacle",
             "wikidata": "Q42609133", "osm": "way/204663414", "date": "225年",
             "desc": "214年にガビニウス家が土地を寄進し、225年に造営官の費用で造られた。長さ393m、中央分離帯190m。北の丘の上（Wikidata）。",
             "src": [FRW("Dougga")]},
            {"id": "trifolium", "name": "トリフォリウムの家", "kind": "house", "plan_no": "18",
             "wikidata": "Q9090018", "osm": "way/204663418",
             "desc": "これまでに発掘された中で最大の個人の邸宅。三葉形の部屋はおそらく食堂（トリクリニウム）。",
             "src": [FRW("Dougga")]},
            {"id": "ulysses", "name": "ディオニュソスとユリシーズの家", "kind": "house",
             "osm": "way/204663416",
             "desc": "ユリシーズとセイレーンのモザイク（260–268年ごろ、バルド博物館）が出た家。fr.wikipedia では「ユリシーズと海賊の家」と呼ばれ、同じ列柱の中庭から「ネプトゥヌスと海賊」のモザイクも出た。",
             "src": [FRW("Dougga")], "finds": {"Q52525018": "列柱の中庭"}},
            {"id": "omnia", "name": "「オムニア・ティビ・フェリキア」の家", "kind": "house",
             "osm": "way/204663415",
             "desc": "家の名は「すべてがあなたに幸いあれ」の銘のモザイクのメダリオン（バルド博物館）による（fr.wikipedia はメダリオンの出土場所を記していない）。",
             "src": [FRW("Dougga"), "OpenStreetMap"]},
            {"id": "venus", "name": "ウェヌスの家", "kind": "house", "osm": "way/204663419",
             "desc": "「ウェヌスの家」と呼ばれる家で、モザイクの床がその場に残る。", "src": [FRW("Dougga")]},
            {"id": "seasons", "name": "四季の家", "kind": "house", "plan_no": "24",
             "wikidata": "Q34825998", "osm": "way/204663420",
             "desc": "セプティミウス・セウェルスの凱旋門の北西の家と、その隣の聖域（Wikidata）。", "src": ["Wikidata", "OpenStreetMap"]},
            {"id": "gorgon", "name": "ゴルゴンの家", "kind": "house", "osm": "way/204663417",
             "desc": "OpenStreetMap の名前による。", "src": ["OpenStreetMap"]},
            {"id": "latrines", "name": "公衆便所", "kind": "public", "osm": "way/204663421",
             "desc": "OpenStreetMap の名前による（キュクロプスの浴場の近く）。", "src": ["OpenStreetMap"]},
            # read off Poinssot's plan (Camps 1995), fitted to OSM: scripts/data/thugga_plan.json
            {"id": "enceinte", "name": "後期の市壁", "kind": "defense", "plan_no": "17・29", "plan_geom": "wall",
             "desc": ("フォルムの北西の角から北へ登り、北の崖に沿って東へ回り、サトゥルヌスの神殿の脇から劇場へ下る市壁（図の17、塔29）。"
                      "Camps によれば一部でヌミディアの城壁の線をなぞる。fr.wikipedia では、"
                      "かつて「ヌミディアの城壁」とされたものも後期古代の防備とみなされている。"),
             "src": ["Camps 1995", FRW("Dougga"), "プワンソの図（Camps 1995）からの書き起こし"]},
            {"id": "quarters", "name": "斜線の区域（住宅地区など）", "kind": "quarter", "plan_geom": "quarters",
             "desc": ("プワンソの図で斜線を引かれた区域。フォルムとリキニウス浴場の間、劇場の西、四季の家、アイン・ドゥーラなど。"
                      "図に凡例がないため、何を表すかは推定（発掘された住宅地区などとみられる）。斜線の密度と向きから自動で抜き出した範囲。"),
             "src": ["プワンソの図（Camps 1995）からの書き起こし"]},
        ],
        "unlocated": [],
    },

    "uthina": {
        "pleiades": "315247",
        "title": "Uthina",
        "title_ja": "ウティナ（オウドナ）",
        "center": [10.1735, 36.6060], "zoom": 16.2,
        "box": [36.598, 10.162, 36.613, 10.182],   # south, west, north, east (Overpass)
        "radius_km": 1.2,
        "wikidata": ["Q269424"],
        "lire_place": "Uthina",
        "intro": ("チュニスの南約30km、ミリアーヌ川の左岸の丘の上に広がるローマ都市。"
                  "アウグストゥスの時代に第13軍団ゲミナの退役兵の植民市（Colonia Iulia Pietas Tertiadecimanorum Uthina）となり、"
                  "アントニヌス朝・セウェルス朝に最盛期を迎えた。238年、ゴルディアヌス1世の反乱の後にカペリアヌスの兵に荒らされた。"
                  "19世紀末に一部が発掘され（ラベリイ家の邸宅のモザイクなど）、1993年に発掘が再開、1999年から遺跡公園として公開されている。"),
        "intro_src": [FR_WIKI, EN_WIKI],
        "buildings": [
            {"id": "capitolium", "name": "カピトリウム", "la": "Capitolium", "kind": "temple",
             "wikidata": "Q42600815",
             "desc": ("ユピテル・ユノ・ミネルウァを祀る3つの神殿からなる。中央のユピテルの神殿は43×27mで、町を見下ろす非常に高い基壇の上に建ち、"
                      "途中に踊り場のある2段の大階段で上る。各段の下には大きなヴォールト天井の部屋がある。ローマ領アフリカで最大級の神殿の一つ。"
                      "神殿そのものは残らず、中央神殿の正面の柱が残り、コリント式の柱頭が一つ元の位置に戻されている。"),
             "src": [FR_WIKI], "findspot": r"Kapitol",
             # 3D model after Golvin's drawings (web/monument.html): scripts/blender/uthina_capitol.py
             "model": "uthina_capitolium", "model_page": "monument.html", "photo": True},
            {"id": "amphitheatre", "name": "円形闘技場", "la": "Amphitheatrum", "kind": "spectacle",
             "wikidata": "Q13429354", "osm": "relation/1399868", "date": "ハドリアヌス帝の時代（117–138年）",
             "desc": ("町の北にある楕円形の闘技場。外形110（または113）×90m、闘技場の床（アレナ）は58×35m。"
                      "観客席の下半分は地面を掘り込み、隣の丘の斜面にもたせかけて造られ、地上に出ているのはアーチのある上部だけ。"
                      "長軸に沿う地下通路がアレナの下の部屋に通じる。収容は約1万5千〜1万6千人で、チュニジアではエル・ジェム、カルタゴに次ぐ規模。"
                      "1993年からの発掘で修復された。最前列の欄干（ポディウム）には、座席の持ち主と思われる町の有力者の名が刻まれている（下の碑文）。"),
             "src": [FR_WIKI, EN_WIKI], "findspot": r"Amphitheater",
             # 3D model after photographs of the remains (web/monument.html): scripts/blender/uthina_amphitheatre.py.
             # Hidden for now (not good enough yet); to show it again, add back:
             #   "model": "uthina_amphitheatre", "model_page": "monument.html"
             },
            {"id": "thermae", "name": "大浴場", "la": "Thermae", "kind": "baths",
             "wikidata": "Q42600606", "date": "トラヤヌス帝の時代（98–117年）",
             "desc": ("約6,500m²の公共浴場。残るのは下層の貯水槽とサービス用の部屋で、上層は左右対称の配置だった。"
                      "温浴室は小さなレンガの柱で床を持ち上げた床下暖房（ヒュポカウストゥム）、冷浴室はヴォールト天井で浴槽があった。"
                      "後の時代、冷浴室の跡にオリーブ油の搾り場が設けられ、搾り台とモザイク敷きの部屋が見つかっている。"),
             "src": [FR_WIKI]},
            {"id": "laberii", "name": "ラベリイ家の邸宅", "la": "Domus Laberiorum", "kind": "house",
             "wikidata": "Q42600410",
             "desc": ("約2,300m²に30ほどの部屋が、四方を柱廊で囲んだ中庭のまわりに並ぶ邸宅。ほぼすべての部屋にモザイクが敷かれていた。"
                      "19世紀末の発掘で見つかり、元のモザイクはバルド博物館にあり、現地にあるのは複製。"
                      "セレネとエンデュミオン、農村の暮らし（羊と山羊の群れ、はねつるべの井戸、牛で耕す農夫、狩り）、"
                      "応接間の「ディオニュソスがイカリオスにブドウの木を授ける」などがある。"),
             "src": [FR_WIKI], "finds": {"Q137787246": "応接間（" + FR_WIKI + "）"},
             # 3D model (web/model.html): walls and columns from Gauckler's plan, scripts/laberii_plan.py and
             # scripts/blender/laberii_house.py
             "model": "uthina_laberii", "photo": True,
             # annotations made on the model in the IIIF Semantic Editor (projects/three_sample): the manifests it
             # writes, with the annotations in them (a public project's), shown by web/model.html
             "annotations": ["https://3-d-annotation-viewer.vercel.app/api/3/aHR0cHM6Ly9vZ2F3YS5hd3MubGRhcy5qcC9paWlmLzMvMTAxL21hbmlmZXN0/manifest?pid=426282a3-2fdc-4a3e-97a4-5410e19e18b6"]},
            {"id": "laberii-baths", "name": "ラベリイ家の浴場", "la": "Thermae Laberiorum", "kind": "baths",
             "wikidata": "Q42600313",
             "desc": "ラベリイ家の邸宅の南にある浴場（Wikidata の登録名による）。",
             "src": ["Wikidata Q42600313"]},
            {"id": "theatre", "name": "劇場", "la": "Theatrum", "kind": "spectacle",
             "wikidata": "Q42600765",
             "desc": "町の東の劇場。輪郭の記録がないため、Wikidata に登録された位置を点で示す。",
             "src": ["Wikidata Q42600765"]},
            {"id": "aqueduct", "name": "水道", "la": "Aquaeductus", "kind": "water",
             "wikidata": "Q42600271",
             "desc": ("周辺の泉の水を集める、2本に分かれた数kmの水道。町の南の大貯水槽や、広場とこの大浴場に水を送る広場の大貯水槽に注いでいた。"
                      "ここに示すのは Wikidata に登録された水道の遺構の位置。"),
             "src": [FR_WIKI, "Wikidata Q42600271"]},
            {"id": "bridge", "name": "三連アーチの橋", "kind": "bridge",
             "wikidata": "Q42600694",
             "desc": "ミリアーヌ川の支流に架かる3つのアーチの橋（Wikidata の登録名による）。",
             "src": ["Wikidata Q42600694"]},
            {"id": "west-of-temple", "name": "神殿の西の遺構", "kind": "ruin",
             "wikidata": "Q42600851",
             "desc": "カピトリウムの南西にある遺構。チュニジアの登録文化財の名称（Site situé à l'ouest du temple）のみが知られる。",
             "src": ["Wikidata Q42600851"]},
        ],
        # Old plans to lay over the map. The image (web/data/sites/<file>) is cut from the scanned page kept in
        # raw/sites/<site>/scans/<page_png> (frame, in page pixels) with the paper made transparent. Its corners
        # come either from control points (similarity fit: shift, turn, scale, to monuments whose places are known)
        # or from "place": a point of the plan put on a known spot, with the plan's up direction and its scale.
        "overlays": [{
            # the 3D model from above (scripts/capitol_top.mjs), 300 m across, north up, its middle at the model's origin
            "id": "capitolium", "file": "uthina_capitolium_top.png", "building": "capitolium",
            "title": "カピトリウムとフォルムの復元（3Dモデルを真上から見た図）",
            "corners": [[10.170897, 36.6059761], [10.174254, 36.6059761], [10.174254, 36.6032721], [10.170897, 36.6032721]], "legend": [],
            "note": ("J.-C. ゴルヴァンの平面図・立面図と俯瞰の再現図による3Dモデル。神殿は縮尺付きの平面図を衛星写真の遺構に重ねて置いた（誤差は約2m）。"
                     "フォルムとバシリカは再現図から測ったもので、数m以上の誤差がある。東の貯水槽の輪郭は OpenStreetMap による。"),
        }, {
            "id": "driant", "file": "uthina_driant.png",
            "title": "ウドナ遺跡平面図（大尉ドリアン実測）",
            "cite": ("Plan des ruines d'Oudna, relevé de M. le capitaine Driant. Atlas archéologique de la Tunisie au 1/50 000, "
                     "feuille XXVIII « Oudna », planche annexe (E. Babelon, R. Cagnat, S. Reinach éd., Paris, 1892–1913)"),
            "scan": "Wikimedia Commons « Atlas archéologique de la Tunisie (v1).pdf » p. 84（パブリックドメイン）。テキストの巻は Digimom – Maison de l'Orient et de la Méditerranée, Lyon のスキャン",
            "page_png": "atlas_v1_p084.png", "frame": [512, 540, 3720, 2608],
            "how": ("図の A（カピトリウム）・B（円形闘技場）・C（劇場）・O（橋）を Wikidata の位置に合わせた（回転・拡大縮小・平行移動の最小二乗）。"
                    "19世紀末の略測図なので、建物の位置は数十m ずれることがある。"),
            "control": [  # page px → lon, lat
                ["A カピトリウム（図では「城塞」）", [2181, 1459], [10.172482, 36.604672]],
                ["B 円形闘技場", [2736, 1374], [10.169219, 36.608603]],
                ["C 劇場", [2319, 2143], [10.177304, 36.608496]],
                ["O 橋", [2629, 1129], [10.167823, 36.606379]],
            ],
            "scale_bar_m_per_px": 1000 / 1155,
            "legend": [
                ["A", "城塞（52×27m、台の下に大広間が2層）。いまのカピトリウムの基壇"], ["B", "円形闘技場（96×81m）"],
                ["C", "劇場（直径40m）"], ["D", "公共貯水槽（細長い槽が7つ並ぶ。サドゥー実測）"], ["E", "大貯水槽の付属施設"],
                ["E'", "貯水槽"], ["F", "ローマの井戸"], ["G", "水道の橋脚"], ["H", "小貯水槽（65×23m）"],
                ["I", "3つのアプスのある建物（バシリカ）"], ["J", "用途不明の建物（門とアプス）"], ["K", "円形の地下室のあるバシリカ"],
                ["L", "凱旋門の脚柱"], ["M", "モザイクのあるヴィッラ"], ["M'", "別のヴィッラ（ラベリイ家の邸宅の位置に当たる）"],
                ["M''", "別のヴィッラ"], ["N", "バシリカ？"], ["O", "橋"], ["P", "ドルメン？"], ["Q", "バシリカ"],
                ["R", "よく残る小さな建物"], ["S", "浴場？"], ["T", "個人の貯水槽"], ["V", "個人の浴場？"], ["X", "井戸と貯水槽"],
            ],
        }, {
            "id": "laberii", "file": "uthina_laberii_house.png", "building": "laberii",
            "title": "ラベリイ家の邸宅の平面図（ゴークレール 1896）",
            "cite": ("P. Gauckler, « Le domaine des Laberii à Uthina », Monuments et mémoires de la Fondation Eugène Piot 3, 1896, "
                     "p. 177–229, fig. 1 (p. 185). doi:10.3406/piot.1896.1756"),
            "scan": ("HathiTrust（オハイオ州立大学所蔵本、Google によるデジタル化、パブリックドメイン）"
                     "https://hdl.handle.net/2027/osu.32435058394818"),
            "page_png": "hathi_p185.png", "frame": [280, 476, 1045, 1128],
            # The plan's compass (in the court) puts west at the top. Scale from the text: the west side measures
            # 40.50 m (p. 183), 654 px on this scan. Placed with the court on the open court seen on the site today.
            "place": {"at_px": [776.4, 897.5], "lonlat": [10.1721111, 36.6089025], "up_bearing": 287.2, "px_per_m": 16.16},
            "how": ("図の方位（中庭の十字：上が西）と、本文の寸法（西辺40.50m）による縮尺で、中庭を現在の遺跡の中庭に合わせた。"
                    "外周の壁の向き（北北東・東南東）は OpenStreetMap の輪郭と合う。数字は図の部屋番号（本文の説明の番号）。"),
            "legend": [["1", "中庭と列柱廊（ペリステュリウム）"], ["47", "中庭の泉水"]],
        }, {
            "id": "laberii-baths", "file": "uthina_laberii_baths.png", "building": "laberii-baths",
            "title": "ラベリイ家の浴場の平面図（サドゥー作図、ゴークレール 1896）",
            "cite": ("Thermes des Laberii à Uthina, dessin de M. E. Sadoux. P. Gauckler, « Le domaine des Laberii à Uthina », "
                     "Monuments et mémoires de la Fondation Eugène Piot 3, 1896, fig. 11 (p. 216). doi:10.3406/piot.1896.1756"),
            "scan": ("HathiTrust（ヴァージニア大学所蔵本、Google によるデジタル化、パブリックドメイン）"
                     "https://hdl.handle.net/2027/uva.x002130217"),
            "page_png": "hathi_p216.png", "frame": [344, 213, 1047, 1381],
            # Scale bar: 10 m = 279 px. The plan's north arrow points 36.6° right of the page's top; with the magnetic
            # declination of about 12° W in 1896 the top points to 313°, the long walls of the OSM outline.
            "place": {"at_px": [733.3, 803.8], "lonlat": [10.1726942, 36.6076689], "up_bearing": 312.9, "px_per_m": 27.92},
            "how": ("図の縮尺（10m の目盛り）と方位記号（当時の磁北。偏角約12°西として補正）で、建物の中心を OpenStreetMap の浴場の輪郭の中心に合わせた。"
                    "補正した向きは輪郭の長辺の向き（313°）と一致する。"),
            "legend": [],
        }],
        # Known from the sources but without a recorded position: listed, not mapped.
        "unlocated": [
            {"name": "広場（フォルム）", "desc": "カピトリウムの正面に開いていた。広場の大貯水槽が広場と大浴場に水を送っていた。",
             "src": [FR_WIKI], "findspot": r"Forum"},
            {"name": "インドゥストリウスの家", "desc": "約700m²。「インドゥストリウス」の銘のある、二人のニンフに挟まれたウェヌス・アナデュオメネのモザイク（バルド博物館）が出た。",
             "src": [FR_WIKI]},
            {"name": "漁をするクピドたちの浴場", "desc": "発掘中。冷浴室の中央の浴槽に、小舟と網で漁をするクピドたちを描いたナイル風景のモザイクがある。",
             "src": [FR_WIKI]},
            {"name": "凱旋門・教会・貯水槽・円形闘技場の北の家", "desc": "チュニジアの登録文化財（Wikidata）にあるが、座標の記録がない。",
             "src": ["Wikidata Q42600240, Q42600738, Q42600655, Q42600209"]},
        ],
    },
    "carthago": {
        "pleiades": "314921",
        "title": "Carthago",
        "title_ja": "カルタゴ",
        "center": [10.3260, 36.8530], "zoom": 14.6,
        "box": [36.834, 10.298, 36.868, 10.342],
        "radius_km": 2.6,
        "wikidata": ["Q6343", "Q52284968"],
        "lire_place": "Carthago",
        "drc": "drc",   # raw/sites/carthago/drc: the Digital Roman Carthage layers (see DRC below)
        # the structures of Digital Roman Carthage that are (parts or phases of) a building of the list: name regex
        "drc_match": {
            "byrsa": r"^(Foundation pillars|Foundational apses|Byrsa platform edge|Apses, |Portico|Porticos|Porticoes|Temple$|Antonine basilica|"
                     r"Building, possible basilica|Staircase areas|Arch$|Large building|\"Vandal Palace\"|Byzantine Complex)",
            "antonine-baths": r"^(Baths of Antoninus|Byzantine Baths)",
            "dermech": r"^Dermech (I |Basilica|IV)",
            "asterius": r"^Chapel of Asterius",
            "bordj-djedid": r"^Bordj Djedid Cisterns",
            "theatre": r"^theatre - ",
            "odeon": r"^Odeon",
            "villas": r"^House of the (Rotonda|Basilica|Cryptoporticus)",
            "voliere": r"^House of the Aviary",
            "monument-circulaire": r"^Circular Monument",
            "colonnes": r"^Monument of Columns",
            "damous": r"^Damous-el-Karita",
            "cyprien": r"^Basilica of \"Saint Cyprian\"",
            "majorum": r"^Basilica Maiorum",
            "malga": r"^La Malga cisterns, large",
            "aqueduct": r"^(Zaghouan Aqueduct|aqueduct branch|castellum aquae)",
            "amphitheatre": r"^amphitheater - ",
            "magon": r"^(insula homes and workshops|insulae - late Roman additions)",
            "didon": r"Rue Ibn Chabaat",
            "bir-messaouda": r"^(insula house I|Bir Messaouda Basilica)",
            "ports": r"(Amirauté|Ilot d'Amirauté|Circular Harbor)",
            "tophet": r"(Temple of Saturn\?|temple of Venus\?|temple of Caelestis\?)",
        },
        "intro": ("チュニス湾に突き出た岬の上の都市。前9世紀末（伝承では前814年）にテュロスのフェニキア人が建てたカルト・ハダシュト（「新しい町」）が起源で、"
                  "地中海西部の海上交易を握ったが、前146年にローマに滅ぼされた。ユリウス・カエサルが廃墟の上に植民市（Colonia Iulia Carthago）を建て、"
                  "アウグストゥスの時代からアフリカ・プロコンスラリス州の州都として、ローマ領アフリカで最大の都市になった。"
                  "439年にヴァンダル人の王国の都となり、ビザンツ帝国の支配を経て698年にアラブ軍に占領された。"
                  "遺跡は1979年から世界遺産。いまは高級住宅地と大統領官邸の間に、ローマ時代の遺構を中心に、ポエニ時代の遺構が点在する。"),
        "intro_src": [FRW("Carthage"), FRW("Byrsa")],
        "osm_match": False,   # OSM ruins here carry names: outlines are given explicitly
        # OSM outlines of parks or enclosures that duplicate a monument, and modern buildings: not drawn as remains
        "osm_skip": ["way/26335647", "way/93164193", "way/131384749", "way/131384756", "way/131384746", "way/26336926",
                     "way/26319180", "way/1234356995", "way/537502711"],
        "buildings": [
            {"id": "byrsa", "name": "ビュルサの丘（フォルム）", "la": "Byrsa / Forum", "kind": "public",
             "wikidata": "Q1018648", "osm": "way/28974393",
             "desc": ("町でいちばん高い丘（57m）。ポエニ時代の城塞の場所とされ、前146年のカルタゴ最後の抵抗の場となった。"
                      "ローマはアウグストゥスの時代から頂上を削り、擁壁と「ブーレのアーチ」と呼ばれる基礎で約1万3千m²の平らな広場を造り、"
                      "植民市のフォルムを置いた。北と南に柱廊、東にバシリカ（裁判所）があり、規模はローマのアウグストゥスのフォルムの3倍に当たる。"
                      "いま見えるローマの遺構は擁壁のアプスやバシリカの跡など僅かで、19世紀に建てられた旧サン・ルイ大聖堂とカルタゴ国立博物館がある。"),
             "src": [FRW("Byrsa")]},
            {"id": "hannibal", "name": "ハンニバル地区", "kind": "quarter",
             "wikidata": "Q16175298",
             "desc": ("ビュルサの丘の南斜面で掘り出された、前2世紀のポエニ時代の住宅地。第二次ポエニ戦争の後、スフェス（最高職）となったハンニバルの"
                      "事業と結びつけてこう呼ばれる。ローマのフォルム造成のときに埋められたため残った。"),
             "src": [FRW("Byrsa")]},
            {"id": "antonine-baths", "name": "アントニヌス浴場", "la": "Thermae Antoninianae", "kind": "baths",
             "wikidata": "Q3523842", "osm": "way/131384753", "date": "145–162年",
             "desc": ("海岸に沿って300m以上続く、ローマ領アフリカで最大の公共浴場。アントニヌス・ピウス帝の時代に、大火で空いた住宅地の跡に建てられた。"
                      "北から温浴室・微温浴室・冷浴室（1,000m²を超え、四隅に浴槽、径1.45mの花崗岩の柱8本で支えられた）・長さ49mのプールが一列に並んだ。"
                      "上の階は何世紀も石切場にされて失われ、残るのは地下階の大部分。1985年に冷浴室の柱が1本（高さ12.5m、60トン）立て直され、"
                      "失われた天井が29m以上の高さだったことがわかる。アントニヌス・ピウス、二人のファウスティナ、ゲタ、コンスタンティウス2世の頭像が出た。"),
             "src": [FRW("Thermes d'Antonin")], "findspot": r"Antoninus-Thermen"},
            {"id": "dermech", "name": "デルメシュ第1バシリカ", "kind": "church",
             "wikidata": "Q141285001",
             "desc": ("アントニヌス浴場の遺跡公園の中の教会で、カルタゴで最もよく残る教会の一つ。前5世紀まで使われたポエニの墓地の上に建つ。"
                      "北と西にキリスト教徒の墓地があり、ゴークレールが100以上の墓を掘った。"),
             "src": [FRW("Basilique de Dermech I")]},
            {"id": "asterius", "name": "アステリウスの礼拝堂", "kind": "church",
             "wikidata": "Q89482378", "date": "5–6世紀",
             "desc": ("モザイクで飾られた小さな地下の礼拝堂。典礼と埋葬の両方に使われたと考えられる。もとはサント・モニクの丘（サイダ）にあったが、"
                      "1950年代の発掘の後、モザイクを守るためにアントニヌス浴場の遺跡公園に移された。"),
             "src": [FRW("Chapelle d'Astérius")]},
            {"id": "necropolis", "name": "ポエニの墓地（デルメシュ）", "kind": "necropolis",
             "osm": "way/131384747",
             "desc": ("アントニヌス浴場の遺跡公園の中のポエニ時代の墓地。前5世紀まで使われ、のちにデルメシュの教会が上に建てられた。"
                      "（輪郭は OpenStreetMap の « Punic Necropolises »）"),
             "src": [FRW("Basilique de Dermech I")]},
            {"id": "bordj-djedid", "name": "ボルジュ・ジェディドの貯水槽", "kind": "water",
             "osm": "way/131384752",
             "desc": ("アントニヌス浴場の上の丘にある貯水槽。長さ約150m、幅39mで、2万5千〜3万m³を蓄えた。"
                      "ザグアンの水道が注ぐラ・マルガの貯水槽から地下の管で水を引き、急な斜面を利用して浴場に送った。"),
             "src": [FRW("Thermes d'Antonin")]},
            {"id": "theatre", "name": "劇場", "la": "Theatrum", "kind": "spectacle",
             "wikidata": "Q18008299", "osm": "way/93164511", "date": "2世紀",
             "desc": ("オデオンの丘の斜面を利用し、ヴォールトの上に客席を載せた劇場。テルトゥリアヌスやアプレイウスが大理石の客席や舞台の列柱の豪華さを書き残す。"
                      "4世紀の修理を記す碑文の断片が出た。1904年に掘り出され、いまの客席はほとんどが1967年からのカルタゴ国際フェスティバルのための復元。"
                      "神々や人物の像が多く出て（「劇場のアポロン」など）、バルド博物館にある。"),
             "src": [FRW("Colline de l'odéon et parc des villas romaines de Carthage")]},
            {"id": "odeon", "name": "オデオン（音楽堂）", "la": "Odeum", "kind": "spectacle",
             "wikidata": "Q20101358", "osm": "way/131384748", "date": "3世紀",
             "desc": ("劇場の向かいに建つ屋根付きの音楽堂。斜面に頼らず全体を地上に組み、半円形の通路で客を通した。バラ色と緑の大理石とコリント式の柱頭で飾られていた。"
                      "残るのは土台だけで、1900–1901年と1994–1999年に発掘された。テルトゥリアヌスは、建設のときに墓が見つかったことを伝えている。"),
             "src": [FRW("Colline de l'odéon et parc des villas romaines de Carthage")]},
            {"id": "villas", "name": "ローマのヴィッラ（住宅街）", "kind": "house",
             "wikidata": "Q2983443", "osm": ["way/131384755", "way/131384757", "way/131384758"], "date": "2世紀",
             "desc": ("2世紀の大火の後に整備された高級住宅街。35×141mの街区が直交する道で区切られ、斜面に段をつけて家が並ぶ。"
                      "道に面した下の階に店、上の階に住まいがあった。いまは遺跡公園として公開され、近くで見つかった「馬のモザイク」もここに移されている。"),
             "src": [FRW("Colline de l'odéon et parc des villas romaines de Carthage")]},
            {"id": "voliere", "name": "鳥小屋のヴィッラ", "la": "Villa de la Volière", "kind": "house",
             "wikidata": "Q67195010",
             "desc": ("カルタゴで最もよく残るローマの邸宅で、1960年代に修復された。バラ色の大理石の柱の柱廊に囲まれた中庭の庭園に、"
                      "木の葉の間に鳥を描いた「鳥小屋」のモザイクがあり、名の由来となった。北側に応接の間や家の祭壇、上の斜面に浴室と倉庫があった。"),
             "src": [FRW("Colline de l'odéon et parc des villas romaines de Carthage")]},
            {"id": "monument-circulaire", "name": "円形の建物", "kind": "ruin",
             "osm": "way/26336830",
             "desc": ("ユネスコの国際調査で発掘された「方形の基壇の上の円堂」。キリスト教時代のものともされ、霊廟と考える研究者もいる。"
                      "近くでアスクレピオスへの大きな奉献碑が見つかり、ポエニのエシュムンの神殿がこのあたりにあったと推測されている。"),
             "src": [FRW("Colline de l'odéon et parc des villas romaines de Carthage")]},
            {"id": "colonnes", "name": "列柱の建物", "kind": "public",
             "wikidata": "Q3579117", "osm": "way/26335785",
             "desc": ("ユノの丘にある、二本ずつ組になったコリント式の柱の並ぶ建物。床はモザイク。用途は分かっておらず、市民のバシリカとする説と、"
                      "文献に見えるガルギリウスの浴場の運動場（パラエストラ）とする説がある。2世紀前半の建物を4世紀に改修したものとされる。"
                      "1921–1922年に掘り出され、1926年に柱が立て直された。下の斜面の「馬の家」から「馬のモザイク」が出た。"),
             "src": [FRW("Édifice à colonnes de Carthage"), FRW("Mosaïque des chevaux de Carthage")]},
            {"id": "damous", "name": "ダムス・エル・カリタのバシリカ", "kind": "church",
             "wikidata": "Q2887146", "osm": ["way/659013865", "relation/2123890"],
             "desc": ("カルタゴで知られる最大のキリスト教の建物群で、カルタゴで最初に見つかったキリスト教の遺跡。"
                      "最初は65×45mで9つの身廊を持つ巨大な教会で、洗礼堂や修道院とみられる建物、殉教者の記念堂、地下墓、"
                      "解釈の分かれる地下の円堂（南西の輪郭）が付属した。聖人の墓への巡礼地だったと考えられる。"
                      "19世紀末からデラットル神父が掘ったが、発掘は完了せず、記録も乏しい。"),
             "src": [FRW("Basilique de Damous El Karita")]},
            {"id": "cyprien", "name": "聖キプリアヌスのバシリカ", "kind": "church",
             "wikidata": "Q2887144", "osm": "way/26337237",
             "desc": ("ボルジュ・ジェディドの台地の海を見下ろす崖の上に建つ教会。258年に殉教したカルタゴ司教キプリアヌスに捧げられた教会とされる。"
                      "全長81m、幅35.55m、7つの身廊の大きな建物で、4世紀末の前身の上に建ち、7世紀まで使われた。1915年にデラットル神父が発見した。"),
             "src": [FRW("Basilique de Saint-Cyprien")]},
            {"id": "majorum", "name": "マヨルム・バシリカ", "kind": "church",
             "wikidata": "Q2886891", "osm": "way/131384745", "date": "4世紀初め",
             "desc": ("1世紀から異教徒の墓地だった場所に建てられた、7つの身廊と13の柱間の教会。聖ペルペトゥアとフェリキタスの名を記す殉教者の碑文が出て、"
                      "殉教者たちがここに葬られたことを裏づける。アウグスティヌスがここで説教した。ヴァンダル時代にはアリウス派に使われた。"
                      "1906–1908年に発掘されたが、いまは荒れている。"),
             "src": [FRW("Basilique Majorum")]},
            {"id": "bir-ftouha", "name": "ビル・フトゥーハのバシリカ", "kind": "church",
             "osm": "way/131384744",
             "desc": "町の北西の外れの教会の遺跡（輪郭は OpenStreetMap の « Basilique Bir Ftouha »）。円の組紐に鳥を描いたモザイクがここから出ている（下の出土物）。",
             "src": ["OpenStreetMap", "Wikidata Q138496150"],
             "finds": {"Q138496150": "遺跡（Wikidata の名称による）"}},
            {"id": "malga", "name": "ラ・マルガの貯水槽", "kind": "water",
             "wikidata": "Q2974432", "osm": "way/89090415",
             "desc": ("ローマ時代の貯水槽でも最大級で、最もよく残るものの一つ。127×102mの範囲に、長さ102m・幅7.4m・高さ7mのヴォールト天井の槽が15本並び、"
                      "5万〜6万m³を蓄えた。はじめは雨水をためたが、131年からザグアンの水道の支線の水を受け、アントニヌス浴場などに送った。"
                      "中世から20世紀まで住まいや家畜小屋に使われた。"),
             "src": [FRW("Citernes de La Malga")], "findspot": r"Großen? Zisternen"},
            {"id": "aqueduct", "name": "ザグアンの水道", "kind": "water",
             "osm": ["way/588971269", "way/588971270", "way/658891268", "way/658898211", "way/658898212", "way/658898213",
                     "way/658898214", "way/658898215", "way/658898220", "way/658898225", "way/658898230", "way/658898235",
                     "way/658898239", "way/658898244", "way/658898248", "way/658898249", "way/658898250", "way/658898251",
                     "way/658898252", "way/658898253", "way/658898254", "way/658898255", "way/658898256", "way/658898257",
                     "way/658898258", "way/658898259", "way/658898260"],
             "date": "2世紀（120–131年ごろ）",
             "desc": ("南へ直線で56km離れたザグアン山地の泉からカルタゴに水を引いた水道。ハドリアヌス帝が建設を決めた。地下と地上のアーチを組み合わせ、"
                      "一つの支線がラ・マルガの貯水槽に注いだ。19世紀に修復され、1861年からふたたびチュニスに水を送った。"
                      "（ここに示すのは OpenStreetMap にある町の中の区間）"),
             "src": [FRW("Aqueduc de Zaghouan"), FRW("Citernes de La Malga")]},
            {"id": "amphitheatre", "name": "円形闘技場", "la": "Amphitheatrum", "kind": "spectacle",
             "wikidata": "Q2844404", "osm": "way/26336599", "date": "1世紀末〜2世紀初め",
             "desc": ("ビュルサの丘の西の平地に建てられた闘技場。アレナは64.66×36.70m、外形は120×93mで、3世紀に156×128mに拡張され、約3万人を収容した。"
                      "133–139年の碑文が使用を伝え、6世紀初めのヴァンダル時代にも使われていた。11世紀のバクリーは「カルタゴで最も驚くべき建物」と書いたが、"
                      "その後石材を取られて地面まで崩され、いまはアレナだけが残る。1887年に殉教者ペルペトゥアとフェリキタスを記念する十字架が立てられた。"),
             "src": [FRW("Amphithéâtre de Carthage")], "findspot": r"Amphitheater"},
            {"id": "circus", "name": "戦車競技場（キルクス）", "la": "Circus", "kind": "spectacle",
             "wikidata": "Q2974258",
             "desc": ("町の外れの戦車競技場。いまは地面のくぼみとしてしか見えず、道路が横切る。3世紀の司教キプリアヌスはその人気を嘆いた。"
                      "439年10月19日、住民が競技場にいる間にヴァンダル人が町を奇襲して占領した。輪郭の記録がないため、Wikidata の位置を点で示す。"),
             "src": [FRW("Cirque de Carthage")]},
            {"id": "magon", "name": "マゴン地区", "kind": "quarter",
             "wikidata": "Q962131", "osm": "way/26335456",
             "desc": ("海岸沿いのポエニ時代の町の一角で、ドイツ隊（ラコープ）が発掘した。前5世紀からビザンツ時代まで使われた。"
                      "はじめは質素な家と海沿いの城壁があり、城壁には海への門が開いていたが、前2世紀に門が閉じられ、井戸と貯水槽を備えた家々が建てられた。"
                      "いまは小さな遺跡公園と展示室になっている。"),
             "src": [FRW("Quartier Magon")]},
            {"id": "didon", "name": "ディドン地区", "kind": "quarter",
             "wikidata": "Q56304411",
             "desc": "1980年代から発掘されたポエニ時代の町の一角。遺跡公園として公開され、小さな展示室がある。",
             "src": [FRW("Quartier Didon")]},
            {"id": "bir-messaouda", "name": "ビル・メスウダ", "kind": "quarter",
             "wikidata": "Q65944715", "osm": "way/93164404",
             "desc": "ビュルサの丘の東の発掘地（輪郭は OpenStreetMap の « Bir Massouda »）。",
             "src": ["OpenStreetMap", "Wikidata"]},
            {"id": "ports", "name": "ポエニの港（円形港の中島）", "kind": "port",
             "wikidata": "Q2743152", "osm": "way/131384794", "date": "前2世紀（最後の姿）",
             "desc": ("サランボ地区の二つの潟（円形と長方形）が、ポエニ時代の港の跡。ユネスコの国際調査で、前2世紀のものと確かめられた。"
                      "円形の港（約8ha）は軍港で、中島（アミラウテの島）に提督の館があったと考えられる。中島に約30、周りに135〜140の船台が見つかり、"
                      "160〜170隻の軍船を収めることができた。長方形の港は商港。中島の小さな博物館に復元模型がある。"),
             "src": [FRW("Ports puniques de Carthage")], "findspot": r"Îlot de l'Amirauté"},
            {"id": "tophet", "name": "トフェト（タニトの聖域）", "kind": "necropolis",
             "wikidata": "Q3108571", "osm": "way/131384754",
             "desc": ("港の近くの、女神タニトとバアル・ハモンの聖域で、同時に墓地でもあった場所。約6,000m²に2万の骨壺が層をなして埋められ、"
                      "前8世紀から前146年まで約6世紀にわたって使われた。骨壺には3歳までの幼児の骨と小動物の骨が入っていた。"
                      "子どもを生贄にしたのか、早く死んだ子を葬ったのかは、いまも議論が続いている。"),
             "src": [FRW("Tophet de Carthage")], "findspot": r"Tanitheiligtum"},
        ],
        "unlocated": [
            {"name": "スコルピアヌスの浴場", "desc": "EDH の出土地の記録にある浴場（Thermen des Scorpianus）。位置は分からない。",
             "src": ["EDH"], "findspot": r"Scorpianus"},
            {"name": "クッバ・ベント・エル・レイ", "desc": "EDH の出土地の記録にある遺構（Koubba bent-el-Rey）。4世紀の層から転用材として出た。",
             "src": ["EDH"], "findspot": r"Koubba"},
        ],
    },
}

KIND_JA = {"temple": "神殿", "spectacle": "見世物の施設", "baths": "浴場", "house": "邸宅", "water": "水道・貯水",
           "bridge": "橋", "defense": "城壁・防衛", "ruin": "遺構", "public": "広場・公共建築", "church": "教会", "port": "港",
           "quarter": "街区", "necropolis": "墓地・聖域"}
INSCR_TYPE_JA = {
    "honorific inscription": "顕彰碑", "building/dedicatory inscription": "建築・奉献碑", "votive inscription": "奉納碑",
    "identification inscription": "名を記した銘", "owner/artist inscription": "所有者・製作者の銘",
    "mile-/leaguestone": "里程標", "epitaph": "墓碑",
}


def dist_m(a, b):
    kx = 111320 * math.cos(math.radians(b[1]))
    return math.hypot((a[0] - b[0]) * kx, (a[1] - b[1]) * 110950)


def inside(pt, ring):
    x, y, c = pt[0], pt[1], False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def ring_of(geom):
    return [[round(p["lon"], 6), round(p["lat"], 6)] for p in geom]


def osm_shapes(osm):
    """OSM element key → {"outer": ring, "inner": [rings], "tags"}; ways and multipolygon relations."""
    out = {}
    for e in osm["elements"]:
        if e["type"] == "way" and e.get("geometry") and e["geometry"][0] == e["geometry"][-1]:
            out[f"way/{e['id']}"] = {"outer": ring_of(e["geometry"]), "inner": [], "tags": e.get("tags", {})}
        elif e["type"] == "way" and e.get("geometry"):   # open ways (aqueducts): drawn only when a building names them
            out[f"way/{e['id']}"] = {"line": ring_of(e["geometry"]), "tags": e.get("tags", {})}
        elif e["type"] == "relation":
            outer = [ring_of(m["geometry"]) for m in e.get("members", []) if m.get("role") == "outer" and m.get("geometry")]
            inner = [ring_of(m["geometry"]) for m in e.get("members", []) if m.get("role") == "inner" and m.get("geometry")]
            if outer:
                out[f"relation/{e['id']}"] = {"outer": outer[0], "inner": inner, "tags": e.get("tags", {})}
    # ways that are members of a relation are drawn with it
    for e in osm["elements"]:
        if e["type"] == "relation":
            for m in e.get("members", []):
                out.pop(f"way/{m['ref']}", None)
    return out


def centroid(ring):
    return [sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)]


def commons_file(url):
    """Special:FilePath URL → file name (for thumbnails and the file page with its licence)."""
    return url.rsplit("/", 1)[-1] if url else None


def inscriptions(place):
    import pandas as pd
    df = pd.read_parquet(ROOT / "raw" / "lire" / "LIRE_v3-0.parquet",
                         columns=["EDCS-ID", "EDH-ID", "findspot_ancient_clean", "findspot_clean", "not_before",
                                  "not_after", "type_of_inscription_clean", "type_of_monument_clean", "inscription"])
    s = df[df.findspot_ancient_clean.fillna("") == place].sort_values(["not_before", "not_after"])
    out = []
    for _, r in s.iterrows():
        fs = r.findspot_clean if isinstance(r.findspot_clean, str) and r.findspot_clean != "NULL" else None
        t = r.type_of_inscription_clean if isinstance(r.type_of_inscription_clean, str) and r.type_of_inscription_clean != "NULL" else None
        out.append({"edh": r["EDH-ID"] or None, "edcs": r["EDCS-ID"] or None,
                    "nb": None if pd.isna(r.not_before) else int(r.not_before),
                    "na": None if pd.isna(r.not_after) else int(r.not_after),
                    "findspot": fs, "type": INSCR_TYPE_JA.get(t, t),
                    "text": (r.inscription or "").strip()})
    return out


def place_overlay(o):
    """Corners of the frame from a plan point put on a known spot, the plan's up bearing and its scale."""
    pl = o["place"]
    lon0, lat0 = pl["lonlat"]
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    th = math.radians(pl["up_bearing"])
    up, right = (math.sin(th), math.cos(th)), (math.sin(th + math.pi / 2), math.cos(th + math.pi / 2))

    def ll(x, y):
        dx, dy = (x - pl["at_px"][0]) / pl["px_per_m"], (pl["at_px"][1] - y) / pl["px_per_m"]
        e, n = dx * right[0] + dy * up[0], dx * right[1] + dy * up[1]
        return [round(lon0 + e / kx, 7), round(lat0 + n / ky, 7)]
    x0, y0, x1, y1 = o["frame"]
    return {"corners": [ll(x0, y0), ll(x1, y0), ll(x1, y1), ll(x0, y1)], "m_per_px": round(1 / pl["px_per_m"], 4)}


def overlay_image(key, o):
    """Cut the frame from the scan and make the paper transparent (ink in dark brown)."""
    from PIL import Image
    import numpy as np
    Image.MAX_IMAGE_PIXELS = None
    src = ROOT / "raw" / "sites" / key / "scans" / o["page_png"]
    dst = ROOT / "web" / "data" / "sites" / o["file"]
    if not src.exists():
        if not dst.exists():
            raise SystemExit(f"missing scan {src}")
        return
    im = Image.open(src).convert("L").crop(tuple(o["frame"]))
    if im.width > 2200:
        im = im.resize((im.width * 2 // 3, im.height * 2 // 3), Image.LANCZOS)
    a = np.asarray(im).astype(float)
    rgba = np.zeros(a.shape + (4,), np.uint8)
    rgba[..., :3] = (40, 26, 12)
    rgba[..., 3] = (np.clip((235 - a) / 150, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(rgba).save(dst, optimize=True)


def fit_overlay(o):
    """Similarity fit page px → local metres around the first control point; corners of the frame in lon/lat."""
    import numpy as np
    lon0, lat0 = o["control"][0][2]
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    P = np.array([complex(px[0], -px[1]) for _, px, _ in o["control"]])
    Rr = np.array([complex((ll[0] - lon0) * kx, (ll[1] - lat0) * ky) for _, _, ll in o["control"]])
    (a, b), *_ = np.linalg.lstsq(np.vstack([P, np.ones(len(P))]).T, Rr, rcond=None)
    ll = lambda x, y: (lambda z: [round(lon0 + z.real / kx, 6), round(lat0 + z.imag / ky, 6)])(a * complex(x, -y) + b)
    x0, y0, x1, y1 = o["frame"]
    res = [round(abs(r)) for r in Rr - (a * P + b)]
    return {"corners": [ll(x0, y0), ll(x1, y0), ll(x1, y1), ll(x0, y1)], "m_per_px": round(abs(a), 3),
            "residual_m": {c[0]: r for c, r in zip(o["control"], res)}}


def plan_fit(site, shapes):
    """A plan read off in its pixels (scripts/data/<site["plan"]>): a similarity fit, plan px → lon/lat, on the
    centroids of the OSM outlines of its control buildings. Returns (px → [lon, lat], plan, residuals in m)."""
    import numpy as np
    plan = json.loads((ROOT / "scripts" / "data" / site["plan"]).read_text())
    lon0, lat0 = site["center"]
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    P = np.array([complex(x, -y) for _, _, (x, y) in plan["control"]])
    R = np.array([(lambda c: complex((c[0] - lon0) * kx, (c[1] - lat0) * ky))(centroid(shapes[k]["outer"])) for _, k, _ in plan["control"]])
    (a, b), *_ = np.linalg.lstsq(np.vstack([P, np.ones(len(P))]).T, R, rcond=None)
    ll = lambda x, y: (lambda z: [round(lon0 + z.real / kx, 6), round(lat0 + z.imag / ky, 6)])(a * complex(x, -y) + b)
    return ll, plan, {c[0]: round(abs(r)) for c, r in zip(plan["control"], R - (a * P + b))}


# --- Digital Roman Carthage (Chris Saladin, Rowan University): the layers of its Roman city map, as shapefiles
# (Web Mercator) in zips from DRUM, https://hdl.handle.net/11299/265201, put in raw/sites/carthago/drc by hand.
# Each structure says, century by century from the 2nd BCE to the 7th CE, whether it stood (yes / maybe / no);
# the text fields are cut at 254 characters by the shapefile format.
DRC_CITE = ("Saladin, Christopher. (2024). Digital Roman Carthage - Version I. Retrieved from the Data Repository "
            "for the University of Minnesota (DRUM), https://hdl.handle.net/11299/265201.")   # as DRUM gives it
DRC_C = ["-2", "-1", "1", "2", "3", "4", "5", "6", "7"]   # the centuries of the century code, in order
DRC_LAYERS = [
    # id, zip, shapefile, title, centuries' fields (in DRC_C order, None where the layer has none), fields
    ("insula", "DRC_V1_street_grid", "Street_Grid_-_Insulae", "推定の街区（インスラ）", None,
     {"src": "Source"}),
    ("wall", "DRC_V1_Theodosian_Wall", "Theodosian_Wall", "テオドシウスの城壁（425年ごろ）", None,
     {"ev": "evidence", "src": "source"}),
    ("infra", "DRC_V1_infrastructure", "Infrastructure", "港と基礎（インフラ）",
     ["second_cen", "first_cent", "first_ce_1", "second_CE", "third_CE", "fourth_CE", "fifth_CE", "sixth_CE", "seventh_CE"],
     {"name": "Name", "period": "Period", "desc": "Descriptio", "basis": "Dating_Bas", "src": "Source"}),
    ("water", "DRC_V1_waterworks", "Roman_Waterworks", "水道・貯水槽",
     [None, "first_cent", "first_ce_1", "second_cen", "third_cent", "fourth_cen", "fifth_cent", "sixth_cent", "seventh_ce"],
     {"name": "structure", "type": "type", "district": "district", "period": "period", "dates": "dates", "desc": "descriptio",
      "exc": "excavation", "src": "source", "notes": "notes", "basis": "basis_of_d", "att": "Attachment"}),
    ("bldg", "DRC_V1_excavated building schematics", "Roman_building_schematics", "発掘された建物の平面",
     ["second_cen", "first_cent", "first_ce_1", "second_c_1", "third_cent", "fourth_cen", "fifth_cent", "sixth_cent", "seventh_ce"],
     {"name": "building_n", "type": "type", "fn": "Function_", "district": "district", "dates": "dates", "period": "period",
      "desc": "descriptio", "src": "source", "exc": "excavation", "ev": "evidence_s", "notes": "notes", "att": "attachment"}),
    ("conj", "DRC_V1_Roman_structures_with_limited_evidence", "Conjectured_Structures", "証拠の乏しい建物（推定の位置）",
     ["second_BCE", None, "first_CE", "second_CE", "third_CE", "fourth_CE", "fifth_CE", "sixth_CE", "seventh_CE"],
     {"name": "Name", "fn": "Type", "district": "District", "period": "Period", "desc": "Descriptio", "basis": "Basis", "src": "Source"}),
]
# the kind of a building, from the first word of its function: the colours of site.html's KIND
DRC_FN = [("relig", "temple"), ("temple", "temple"), ("funer", "necropolis"), ("domestic", "house"), ("villa", "house"),
          ("commercial", "port"), ("monument", "public"), ("civic", "public"), ("forum", "public"), ("hyg", "baths"),
          ("entertain", "spectacle"), ("defens", "defense"), ("military", "defense"), ("infra", "water")]


def read_dbf(b):
    n, hl, rl = struct.unpack("<4xIHH", b[:12])
    fields, o = [], 32
    while b[o] != 0x0D:
        fields.append((b[o:o + 11].split(b"\0")[0].decode(), b[o + 16]))
        o += 32
    recs = []
    for i in range(n):
        r, o, d = b[hl + i * rl:hl + (i + 1) * rl], 1, {}
        for name, ln in fields:
            d[name] = r[o:o + ln].decode("utf-8", "replace").replace("\x08", "").strip()
            o += ln
        recs.append(d)
    return recs


def merc_ll(x, y):
    return [round(math.degrees(x / 6378137), 6), round(math.degrees(2 * math.atan(math.exp(y / 6378137)) - math.pi / 2), 6)]


def read_shp(b):
    """The shapes of a polyline or polygon shapefile: a list of parts (lon/lat rings) per record, None for a null shape."""
    o, out = 100, []
    while o < len(b):
        cl = struct.unpack(">i", b[o + 4:o + 8])[0]
        rec, o = b[o + 8:o + 8 + cl * 2], o + 8 + cl * 2
        if struct.unpack("<i", rec[:4])[0] == 0:
            out.append(None)
            continue
        nparts, npts = struct.unpack("<ii", rec[36:44])
        starts = list(struct.unpack(f"<{nparts}i", rec[44:44 + 4 * nparts])) + [npts]
        q = 44 + 4 * nparts
        pts = [merc_ll(*struct.unpack("<dd", rec[q + 16 * k:q + 16 * k + 16])) for k in range(npts)]
        parts = []
        for a, z in zip(starts, starts[1:]):
            p = [c for i, c in enumerate(pts[a:z]) if i == 0 or c != pts[a + i - 1]]
            if len(p) >= 2:
                parts.append(p)
        out.append(parts)
    return out


def ring_area(r):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])) / 2


def drc_layers(site_raw):
    feats, counts = [], {}
    for lid, zname, shp, title, cfields, fields in DRC_LAYERS:
        with zipfile.ZipFile(site_raw / f"{zname}.zip") as z:
            recs = read_dbf(z.read(f"{shp}.dbf"))
            shapes = read_shp(z.read(f"{shp}.shp"))
        n = 0
        for rec, parts in zip(recs, shapes):
            if not parts:
                continue
            if lid == "insula":   # polygons: clockwise rings are outer, the others holes of the outer before them
                polys = []
                for p in parts:
                    if ring_area(p) < 0 or not polys:
                        polys.append([p])
                    else:
                        polys[-1].append(p)
                geom = {"type": "Polygon", "coordinates": polys[0]} if len(polys) == 1 else {"type": "MultiPolygon", "coordinates": polys}
            else:
                geom = {"type": "LineString", "coordinates": parts[0]} if len(parts) == 1 else {"type": "MultiLineString", "coordinates": parts}
            p = {"L": lid}
            for k, f in fields.items():
                v = rec.get(f, "")
                if v and v.upper() != "NA":
                    p[k] = v + ("…" if len(v) >= 254 else "")
            if cfields:
                code = {"yes": "y", "maybe": "m", "no": "n"}
                p["c"] = "".join(code.get(rec.get(f, "").lower(), "?") if f else "?" for f in cfields)
            elif lid == "wall":
                p["c"] = "nnnnnnyyy"   # built about 425 CE
            else:
                p["c"] = "nyyyyyyyy"   # the colony's grid, laid out under Augustus
            if lid == "insula" and rec.get("centuriati") == "no":
                p["off"] = 1   # off the regular grid (the blocks at its edges)
            fn = (p.get("fn") or p.get("type") or "").lower()
            if lid == "infra":   # the harbour works, and the substructures of the forum on Byrsa
                fn = "civic" if re.search(r"Byrsa|apse|pillar", p.get("name", ""), re.I) else "commercial"
            p["kind"] = {"wall": "defense", "water": "water"}.get(lid) or next(
                (k for w, k in DRC_FN if fn.startswith(w)), "unknown")
            feats.append({"type": "Feature", "id": len(feats), "geometry": geom, "properties": p})
            n += 1
        counts[lid] = n
    return {"type": "FeatureCollection", "features": feats}, counts


def build(key, site):
    raw = ROOT / "raw" / "sites" / key
    osm = json.loads((raw / "osm.json").read_text())
    wd = json.loads((raw / "wikidata.json").read_text())
    shapes = osm_shapes(osm)
    wdp = {p["item"].rsplit("/", 1)[1]: p for p in wd["places"]}
    used = set()
    feats, buildings = [], []
    if site.get("plan"):
        pll, plan, res = plan_fit(site, shapes)
        print(f"{key}: plan fitted to OSM, residuals (m) {res}")
        close = lambda r: [pll(*q) for q in r] + [pll(*r[0])]
        plan_geom = {"wall": {"type": "MultiLineString", "coordinates": [[pll(*q) for q in l] for l in plan["wall"]]},
                     "quarters": {"type": "MultiPolygon", "coordinates": [[close(r)] for r in plan["quarters"] + plan.get("manual", [])]}}
    for b in site["buildings"]:
        w = wdp.get(b.get("wikidata"), {})
        if b.get("plan_geom"):
            geom = plan_geom[b["plan_geom"]]
            pts = [c for part in geom["coordinates"] for c in (part if geom["type"] == "MultiLineString" else part[0])]
            label = min(pts, key=lambda c: dist_m(c, site["center"]))
            feats.append({"type": "Feature", "id": len(feats), "geometry": geom,
                          "properties": {"b": b["id"], "kind": b["kind"], "name": b["name"]}})
            buildings.append({**{k: v for k, v in b.items() if k not in ("findspot", "finds", "osm", "plan_geom")},
                              "kind_ja": KIND_JA[b["kind"]], "label": label, "outline": "プワンソの図からの書き起こし",
                              "img": None, "wd_label": None, "inscriptions": [], "finds": []})
            continue
        pt = None
        if w.get("coord"):
            lon, lat = map(float, re.findall(r"[-\d.]+", w["coord"]))
            pt = [lon, lat]
        key_osm = b.get("osm")
        if not key_osm and pt and site.get("osm_match", True):
            for k, s in shapes.items():
                if k not in used and "outer" in s and (inside(pt, s["outer"]) or dist_m(centroid(s["outer"]), pt) < OSM_MATCH_M):
                    key_osm = k
                    break
        keys = [key_osm] if isinstance(key_osm, str) else (key_osm or [])
        parts = [shapes[k] for k in keys if k in shapes]
        if keys and len(parts) < len(keys):
            raise SystemExit(f"{key}/{b['id']}: OSM {set(keys) - set(shapes)} not in osm.json")
        shape = bool(parts)
        if parts:
            used.update(keys)
            polys = [[p["outer"]] + p["inner"] for p in parts if "outer" in p]
            lines = [p["line"] for p in parts if "line" in p]
            if polys and lines:   # a closed way among the lines (a loop of the aqueduct): draw it as a line too
                lines += [r[0] for r in polys]
                polys = []
            if polys:
                geom = {"type": "Polygon", "coordinates": polys[0]} if len(polys) == 1 else {"type": "MultiPolygon", "coordinates": polys}
                big = max(polys, key=lambda r: len(r[0]))
                label = pt if pt and any(inside(pt, r[0]) for r in polys) else centroid(big[0])
            else:
                geom = {"type": "MultiLineString", "coordinates": lines}
                allpts = [c for l in lines for c in l]
                label = min(allpts, key=lambda c: dist_m(c, site["center"]))
        elif pt:
            geom, label = {"type": "Point", "coordinates": pt}, pt
        else:
            raise SystemExit(f"{key}/{b['id']}: no outline and no Wikidata point")
        feats.append({"type": "Feature", "id": len(feats), "geometry": geom,
                      "properties": {"b": b["id"], "kind": b["kind"], "name": b["name"]}})
        buildings.append({**{k: v for k, v in b.items() if k not in ("findspot", "finds", "osm")},
                          "kind_ja": KIND_JA[b["kind"]], "label": [round(label[0], 6), round(label[1], 6)],
                          "outline": (("OSM " + "・".join(keys)) if len(keys) <= 3 else f"OSM の{len(keys)}本の線（{keys[0]} ほか）") if shape else None,
                          "img": commons_file(w.get("img")), "wd_label": w.get("frLabel") or w.get("itemLabel"),
                          "inscriptions": [], "finds": []})
    for k, s in shapes.items():
        if k in used or k in site.get("osm_skip", []) or "outer" not in s:
            continue
        feats.append({"type": "Feature", "id": len(feats), "geometry": {"type": "Polygon", "coordinates": [s["outer"]] + s["inner"]},
                      "properties": {"b": None, "kind": "unknown", "name": "", "osm": k}})

    # inscriptions: to the first building or unlocated group whose findspot rule matches
    groups = [(b, re.compile(r["findspot"])) for b, r in zip(buildings, site["buildings"]) if r.get("findspot")]
    unloc = [dict(u, inscriptions=[]) for u in site["unlocated"]]
    groups += [(u, re.compile(u.pop("findspot"))) for u in unloc if u.get("findspot")]
    city_inscr = []
    for i in inscriptions(site["lire_place"]):
        g = next((g for g, rx in groups if i["findspot"] and rx.search(i["findspot"])), None)
        (g["inscriptions"] if g else city_inscr).append(i)

    # finds: Wikidata, placed on a building where SITES says so
    by_find = {q: (b, where) for b, r in zip(buildings, site["buildings"]) for q, where in r.get("finds", {}).items()}
    by_place = {b["wikidata"]: b for b in buildings if b.get("wikidata")}   # P189 is the building itself
    city_finds, seen = [], set()
    for f in wd["finds"]:
        q = f["item"].rsplit("/", 1)[1]
        if q in seen:
            continue
        seen.add(q)
        item = {"wikidata": q, "name": f.get("itemLabel"), "fr": f.get("frLabel"), "desc": f.get("itemDescription"),
                "type": f.get("typeLabel"), "collection": f.get("collLabel"), "inv": f.get("inv"),
                "date": f.get("inception", "")[:5].lstrip("+0") or None, "img": commons_file(f.get("img")),
                "where": "Wikidata P189: " + wdp.get(f["found"].rsplit("/", 1)[1], {}).get("itemLabel", f["found"].rsplit("/", 1)[1])}
        b, where = by_find.get(q, (None, None))
        fq = f["found"].rsplit("/", 1)[1]
        if not b and fq in by_place:
            b, where = by_place[fq], "Wikidata P189"
            item["where"] = "出土地：" + b["name"] + "（Wikidata P189）"
            b["finds"].append(item)
        elif b:
            item["where"] = f"{b['name']}の{where}"
            b["finds"].append(item)
        else:
            city_finds.append(item)

    out = {"key": key, "pleiades": site["pleiades"], "title": site["title"], "title_ja": site["title_ja"],
           "center": site["center"], "zoom": site["zoom"], "intro": site["intro"], "intro_src": site["intro_src"],
           "buildings": buildings, "unlocated": unloc, **({"survey": site["survey"]} if site.get("survey") else {}),
           "overlays": [{**{k: v for k, v in o.items() if k not in ("frame", "page_png", "place", "control")},
                         **({} if "corners" in o else place_overlay(o) if "place" in o else fit_overlay(o))} for o in site.get("overlays", [])], "inscriptions": city_inscr, "finds": city_finds,
           "features": {"type": "FeatureCollection", "features": feats},
           "sources": ["建物の輪郭：© OpenStreetMap contributors（ODbL）", "建物と出土物の記録：Wikidata（CC0）",
                       "碑文：LIRE v3.0（CC BY 4.0, doi:10.5281/zenodo.8431452）、本文は EDCS / EDH",
                       "説明：" + "、".join(site["intro_src"])]
                      + [f"古い平面図：{o['cite']}（スキャン：{o['scan']}）" for o in site.get("overlays", []) if "scan" in o]
                      + ([f"ローマ時代の都市図：{DRC_CITE}"] if site.get("drc") else [])
                      + ([f"周辺の遺跡：{site['survey']['cite']}"] if site.get("survey") else [])
                      + ([f"市壁と区域の位置：{site['plan_cite']} を OpenStreetMap に合わせて書き起こし（図そのものは載せていない）"] if site.get("plan") else [])}
    dst = ROOT / "web" / "data" / "sites"
    dst.mkdir(parents=True, exist_ok=True)
    for o in site.get("overlays", []):
        if "scan" in o:
            overlay_image(key, o)
    if site.get("drc"):   # in a file of its own, loaded with the page
        fc, counts = drc_layers(raw / site["drc"])
        # structures that belong to a building of the list: tied both ways; a building with no outline of its own
        # takes their plan as its shape
        matched = {}
        for bid, rx in site.get("drc_match", {}).items():
            b = next(x for x in buildings if x["id"] == bid)
            fs = [f for f in fc["features"] if f["properties"]["L"] in ("bldg", "conj", "water", "infra")
                  and re.search(rx, f["properties"].get("name", "")) and "b" not in f["properties"]]
            if not fs:
                raise SystemExit(f"{key}/{bid}: drc_match {rx!r} matches nothing")
            for f in fs:
                f["properties"]["b"] = bid
            b["drc"] = [f["id"] for f in fs]
            matched[bid] = len(fs)
            if not b["outline"]:
                lines = [l for f in fs for l in ([f["geometry"]["coordinates"]] if f["geometry"]["type"] == "LineString" else f["geometry"]["coordinates"])]
                feat = next(f for f in feats if f["properties"]["b"] == bid)
                feat["geometry"] = {"type": "MultiLineString", "coordinates": lines}
                b["outline"] = "Digital Roman Carthage の平面"
        print(f"{key}: Digital Roman Carthage structures tied to buildings {matched}")
        (dst / f"{key}_drc.json").write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")))
        out["drc"] = {"file": f"{key}_drc.json", "cite": DRC_CITE, "centuries": DRC_C,
                      "layers": [{"id": l[0], "title": l[3], "n": counts[l[0]]} for l in DRC_LAYERS]}
        print(f"{key}: Digital Roman Carthage {counts}")
    (dst / f"{key}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    n_in = sum(len(b["inscriptions"]) for b in buildings) + sum(len(u["inscriptions"]) for u in unloc)
    print(f"{key}: {len(buildings)} buildings ({sum(1 for b in buildings if b['outline'])} with OSM outlines), "
          f"{len(feats) - len(buildings)} unidentified remains; inscriptions {n_in} placed, {len(city_inscr)} city-wide; "
          f"finds {sum(len(b['finds']) for b in buildings)} placed, {len(city_finds)} city-wide")


def main():
    for key, site in SITES.items():
        build(key, site)


if __name__ == "__main__":
    main()
