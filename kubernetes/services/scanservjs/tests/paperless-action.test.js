const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { test, after } = require('node:test');
const { actions } = require('../config.local.js');

const originalFetch = global.fetch;
const originalToken = process.env.PAPERLESS_API_TOKEN;
after(() => {
  global.fetch = originalFetch;
  if (originalToken === undefined) delete process.env.PAPERLESS_API_TOKEN;
  else process.env.PAPERLESS_API_TOKEN = originalToken;
});

test('uploads a file and reports Paperless failures', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'scanservjs-test-'));
  const filename = path.join(dir, 'scan.pdf');
  try {
    await fs.writeFile(filename, 'scan content');
    process.env.PAPERLESS_API_TOKEN = 'test-token';
    global.fetch = async (url, options) => {
      assert.equal(url, 'http://paperless-paperless-ngx.paperless.svc.cluster.local/api/documents/post_document/');
      assert.equal(options.method, 'POST');
      assert.equal(options.headers.Authorization, 'Token test-token');
      assert.equal(options.headers.Host, 'paperless-paperless-ngx');
      assert.equal(options.redirect, 'error');
      assert.ok(options.signal instanceof AbortSignal);
      const document = options.body.get('document');
      assert.equal(document.name, 'scan.pdf');
      assert.equal(await document.text(), 'scan content');
      return { ok: true, text: async () => 'accepted' };
    };
    assert.equal(await actions[0].execute({ fullname: filename }), 'accepted');

    global.fetch = async () => ({ ok: false, status: 403 });
    await assert.rejects(actions[0].execute({ fullname: filename }), /HTTP 403/);
    global.fetch = async () => { throw new Error('redirect rejected'); };
    await assert.rejects(actions[0].execute({ fullname: filename }), /redirect rejected/);
    await assert.rejects(actions[0].execute({ fullname: path.join(dir, 'missing.pdf') }));
  } finally {
    await fs.rm(dir, { recursive: true, force: true });
  }
});
