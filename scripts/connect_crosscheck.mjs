// Cross-check: SynthMate's real `@synthmate/connect` client against a running MusicLens gateway.
//
// SynthMate is only read (imported from its folder), never modified. Requires Node 24+ and MusicLens running:
//   node --experimental-transform-types scripts/connect_crosscheck.mjs [path/to/SynthMate] [http://127.0.0.1:8765]
//
// It pairs with a code created through the MusicLens interface API, opens a live session, sends the snapshot,
// the manifest and note events, receives a command from MusicLens and answers it, finalizes, and then checks on the
// MusicLens side that the project, its revision, the events and the confirmed command really exist.
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const synthmate = path.resolve(process.argv[2] ?? path.join(import.meta.dirname, '..', '..', 'SynthMate'));
const base = (process.argv[3] ?? 'http://127.0.0.1:8765').replace(/\/+$/, '');
const load = (relative) => import(pathToFileURL(path.join(synthmate, 'packages', 'connect', relative)).href);

const { ConnectClient } = await load('src/client.ts');
const { CommandRegistry } = await load('src/commands.ts');
const { buildManifest } = await load('src/manifest.ts');
const { buildSnapshot } = await load('src/snapshot-builder.ts');
const { MemoryOutboxStore } = await load('src/outbox.ts');
const { WebGateway } = await load('src/web-transport.ts');
const { fixtureInput } = await load('test/support/fixture.ts');

const failures = [];
const check = (ok, label) => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${label}`);
  if (!ok) failures.push(label);
};
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function local(method, route, body) {
  const token = (await (await fetch(`${base}/api/v1/token`)).json()).token;
  const response = await fetch(`${base}/api/v1${route}`, {
    method,
    headers: { 'x-musiclens-token': token, 'content-type': 'application/json' },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  return response.json();
}

const permissions = ['read.structure', 'capture.events', 'control.playback', 'experiment.temporary'];
const granted = new Set(permissions);
const played = [];
let revision = 7;
const registry = new CommandRegistry({ project: () => ({ id: 'proj-fixture', revision }), granted: () => granted });
registry.bind('transport.play', () => (played.push('play'), 'playing'));
const gateway = new WebGateway({ baseUrl: base });
const client = new ConnectClient({
  gateway,
  sockets: gateway,
  registry,
  app: { name: 'SynthMate', version: 'crosscheck' },
  clientId: 'synthmate-crosscheck',
  capabilities: () => ({
    supported: [{ id: 'snapshot', version: '1.0.0' }, { id: 'events.live', version: '1.0.0' }],
    unsupported: [{ id: 'transport.loop', reason: 'The Línea has no loop region to command.' }],
    commands: registry.available,
    captureProfiles: ['symbolic', 'standard', 'deep'],
    audioFormats: ['wav-pcm16'],
    ppq: 960,
  }),
  project: () => ({ id: 'proj-fixture', name: 'Fixture project', revision }),
  snapshot: (scope) => ({
    scope,
    snapshot: buildSnapshot(fixtureInput({ scope })),
    manifest: buildManifest({ name: 'SynthMate', version: 'crosscheck' }),
  }),
  manifestVersion: () => 'crosscheck',
  outboxStore: new MemoryOutboxStore(),
  onLog: (level, message) => level !== 'debug' && console.log(`  [synthmate ${level}] ${message}`),
});

check(await client.probe(), 'health: MusicLens answers');
const code = (await local('POST', '/connect/pairing-code', { permissions })).code;
await client.pair(code, permissions, 'http://localhost:9000');
check([...client.permissions].sort().join() === [...permissions].sort().join(), 'pair: permissions granted');

await client.start({ mode: 'live', profile: 'symbolic' });
await sleep(500);
check(client.state === 'connected' || client.state === 'capturing', `socket: handshake done (${client.state})`);

const ack = await client.sendSnapshot({ kind: 'project' });
check(ack.accepted, `snapshot: accepted (revision ${ack.revision})`);
for (let n = 1; n <= 20; n++) {
  client.pushEvent({ id: `n${n}`, kind: 'note', audioTimeMs: n * 100, pitch: 60 + (n % 12), cents: 0, velocity: 90,
    origin: 'user', phase: 'complete', tick: n * 480, durationTicks: 400 });
}
await sleep(1500);

const overview = await local('GET', '/connect');
const link = overview.links.find((item) => item.nativeId === 'proj-fixture');
check(Boolean(link), 'MusicLens sees the live link');
const outcome = await local('POST', '/connect/commands', { command: 'transport.play', params: {}, sessionId: link?.sessionId });
check(outcome.status === 'executed' && played.includes('play'), `command: executed only after SynthMate ran it (${outcome.status})`);
const refused = await local('POST', '/connect/commands', { command: 'experiment.commit', params: { experimentId: 'x', as: 'apply' }, sessionId: link?.sessionId });
check(refused.status === 'rejected', `command without permission: rejected (${refused.reason})`);

const final = await client.finalize();
check(Boolean(final.openUrl), `finalize: MusicLens returns where to open it (${final.openUrl})`);
const projectId = final.openUrl?.split('/').pop();
const native = projectId ? await local('GET', `/connect/projects/${projectId}`) : null;
check(native?.latestRevision === ack.revision, 'MusicLens keeps the revision');
check((native?.timeline?.tracks ?? []).length > 0, 'native timeline has layers with notes');
await client.stop();

console.log(failures.length ? `\n${failures.length} checks failed` : '\nAll checks passed');
process.exit(failures.length ? 1 : 0);
