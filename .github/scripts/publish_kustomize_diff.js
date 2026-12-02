const fs = require('fs');
const { randomUUID } = require('crypto');
const marker = '<!-- kustomize-diff -->';

function logReport(report, core) {
  if (!report.length) {
    core.info('No rendered Kustomize differences found.');
    return;
  }
  for (const { path, diff } of report) {
    const token = randomUUID();
    core.startGroup(path);
    // Treat workflow-command-like text in rendered manifests as plain output.
    process.stdout.write(`::stop-commands::${token}\n`);
    process.stdout.write(diff.endsWith('\n') ? diff : `${diff}\n`);
    process.stdout.write(`::${token}::\n`);
    core.endGroup();
  }
}

function formatReport(report, runUrl) {
  const limit = 55000;
  const notice = `\n\nSome diffs were truncated or omitted to fit the comment limit. [View the full diff in the Actions run](${runUrl}) under the **Publish diff** step.`;
  const escapeHtml = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  let body = `${marker}\n### Kustomize changes\n`;
  if (!report.length) body += '\nNo rendered Kustomize differences found.\n';
  let truncated = false;
  for (const { path, diff } of report) {
    // Bound each section while keeping its markup and code fence intact.
    let excerpt = diff;
    if (Buffer.byteLength(excerpt, 'utf8') > 48000) {
      excerpt = Buffer.from(excerpt, 'utf8').subarray(0, 48000).toString('utf8');
      truncated = true;
    }
    let fenceLength = 3;
    for (const match of excerpt.matchAll(/`+/g)) fenceLength = Math.max(fenceLength, match[0].length + 1);
    const fence = '`'.repeat(fenceLength);
    const section = `\n<details><summary>${escapeHtml(path)}</summary>\n\n${fence}diff\n${excerpt}\n${fence}\n</details>\n`;
    if (Buffer.byteLength(body + section + notice, 'utf8') > limit) {
      truncated = true;
      continue;
    }
    body += section;
  }
  if (truncated) body += notice;
  return body;
}

module.exports = async ({ github, context, core }) => {
  const report = JSON.parse(fs.readFileSync(process.env.REPORT_PATH, 'utf8'));
  logReport(report, core);
  const body = formatReport(report, process.env.RUN_URL);
  await core.summary.addRaw(body).write();
  if (process.env.CAN_COMMENT !== 'true') {
    core.notice('PR comment skipped because the token may be read-only; see the job summary.');
    return;
  }
  const { owner, repo } = context.repo;
  const issue_number = context.issue.number;
  const comments = await github.paginate(github.rest.issues.listComments, { owner, repo, issue_number });
  const existing = comments.find(c => c.user.login === 'github-actions[bot]' && c.body?.includes(marker));
  if (existing) {
    await github.rest.issues.updateComment({ owner, repo, comment_id: existing.id, body });
  } else {
    await github.rest.issues.createComment({ owner, repo, issue_number, body });
  }
};

module.exports.formatReport = formatReport;
module.exports.logReport = logReport;
