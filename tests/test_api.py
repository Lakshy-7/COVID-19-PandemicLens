import pytest


@pytest.mark.parametrize("url", [
    "/", "/css/styles.css", "/js/app.js", "/vendor/echarts.min.js", "/data/world.geo.json",
    "/api/health", "/api/overview", "/api/countries", "/api/fields", "/api/quality",
    "/api/countries/India/series?window=14", "/api/countries/India/export",
    "/api/compare?country=India&country=Brazil", "/api/compare?country=India&since=100&mode=cumulative",
    "/api/clusters", "/api/clusters?k=4", "/api/socio/scatter?log_x=true&method=spearman",
    "/api/socio/correlations", "/api/socio/drivers?target=cfr",
])
def test_endpoint_ok(client, url):
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("url, status", [
    ("/api/countries/Atlantis/series", 404),
    ("/api/countries/India/series?window=0", 422),
    ("/api/compare", 422),
    ("/api/compare?country=Atlantis", 404),
    ("/api/compare?" + "&".join(f"country={c}" for c in
                                ["India", "Brazil", "Peru", "Chile", "Iran", "Iraq", "Italy", "Spain", "France"]), 422),
    ("/api/forecast?country=India&horizon=99", 422),
    ("/api/forecast?country=India&model=magic", 422),
    ("/api/forecast?country=Holy%20See", 422),
    ("/api/clusters?k=1", 422),
    ("/api/socio/scatter?x=nope", 422),
])
def test_bad_input_is_rejected(client, url, status):
    response = client.get(url)
    assert response.status_code == status
    assert response.json()["detail"]


def test_series_is_consistent(client):
    body = client.get("/api/countries/India/series").json()
    series = body["series"]
    assert len(series["dates"]) == len(series["confirmed"])
    assert series["confirmed"][-1] == body["summary"]["confirmed"]


def test_per_million(client):
    raw = client.get("/api/compare?country=India&mode=cumulative&per_million=false").json()
    scaled = client.get("/api/compare?country=India&mode=cumulative&per_million=true").json()
    population = next(c for c in client.get("/api/countries").json() if c["country"] == "India")["population"]
    assert scaled["series"][0]["values"][-1] == pytest.approx(raw["series"][0]["values"][-1] / population * 1e6, rel=1e-4)


def test_csv_export(client):
    response = client.get("/api/countries/United%20States/export")
    assert response.headers["content-type"].startswith("text/csv")
    assert response.text.splitlines()[0].startswith("date,confirmed")


def test_clusters_cover_each_country_once(client):
    body = client.get("/api/clusters?k=3").json()
    names = [n for c in body["clusters"] for n in c["countries"]]
    assert len(names) == len(set(names)) == len(body["points"])


def test_replication_is_close_to_reference(client):
    rows = client.get("/api/socio/correlations").json()["replication"]
    assert all(abs(r["difference"]) < 0.15 and r["ours"] * r["reference"] > 0 for r in rows)


@pytest.mark.parametrize("method", ["pearson", "spearman"])
def test_every_scatter_combination(client, method):
    """Includes log scale on indicators that contain zeros (for example Singapore's rural share)."""
    fields = client.get("/api/fields").json()
    for x in fields["socio"]:
        for y in fields["outcomes"]:
            for log_x in ("true", "false"):
                url = f"/api/socio/scatter?x={x}&y={y}&log_x={log_x}&method={method}&min_cases=0"
                assert client.get(url).status_code == 200, url
