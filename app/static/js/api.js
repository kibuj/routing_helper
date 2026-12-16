export class ApiError extends Error {
  constructor(errors) { super(errors.map(e => e.message).join('; ')); this.errors = errors; }
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

export async function call(path, opts = {}) {
  const init = { method: opts.method || 'GET', headers: {} };
  if (opts.form) { init.method = opts.method || 'POST'; init.body = opts.form; }
  else if (opts.body !== undefined) {
    init.method = opts.method || 'POST';
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(opts.body);
  }
  let r;
  try { r = await fetch(path, init); } catch { throw new ApiError([{ field: '', message: 'Немає зв’язку із сервером' }]); }
  let data = null;
  try { data = await r.json(); } catch { /* тіло не JSON */ }
  if (!r.ok) throw new ApiError(data?.errors || [{ field: '', message: data?.detail || `Помилка сервера (${r.status})` }]);
  return data;
}

/** Довгі розрахунки: запуск у фоні й опитування прогресу. */
export async function runJob(path, body, onProgress) {
  const start = await call(path, { body: { ...body, background: true } });
  for (;;) {
    const j = await call('/api/jobs/' + start.job_id);
    onProgress?.(j.done, j.total);
    if (j.status === 'done') return j.result;
    if (j.status === 'error') throw new ApiError(j.error.errors);
    await sleep(120);
  }
}
