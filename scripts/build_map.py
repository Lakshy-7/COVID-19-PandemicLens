"""Rebuild frontend/data/world.geo.json from the npm package world-atlas.

Only needed to regenerate the map. Requires Node.js:

    npm install world-atlas@2 topojson-client@3
    python scripts/build_map.py
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = """
const fs = require('fs');
const { feature } = require('topojson-client');
const topo = require('world-atlas/countries-50m.json');
const geo = feature(topo, topo.objects.countries);
const round = c => Array.isArray(c[0]) ? c.map(round) : c.map(v => Math.round(v * 100) / 100);
// Keep rings that cross the 180th meridian in one piece, otherwise they draw as streaks.
const unwrap = ring => {
  const xs = ring.map(p => p[0]);
  return Math.max(...xs) - Math.min(...xs) > 180 ? ring.map(([x, y]) => [x < 0 ? x + 360 : x, y]) : ring;
};
const fix = c => typeof c[0][0] === 'number' ? unwrap(c) : c.map(fix);
geo.features = geo.features.filter(f => f.properties.name !== 'Antarctica').map(f => ({
  type: 'Feature',
  properties: { name: f.id ? String(f.id).padStart(3, '0') : f.properties.name, label: f.properties.name },
  geometry: { type: f.geometry.type, coordinates: round(fix(f.geometry.coordinates)) }
}));
fs.writeFileSync(process.argv[1], JSON.stringify(geo));
"""
subprocess.run(["node", "-e", SCRIPT, str(ROOT / "frontend" / "data" / "world.geo.json")], check=True)
