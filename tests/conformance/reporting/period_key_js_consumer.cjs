const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const {
  redactedReportingSourceRequestV1,
  redactedReportingSourceResultV1,
  validateReportingRevisionSequenceV1,
} = require(require.resolve('@adcp/sdk/reporting/source', { paths: [path.resolve(process.env.ADCP_JS_SDK_DIR)] }));

const pythonManifests = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const oldKey = pythonManifests[0].period.period_key;
const currentKey = process.argv[3];
assert.equal(pythonManifests[1].period.period_key, oldKey);

const manifestFor = (source, index, key) => {
  const request = redactedReportingSourceRequestV1({ sourceExecutionKey: `upgrade-execution-${index}` });
  const period = source.period;
  const adapted = {
    ...request,
    period: {
      ...request.period,
      periodKey: key,
      sourceLocalDate: period.source_local_date,
      start: new Date(period.start).toISOString(),
      end: new Date(period.end).toISOString(),
      sourceTimezone: period.source_timezone,
      sourceReadCutoffAt: new Date(period.source_read_cutoff_at).toISOString(),
    },
  };
  return redactedReportingSourceResultV1('basic', adapted).manifest;
};

const first = manifestFor(pythonManifests[0], 1, oldKey);
const second = manifestFor(pythonManifests[1], 2, oldKey);
assert.equal(validateReportingRevisionSequenceV1([first, second]).length, 2);
const divergent = manifestFor(pythonManifests[1], 3, currentKey);
assert.throws(
  () => validateReportingRevisionSequenceV1([first, divergent]),
  error => error.code === 'REVISION_SEQUENCE_INVALID',
);
process.stdout.write(JSON.stringify({ oldKey, currentKey, accepted: 2, divergentRejected: true }));
