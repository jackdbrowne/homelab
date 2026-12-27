const { openAsBlob } = require('fs');
const http = require('http');
const path = require('path');
const { Readable } = require('stream');
const { pipeline } = require('stream/promises');

module.exports = {
  actions: [
    {
      name: 'Send to Paperless',
      async execute(fileInfo) {
        const data = new FormData();
        const filename = path.basename(fileInfo.fullname);
        data.append('document', await openAsBlob(fileInfo.fullname), filename);
        const body = new Response(data);
        const request = http.request({
          hostname: 'paperless-paperless-ngx.paperless.svc.cluster.local',
          path: '/api/documents/post_document/',
          method: 'POST',
          signal: AbortSignal.timeout(120000),
          headers: {
            Authorization: `Token ${process.env.PAPERLESS_API_TOKEN}`,
            Host: 'paperless-paperless-ngx',
            'Content-Type': body.headers.get('content-type'),
          },
        });
        const response = new Promise((resolve, reject) => {
          request.once('error', reject);
          request.once('response', (res) => {
            res.resume();
            res.once('error', reject);
            res.once('end', () => {
              if (res.statusCode < 200 || res.statusCode >= 300) {
                reject(new Error(`Paperless upload failed (HTTP ${res.statusCode})`));
              } else {
                resolve();
              }
            });
          });
        });
        await Promise.all([pipeline(Readable.fromWeb(body.body), request), response]);
      },
    },
  ],
};
