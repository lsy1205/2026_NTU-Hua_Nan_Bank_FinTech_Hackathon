/**
 * Test-only, dependency-free validator covering exactly the JSON Schema keywords
 * used by contracts/schemas/finflow.schema.json ($ref, type, const, enum, anyOf,
 * oneOf, properties, required, additionalProperties, items, min/maxItems,
 * min/maxLength, pattern, minimum/maximum, format date-time/uri).
 * Unknown keywords make the validator throw, so schema drift cannot pass silently.
 */
import schema from '@contracts/schemas/finflow.schema.json';

type Schema = Record<string, unknown>;
const root = schema as unknown as { $defs: Record<string, Schema> };

const SUPPORTED = new Set([
  '$ref', 'type', 'const', 'enum', 'anyOf', 'oneOf', 'properties', 'required', 'additionalProperties',
  'items', 'minItems', 'maxItems', 'minLength', 'maxLength', 'pattern', 'minimum', 'maximum', 'format',
  'description', 'title',
]);

function typeOf(v: unknown): string {
  if (v === null) return 'null';
  if (Array.isArray(v)) return 'array';
  if (typeof v === 'number') return Number.isInteger(v) ? 'integer' : 'number';
  return typeof v;
}

function check(node: Schema, value: unknown, path: string, errors: string[]): void {
  for (const key of Object.keys(node)) {
    if (!SUPPORTED.has(key)) throw new Error(`schemaValidator: unsupported keyword "${key}" at ${path}`);
  }
  if (typeof node.$ref === 'string') {
    const name = node.$ref.replace('#/$defs/', '');
    const def = root.$defs[name];
    if (!def) throw new Error(`unresolved $ref ${node.$ref}`);
    check(def, value, path, errors);
  }
  if ('const' in node && JSON.stringify(node.const) !== JSON.stringify(value)) {
    errors.push(`${path}: expected const ${JSON.stringify(node.const)}, got ${JSON.stringify(value)}`);
  }
  if (Array.isArray(node.enum) && !node.enum.some((e) => JSON.stringify(e) === JSON.stringify(value))) {
    errors.push(`${path}: ${JSON.stringify(value)} not in enum`);
  }
  if (node.type) {
    const types = Array.isArray(node.type) ? (node.type as string[]) : [node.type as string];
    const actual = typeOf(value);
    const ok = types.some((t) => t === actual || (t === 'number' && actual === 'integer'));
    if (!ok) {
      errors.push(`${path}: expected ${types.join('|')}, got ${actual}`);
      return;
    }
  }
  if (Array.isArray(node.anyOf)) {
    const ok = (node.anyOf as Schema[]).some((s) => {
      const e: string[] = [];
      check(s, value, path, e);
      return e.length === 0;
    });
    if (!ok) errors.push(`${path}: matches no anyOf branch`);
  }
  if (Array.isArray(node.oneOf)) {
    const passing = (node.oneOf as Schema[]).filter((s) => {
      const e: string[] = [];
      check(s, value, path, e);
      return e.length === 0;
    }).length;
    if (passing !== 1) errors.push(`${path}: matches ${passing} oneOf branches (need exactly 1)`);
  }
  const t = typeOf(value);
  if (t === 'string') {
    const s = value as string;
    if (typeof node.minLength === 'number' && s.length < node.minLength) errors.push(`${path}: shorter than ${node.minLength}`);
    if (typeof node.maxLength === 'number' && s.length > node.maxLength) errors.push(`${path}: longer than ${node.maxLength}`);
    if (typeof node.pattern === 'string' && !new RegExp(node.pattern, 'u').test(s)) errors.push(`${path}: does not match ${node.pattern}`);
    if (node.format === 'date-time' && !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$/.test(s)) {
      errors.push(`${path}: not RFC3339 date-time`);
    }
    if (node.format === 'uri' && !/^[a-z][a-z0-9+.-]*:/i.test(s)) errors.push(`${path}: not a uri`);
  }
  if (t === 'integer' || t === 'number') {
    const n = value as number;
    if (typeof node.minimum === 'number' && n < node.minimum) errors.push(`${path}: < ${node.minimum}`);
    if (typeof node.maximum === 'number' && n > node.maximum) errors.push(`${path}: > ${node.maximum}`);
  }
  if (t === 'array') {
    const arr = value as unknown[];
    if (typeof node.minItems === 'number' && arr.length < node.minItems) errors.push(`${path}: fewer than ${node.minItems} items`);
    if (typeof node.maxItems === 'number' && arr.length > node.maxItems) errors.push(`${path}: more than ${node.maxItems} items`);
    if (node.items) arr.forEach((item, i) => check(node.items as Schema, item, `${path}[${i}]`, errors));
  }
  if (t === 'object') {
    const obj = value as Record<string, unknown>;
    const props = (node.properties ?? {}) as Record<string, Schema>;
    for (const req of (node.required as string[] | undefined) ?? []) {
      if (!(req in obj)) errors.push(`${path}: missing required "${req}"`);
    }
    for (const [k, v] of Object.entries(obj)) {
      if (props[k]) check(props[k], v, `${path}.${k}`, errors);
      else if (node.additionalProperties === false) errors.push(`${path}: unexpected property "${k}"`);
    }
  }
}

export function validate(defName: string, value: unknown): string[] {
  const def = root.$defs[defName];
  if (!def) throw new Error(`unknown $def ${defName}`);
  const errors: string[] = [];
  check(def, value, defName, errors);
  return errors;
}

export function schemaDefs(): Record<string, Schema> {
  return root.$defs;
}
