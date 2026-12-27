// 上游「AI 挂载 · 每技法设置」的字段表：{ 技法键: { fields: [{ name, type, options, default, … , needs }] } }。
// needs = 缺省口径下这一项是藏着的（showWhen 不成立、改了不起作用）时，拨哪一项能让它出来（{ 项: 值 }，至多两项）；找不到 = null。
import { TECHNIQUE_SETTINGS_SCHEMA, getTechniqueSettingsDefaults } from 'app/utils/techniqueMountSettings.js';

const choices = (field) => {
  if (Array.isArray(field.options)) { return field.options.map((o) => o.value); }
  if (field.type === 'switch') { return [0, 1, true, false]; }
  return field.type === 'number' ? [1, 2] : ['1', '2000-01-01'];
};

function shownBy(field, fields, defaults, depth = 0) {
  const shown = (d) => { try { return !!field.showWhen(d); } catch (error) { return false; } };
  const singles = fields.filter((f) => f !== field).flatMap((f) => choices(f).map((value) => ({ [f.name]: value })));
  const one = singles.find((patch) => shown({ ...defaults, ...patch }));
  if (one || depth) { return one || null; }
  for (const a of singles) { const b = singles.find((patch) => shown({ ...defaults, ...a, ...patch })); if (b) { return { ...a, ...b }; } }
  return null;
}

export default async function run() {
  const out = {};
  for (const [key, schema] of Object.entries(TECHNIQUE_SETTINGS_SCHEMA)) {
    let defaults = {};
    try { defaults = getTechniqueSettingsDefaults(key); } catch (error) { defaults = {}; }
    const fields = (schema.fields || []).map((field) => {
      const plain = JSON.parse(JSON.stringify(field, (name, value) => (typeof value === 'function' ? `ƒ ${name}` : value)));
      const hidden = typeof field.showWhen === 'function' && (() => { try { return !field.showWhen(defaults); } catch (error) { return true; } })();
      return hidden ? { ...plain, needs: shownBy(field, schema.fields, defaults) } : plain;
    });
    out[key] = { fields, defaults };
  }
  return out;
}
