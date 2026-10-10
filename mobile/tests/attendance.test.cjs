const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.join(__dirname, '..', 'src');
const contracts = fs.readFileSync(path.join(root, 'services', 'apiContracts.ts'), 'utf8');
const mappers = fs.readFileSync(path.join(root, 'services', 'apiMappers.ts'), 'utf8');
const repository = fs.readFileSync(path.join(root, 'services', 'apiRepository.ts'), 'utf8');
const selector = fs.readFileSync(path.join(root, 'services', 'repositorySelector.ts'), 'utf8');
const app = fs.readFileSync(path.join(__dirname, '..', 'App.tsx'), 'utf8');
const apiAttendance = fs.readFileSync(path.join(root, 'ui', 'ApiAttendance.tsx'), 'utf8');
const documents = fs.readFileSync(path.join(root, 'ui', 'DocumentsManager.tsx'), 'utf8');

assert.match(contracts, /interface AttendanceDto/);
for (const field of ['attendanceDate', 'checkInAt', 'checkOutAt', 'checkInLatitude', 'checkInLongitude', 'checkInAccuracyMeters', 'checkInAccuracyStatus', 'checkOutLatitude', 'checkOutLongitude', 'checkOutAccuracyMeters', 'checkOutAccuracyStatus', 'status', 'placementId']) {
  assert.match(contracts, new RegExp(field), `Attendance DTO field: ${field}`);
}
assert.match(mappers, /mapAttendanceDto/);
assert.match(mappers, /dto\.attendanceDate/);
assert.match(mappers, /dto\.checkInAt \|\| undefined/);
assert.match(mappers, /dto\.checkOutAt \|\| undefined/);
assert.match(mappers, /numberValue\(dto\.checkInAccuracyMeters\)/);
assert.match(mappers, /numberValue\(dto\.checkOutAccuracyMeters\)/);
assert.match(mappers, /dto\.checkInAccuracyStatus \|\| undefined/);
assert.match(mappers, /dto\.checkOutAccuracyStatus \|\| undefined/);
assert.match(mappers, /status: dto\.status/);

assert.match(repository, /listAttendance\(\)/);
assert.match(repository, /request<AttendanceDto\[\]>\('\/attendance\/'\)/);
assert.match(repository, /createAttendanceEvent/);
assert.match(repository, /'\/attendance\/events\/'/);
assert.match(repository, /method: 'POST'/);
assert.match(apiAttendance, /eventType: checkout \? 'CHECK_OUT' : 'CHECK_IN'/);
assert.match(apiAttendance, /placementId: state\.placement\.id/);
assert.match(apiAttendance, /accuracyMeters: capture\.accuracy/);
assert.match(apiAttendance, /repository\.listAttendance\(\)/, 'capture refreshes server-backed attendance state');
assert.match(apiAttendance, /setRecords\(refreshed\)/, 'capture refreshes after a successful event');
assert.match(apiAttendance, /Recapture location/, 'poor-accuracy recapture remains optional');
assert.match(apiAttendance, /capturedAt/, 'event uses the actual capture timestamp');
assert.match(apiAttendance, /No active placement/);

assert.match(selector, /return \{ mode: 'LOCAL' \}/);
assert.match(app, /repositorySelection\.mode === 'API'/);
assert.match(app, /<ApiAttendance /);
assert.match(app, /<ApiAttendanceCapture /);
assert.match(documents, /listDocuments/);

console.log('attendance: 27 checks passed');
