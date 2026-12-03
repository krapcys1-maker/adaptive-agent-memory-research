#!/usr/bin/env node
// CPU-only, independent audit of published paired outcome tables (Refs #169).
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import { isDeepStrictEqual, parseArgs } from 'node:util';

const sha = (bytes, algorithm = 'sha256') => createHash(algorithm).update(bytes).digest('hex');
const decode = bytes => new TextDecoder('utf-8', { fatal: true }).decode(bytes);
function requireThat(condition, message) {
  if (!condition) throw new Error(message);
}

export function records(text) {
  // Character-by-character decoder, including quoted commas, newlines and doubled quotes.
  const table = [];
  let row = [], field = '', mode = 'start';
  const pushField = () => { row.push(field); field = ''; mode = 'start'; };
  const pushRow = () => {
    if (row.length || field || mode !== 'start') {
      pushField();
      table.push(row);
      row = [];
    }
  };
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (mode === 'quoted') {
      if (ch !== '"') field += ch;
      else if (text[i + 1] === '"') { field += '"'; i++; }
      else mode = 'closed';
      continue;
    }
    if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && text[i + 1] === '\n') i++;
      pushRow();
    } else if (ch === ',') pushField();
    else {
      requireThat(mode !== 'closed', 'Unexpected content after quoted field');
      if (ch === '"' && mode === 'start') mode = 'quoted';
      else { field += ch; mode = 'plain'; }
    }
  }
  requireThat(mode !== 'quoted', 'Unterminated quoted field');
  pushRow();
  const header = table.shift() ?? [];
  requireThat(new Set(header).size === header.length, 'Duplicate column');
  requireThat(['unit', 'arm', 'seed', 'solved'].every(k => header.includes(k)), 'Missing column');
  return table.map(values => {
    requireThat(values.length === header.length, 'Malformed CSV row');
    return Object.fromEntries(header.map((name, i) => [name, values[i]]));
  });
}

function selected(input, seed, cycle, arms) {
  const values = new Map(arms.map(arm => [arm, new Map()]));
  const cycles = new Set();
  for (const row of input) {
    if (row.seed !== seed || !values.has(row.arm) || (cycle !== undefined && cycle !== row.cycle)) continue;
    if (Object.hasOwn(row, 'cycle')) {
      requireThat(row.cycle.trim() !== '', 'Missing cycle');
      cycles.add(row.cycle);
    }
    requireThat(row.unit.trim() && (row.solved === '0' || row.solved === '1'), 'Invalid unit or binary outcome');
    requireThat(!Object.hasOwn(row, 'error') || row.error === '0', 'Selected episode has an error');
    const target = values.get(row.arm);
    requireThat(!target.has(row.unit), 'Duplicate unit');
    target.set(row.unit, Number(row.solved));
  }
  requireThat(cycles.size <= 1, 'Multiple cycles selected');
  requireThat([...values.values()].every(group => group.size > 0), 'Selected arm has no rows');
  return { arms: [...values.values()], cycle: [...cycles][0] };
}

function cohort(ids) {
  requireThat(Array.isArray(ids) && ids.length && ids.every(id => typeof id === 'string' && id.trim()),
    'Invalid cohort manifest');
  const unique = new Set(ids);
  requireThat(unique.size === ids.length, 'Duplicate cohort unit');
  return unique;
}

export function evaluate(primary, repeat, settings) {
  const { baseline, candidate, seed, repeatSeed, cycle, repeatCycle, expected, config, repeatConfig } = settings;
  requireThat(baseline && candidate && baseline !== candidate, 'Choose distinct arms');
  if (repeat) requireThat(seed !== repeatSeed, 'Repeat must have a different seed');
  const first = selected(primary, seed, cycle, [baseline, candidate]);
  const second = repeat && selected(repeat, repeatSeed, repeatCycle, [baseline, candidate]);
  if (second && first.cycle !== undefined && second.cycle !== undefined) {
    requireThat(first.cycle === second.cycle, 'Runs have incompatible cycles');
  }
  if (second && config !== undefined && repeatConfig !== undefined) {
    requireThat(isDeepStrictEqual(config, repeatConfig), 'Runs have incompatible configurations');
  }
  const arms = first.arms.concat(second ? second.arms : []);
  const units = expected === undefined ? new Set(arms[0].keys()) : cohort(expected);
  for (const arm of arms) {
    requireThat(units.size === arm.size && [...units].every(unit => arm.has(unit)), 'Unit cohort differs');
  }

  const labels = ['both_unsolved', 'gain', 'loss', 'both_solved'];
  const counts = Object.fromEntries(labels.map(label => [label, 0]));
  const repeat_counts = second ? {
    baseline_seed_flip: 0, candidate_seed_flip: 0, any_seed_flip: 0,
    gain_with_seed_flip: 0, loss_with_seed_flip: 0, gain_both_seeds: 0, loss_both_seeds: 0
  } : null;
  const rows = [...units].sort().map(unit => {
    const [a, b, c, d] = arms.map(group => group.get(unit));
    const outcome = labels[2 * a + b];
    counts[outcome]++;
    const row = { unit, baseline: a, candidate: b, outcome };
    if (second) {
      const firstFlip = a ^ c, secondFlip = b ^ d, either = firstFlip | secondFlip;
      repeat_counts.baseline_seed_flip += firstFlip;
      repeat_counts.candidate_seed_flip += secondFlip;
      repeat_counts.any_seed_flip += either;
      const delta = b - a, repeated = d - c;
      if (delta !== 0) {
        const direction = delta > 0 ? 'gain' : 'loss';
        repeat_counts[direction + '_with_seed_flip'] += either;
        repeat_counts[direction + '_both_seeds'] += Number(delta === repeated);
      }
      Object.assign(row, { repeat_baseline: c, repeat_candidate: d, baseline_seed_disagrees: firstFlip,
        candidate_seed_disagrees: secondFlip, any_seed_disagrees: either });
    }
    return row;
  });
  return { n: rows.length, counts, net_difference: (counts.gain - counts.loss) / rows.length, repeat_counts, rows };
}

export const V6 = 'data/lab/autolab-alfworld-ladder-r4-v6/';
export const SEED1 = 'data/lab/side-runs-2026-11/v6-seed1.csv';
function blob(bytes) {
  return sha(Buffer.concat([Buffer.from('blob ' + bytes.length + '\0'), bytes]), 'sha1');
}

export function reference(root) {
  const read = path => readFileSync(resolve(root, path));
  const readPinned = (path, expected) => {
    const bytes = read(path);
    requireThat(blob(bytes) === expected, 'Unexpected Git blob: ' + path);
    return { bytes, git_blob: expected, sha256: sha(bytes) };
  };
  const primary = readPinned(V6 + 'per_unit.csv', '44d08d069f9d0fe687fedaaa032793700b805bd4');
  const repeat = readPinned(SEED1, '1054a782c9048234ee9fe463fe293e9e37ddc84e');
  const manifest = readPinned(V6 + 'knowledge.jsonl', '977f413ed0f5fdb3805ef6271d67293ac26b09ba');
  const run = decode(manifest.bytes).trimEnd().split('\n').map(line => JSON.parse(line))
    .find(item => item.id === 'run:ce59d37333f8a5f6');
  const expected = run.payload.units;
  const pool = read('tools/alfworld_ladder/v6/data/units.json');
  requireThat(sha(pool) === '5c4b594aa6e389db14316cd2a0d533428111542cc7ec16a8c8d37d58c40ea78e', 'Unexpected task pool');
  const eligible = cohort(JSON.parse(decode(pool)).map(task =>
    sha('alfworld-ladder-r4-v6|' + task).slice(0, 10) + '~' + task));
  requireThat(expected.length === 300 && eligible.size === 360 && expected.every(id => eligible.has(id)),
    'Unexpected measured cohort or eligible pool');
  const a = records(decode(primary.bytes)), b = records(decode(repeat.bytes));
  requireThat(a.length === 1500 && b.length === 600, 'Unexpected input row count');
  for (const arm of run.payload.arms) {
    const matching = a.filter(row => row.arm === arm && row.seed === '0' && row.cycle === '1');
    requireThat(matching.length === expected.length &&
      isDeepStrictEqual(cohort(matching.map(row => row.unit)), cohort(expected)) &&
      matching.every(row => ['0', '1'].includes(row.solved) && row.error === '0'),
    'V6 arm does not match the published run manifest: ' + arm);
  }
  const result = evaluate(a, b, { baseline: 'placebo', candidate: 'retrieved_task',
    seed: '0', cycle: '1', repeatSeed: '1', expected });
  const expectedRepeats = [62, 76, 122, 36, 24, 36, 9];
  requireThat(result.n === 300 && result.counts.gain === 72 && result.counts.loss === 33 &&
    result.counts.both_solved === 110 && result.counts.both_unsolved === 85 &&
    result.net_difference === 0.130 && isDeepStrictEqual(Object.values(result.repeat_counts), expectedRepeats),
  'Published reference arithmetic differs');
  const describe = ({ git_blob, sha256 }, row_count) => ({ git_blob, sha256, row_count });
  return { ...result, sources: { primary: describe(primary, a.length), repeat: describe(repeat, b.length),
    manifest: { git_blob: manifest.git_blob, sha256: manifest.sha256, record_id: run.id,
      expected_units: expected.length, eligible_pool: eligible.size, eligible_not_measured: eligible.size - expected.length } } };
}

// Validate JSON syntax, then check decoded keys in their containing object.
// JSON.parse alone silently keeps the last duplicate key.
function parseUniqueJSON(text) {
  const value = JSON.parse(text, (_key, item) => {
    requireThat(typeof item !== 'number' || Number.isFinite(item), 'Nonfinite JSON number');
    return item;
  });
  const tokens = text.match(/"(?:\\.|[^"\\])*"|[{}\[\]:]/gs) ?? [];
  const stack = [];
  for (let i = 0; i < tokens.length; i++) {
    const token = tokens[i];
    if (token === '{') stack.push(new Set());
    else if (token === '[') stack.push(null);
    else if (token === '}' || token === ']') stack.pop();
    else if (token[0] === '"' && tokens[i + 1] === ':') {
      const keys = stack.at(-1), key = JSON.parse(token);
      requireThat(keys instanceof Set && !keys.has(key), 'Duplicate configuration key');
      keys.add(key);
    }
  }
  return value;
}

function main() {
  const strings = ['baseline', 'candidate', 'seed', 'cycle', 'repeat-seed', 'repeat-cycle',
    'manifest', 'config', 'repeat-config'];
  const { values, positionals } = parseArgs({ allowPositionals: true, options: {
    reference: { type: 'boolean' }, ...Object.fromEntries(strings.map(key => [key, { type: 'string' }]))
  } });
  if (values.reference) {
    requireThat(positionals.length <= 1 && Object.keys(values).length === 1, 'Usage: --reference [ROOT]');
    return reference(positionals[0] ?? '.');
  }
  requireThat(positionals.length >= 1 && positionals.length <= 2, 'Supply primary and optional repeat CSV');
  const [a, b] = positionals.map(path => records(decode(readFileSync(path))));
  const json = key => values[key] === undefined ? undefined : parseUniqueJSON(decode(readFileSync(values[key])));
  const config = json('config'), repeatConfig = json('repeat-config');
  for (const item of [config, repeatConfig]) {
    requireThat(item === undefined || (item && typeof item === 'object' && !Array.isArray(item) && Object.keys(item).length),
      'Invalid configuration');
  }
  return evaluate(a, b, { baseline: values.baseline, candidate: values.candidate,
    seed: values.seed ?? '0', repeatSeed: values['repeat-seed'] ?? '1',
    cycle: values.cycle, repeatCycle: values['repeat-cycle'], expected: json('manifest'), config, repeatConfig });
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { console.log(JSON.stringify(main(), null, 2)); }
  catch (error) { console.error(error.message); process.exitCode = 2; }
}
