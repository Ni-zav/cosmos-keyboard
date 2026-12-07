#!/usr/bin/env node
/**
 * Local Cosmos 3D collision & geometry checker.
 * Runs the EXACT same validation pipeline as Cosmos's browser app (App.svelte + worker/api.ts):
 *   setBottomZ -> newFullGeometry -> checkConfig + keycapIntersections + partIntersections + socketIntersections.
 */
import path from 'path';
import { fileURLToPath } from 'url';
import { createRequire } from 'module';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const cosmosDir = path.resolve(__dirname, '../vendor/Cosmos-Keyboards');

const arg = process.argv[2];
if (!arg) {
  console.error('Usage: node scripts/cosmos_check.mjs <cm:... hash or full URL>');
  process.exit(2);
}
const hash = arg.includes('#') ? arg.split('#')[1] : arg;
const b64 = hash.startsWith('cm:') ? hash.slice(3) : hash;

process.chdir(cosmosDir);
const require = createRequire(path.join(cosmosDir, 'package.json'));
const { createServer } = require('vite');

const vite = await createServer({
  root: cosmosDir,
  server: { middlewareMode: true },
  appType: 'custom',
  logLevel: 'error',
});

let exitCode = 1;
try {
  const { decodeConfigIdk } = await vite.ssrLoadModule('/src/lib/worker/config.serialize.ts');
  const { fromCosmosConfig } = await vite.ssrLoadModule('/src/lib/worker/config.cosmos.ts');
  const { setBottomZ, newFullGeometry } = await vite.ssrLoadModule('/src/lib/worker/config.ts');
  const { checkConfig, keycapIntersections, partIntersections, socketIntersections } = await vite.ssrLoadModule('/src/lib/worker/check.ts');
  const { ITriangle, TriType } = await vite.ssrLoadModule('/src/lib/loaders/simplekeys.ts');

  const cosmos = decodeConfigIdk(b64);
  const full = fromCosmosConfig(cosmos);
  setBottomZ(full, false);
  const geos = newFullGeometry(full);

  const report = { sides: {}, total_issues: 0, total_keys: 0 };
  const activeSides = Object.keys(full).filter((k) => full[k]);
  if (activeSides.length === 0) {
    throw new Error('Decoded config produced zero keyboard sides');
  }

  for (const side of activeSides) {
    const conf = full[side];
    const geo = geos[side];
    if (!geo) {
      throw new Error(`Missing computed geometry for side '${side}'`);
    }

    const errs = [...checkConfig(conf, geo, true, side)];
    const trsfs3d = geo.keyHolesTrsfs;
    const { botReinf, topReinf } = geo.reinforcedTriangles;
    const toTris = (r) =>
      r.triangles.map(([a, b, c]) =>
        new ITriangle(r.allPts[a].origin(), r.allPts[b].origin(), r.allPts[c].origin(), TriType.WEB, -1)
      );
    const tris = [...toTris(topReinf), ...toTris(botReinf)];
    for (const e of keycapIntersections(conf, trsfs3d, tris, side)) errs.push(e);
    for (const e of partIntersections(conf, trsfs3d, side)) errs.push(e);
    for (const e of socketIntersections(conf, trsfs3d, geo.allKeyCriticalPoints, tris, side)) errs.push(e);

    const counts = {};
    for (const e of errs) {
      const wall = e.i < 0 || e.j < 0 ? ':wall' : '';
      const k = e.type + (e.what ? `:${e.what}` : '') + wall;
      counts[k] = (counts[k] || 0) + 1;
    }
    report.sides[side] = { keys: conf.keys.length, issues: errs.length, breakdown: counts };
    report.total_issues += errs.length;
    report.total_keys += conf.keys.length;
  }

  if (report.total_keys <= 0) {
    throw new Error('Decoded config contains zero keys');
  }

  console.log(JSON.stringify(report, null, 2));
  exitCode = report.total_issues === 0 ? 0 : 1;
} catch (err) {
  console.error(JSON.stringify({ error: err instanceof Error ? err.message : String(err) }));
  exitCode = 2;
} finally {
  await vite.close();
}
process.exit(exitCode);
