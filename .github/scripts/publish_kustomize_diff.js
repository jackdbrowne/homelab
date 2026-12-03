const fs = require('fs');
const { randomUUID } = require('crypto');
const marker = '<!-- kustomize-diff -->';
const escapeHtml = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

function formatSection(path, diff) {
  let fenceLength = 3;
  for (const match of diff.matchAll(/`+/g)) fenceLength = Math.max(fenceLength, match[0].length + 1);
  const fence = '`'.repeat(fenceLength);
  return `\n<details><summary>${escapeHtml(path)}</summary>\n\n${fence}diff\n${diff}\n${fence}\n</details>\n`;
}

function formatSummary(report) {
  let body = '### Kustomize changes\n';
  if (!report.length) return `${body}\nNo rendered Kustomize differences found.\n`;
  for (const { path, diff } of report) body += formatSection(path, diff);
  // GitHub rejects summaries larger than 1 MiB per step; leave room for a newline.
  if (Buffer.byteLength(body, 'utf8') > 1048000) {
    return '### Kustomize changes\n\nThe full diff exceeds GitHub’s job summary limit. Open the **Publish diff** step logs to view it.\n';
  }
  return body;
}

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
  const notice = `\n\nSome diffs were truncated or omitted to fit the comment limit. [View the full diff in the Actions run summary](${runUrl}).`;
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
    const section = formatSection(path, excerpt);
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
  await core.summary.addRaw(formatSummary(report)).write();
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
module.exports.formatSummary = formatSummary;
module.exports.logReport = logReport;
