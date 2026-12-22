"""District-layer content and optional GIS topology checks; no network requests."""
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"education/shared/python"))
from render_dashboard import has_published_maps, render_dashboard
M=ROOT/"education/telangana-history-geography/maps"
DATA=M/"districts/data"
CONFIG=json.loads((M/"districts/config.json").read_text())
PROGRAMME=json.loads((M.parent/"config.json").read_text())

def features(file):
    return json.loads(gzip.decompress((DATA/file).read_bytes()))["features"]

def layers():
    old=features("2014.geojson.gz")
    current=features("2019.geojson.gz")
    merges={f["properties"]["name"]:f for f in features("2016-merges.geojson.gz")}
    prior=[merges.get(f["properties"]["name"],f) for f in current if f["properties"]["name"] not in ("Mulugu","Narayanpet")]
    return old,prior,current

def names(fs):
    return {f["properties"]["name"] for f in fs}

class AtlasTests(unittest.TestCase):
    def test_counts_names_and_replacements(self):
        old,prior,current=layers()
        self.assertEqual([len(x) for x in (old,prior,current)],[10,31,33])
        self.assertEqual([len(names(x)) for x in (old,prior,current)],[10,31,33])
        self.assertEqual(names(current)-names(prior),{"Mulugu","Narayanpet"})
        self.assertEqual(names(old),{"Adilabad","Hyderabad","Karimnagar","Khammam","Mahabubnagar","Medak","Nalgonda","Nizamabad","Ranga Reddy","Warangal"})
        self.assertEqual({f["properties"]["name"] for f in features("2016-merges.geojson.gz")},{"Jayashankar Bhupalapally","Mahabubnagar"})
        self.assertEqual({e["id"]:e["count"] for e in CONFIG["eras"]},{"2014":10,"2016":31,"2019":33})
        self.assertIn("Warangal Urban",names(prior));self.assertIn("Warangal Rural",names(current))
        for fs in (old,prior,current):
            for f in fs:
                p=f["properties"]
                self.assertTrue(p["parents"])
                self.assertTrue(set(p["parents"])<=names(old))
                self.assertTrue(77<=p["label"][0]<=82 and 15<=p["label"][1]<=21)
                g=f["geometry"]
                self.assertIn(g["type"],("Polygon","MultiPolygon"))
                for poly in [g["coordinates"]] if g["type"]=="Polygon" else g["coordinates"]:
                    for ring in poly:
                        self.assertGreaterEqual(len(ring),4)
                        self.assertEqual(ring[0],ring[-1])
                        self.assertTrue(all(77<=p[0]<=82 and 15<=p[1]<=21 for p in ring))
    def test_catalogue_gate_and_dashboard_link(self):
        self.assertTrue(has_published_maps(PROGRAMME,ROOT))
        self.assertFalse(has_published_maps({**PROGRAMME,"mapsPath":None},ROOT))
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            maps=root/"education/telangana-history-geography/maps"
            maps.mkdir(parents=True)
            (maps/"index.html").write_text("test")
            (maps/"catalog.json").write_text('{"maps":[{"path":"districts/","published":true}]}')
            self.assertFalse(has_published_maps(PROGRAMME,root))
            (maps/"districts").mkdir();(maps/"districts/index.html").write_text("test")
            self.assertTrue(has_published_maps(PROGRAMME,root))
            (maps/"catalog.json").write_text('{"maps":[{"path":"districts/","published":false}]}')
            self.assertFalse(has_published_maps(PROGRAMME,root))
        page=(M.parent/"index.html").read_text()
        self.assertRegex(page,r'<div class="gg-study-toolbar gg-map-toolbar"><button[^>]+id="gg-sidebar-toggle"[^>]+>Hide study days</button><a class="gg-maps-link" href="maps/">Interactive Maps</a></div>')
        self.assertEqual(page.count('href="maps/">Interactive Maps'),1)
        self.assertNotIn('href="maps/">Interactive Maps',(ROOT/"education/dyeo/index.html").read_text())
        fallback=render_dashboard({**PROGRAMME,"enhancedNavigation":False},ROOT)
        self.assertIn('<div class="gg-study-toolbar gg-map-toolbar"><a class="gg-maps-link" href="maps/">Interactive Maps</a></div>',fallback)
        self.assertNotIn('id="gg-sidebar-toggle"',fallback)
        # The styling must travel with the generated HTML, even when the
        # browser still has the old shared navigation stylesheet cached.
        for generated in (page, fallback):
            self.assertEqual(generated.count('id="gg-map-toolbar-style"'),1)
            css=generated.split('<style id="gg-map-toolbar-style">',1)[1].split('</style>',1)[0]
            for requirement in ('.gg-study-toolbar.gg-map-toolbar', 'display: flex;',
                                'align-items: stretch;', 'flex-wrap: wrap;', 'gap: 10px;',
                                '.gg-map-toolbar > .gg-sidebar-toggle,',
                                '.gg-map-toolbar > .gg-maps-link {',
                                'min-height: 44px;', 'background: #694730;',
                                'color: #fff;', 'text-decoration: none;',
                                '.gg-map-toolbar > [hidden]', 'gap: 8px;',
                                ':focus-visible'):
                self.assertIn(requirement,css)
        self.assertNotIn('id="gg-map-toolbar-style"',(ROOT/"education/dyeo/index.html").read_text())

    def test_day_23_geographical_coordinates(self):
        data=json.loads((M.parent/"content/day-23.json").read_text())
        blocks={b["id"]:b for part in data["parts"] for sub in part["subsections"] for b in sub["blocks"]}
        expected=[
            ["Particular","Information"],
            ["Latitude range","15°46′ N to 19°47′ N"],
            ["Longitude range","77°16′ E to 81°43′ E"],
            ["Total geographical area","Approximately 1,12,077 km²"],
            ["Capital","Hyderabad"],
            ["Geographical region","Deccan Plateau"],
            ["Nature","Landlocked state"],
        ]
        self.assertEqual(blocks["d23-b22"]["rows"],expected)
        self.assertIn("Palamuru Rangareddy Lift Irrigation Scheme",blocks["d23-b23"]["text"])
        self.assertIn("Different official publications",blocks["d23-b23"]["text"])
        html=(M.parent/"day-23/index.html").read_text()
        self.assertIn("19°47′ N",html)
        self.assertIn("15°46′ N",html)
    def test_canonical_and_static_fallback(self):
        urls={x.text for x in ElementTree.parse(ROOT/"sitemap.xml").findall(".//{*}loc")}
        for path in (M,M/"districts"):
            url="https://www.gyangem.com/"+path.relative_to(ROOT).as_posix()+"/"
            self.assertIn(url,urls)
            self.assertIn(f'rel="canonical" href="{url}"',(path/"index.html").read_text())
        text=(M/"districts/index.html").read_text()
        self.assertIn("reconstructed",text)
        self.assertIn("Day 29",text);self.assertIn("Day 32",text)
        self.assertIn("Narayanpet",text); self.assertIn("Mulugu",text)

    def test_polygon_topology_and_state_coverage(self):
        try:
            from osgeo import ogr
        except ImportError:
            self.skipTest("Optional GDAL/GEOS GIS validation")
        def geometry(f):
            g=ogr.CreateGeometryFromJson(json.dumps(f["geometry"]))
            self.assertTrue(g.IsValid(), f["properties"]["name"])
            return g
        def geom_dict(fs):return {f["properties"]["name"]:geometry(f) for f in fs}
        def union(gs):
            m=ogr.Geometry(ogr.wkbMultiPolygon)
            for g in gs:
                if g.GetGeometryName()=="POLYGON":m.AddGeometry(g)
                else:
                    for i in range(g.GetGeometryCount()):m.AddGeometry(g.GetGeometryRef(i))
            return m.UnionCascaded()
        old,prior,current=(geom_dict(fs) for fs in layers())
        for parent,child in [("Jayashankar Bhupalapally","Mulugu"),("Mahabubnagar","Narayanpet")]:
            self.assertLess(prior[parent].SymDifference(current[parent].Union(current[child])).GetArea(),1e-8)
        for fs in (old,prior,current):
            area=sum(g.GetArea() for g in fs.values())
            footprint=union(fs.values())
            self.assertTrue(footprint.IsValid())
            self.assertLess(abs(area-footprint.GetArea()),1e-7)
        self.assertLess(union(prior.values()).SymDifference(union(current.values())).GetArea(),1e-8)

if __name__=="__main__":unittest.main()
