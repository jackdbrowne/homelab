const fs = require('fs/promises');
const path = require('path');

module.exports = {
  actions: [
    {
      name: 'Send to Paperless',
      async execute(fileInfo) {
        const data = new FormData();
        const filename = path.basename(fileInfo.fullname);
        data.append('document', new Blob([await fs.readFile(fileInfo.fullname)]), filename);
        const response = await fetch('http://paperless-paperless-ngx.paperless.svc.cluster.local/api/documents/post_document/', {
          method: 'POST',
          headers: {
            Authorization: `Token ${process.env.PAPERLESS_API_TOKEN}`,
            Host: 'paperless-paperless-ngx',
          },
          body: data,
        });
        if (!response.ok) {
          throw new Error(`Paperless upload failed (HTTP ${response.status})`);
        }
        return await response.text();
      },
    },
  ],
};
