const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.join(__dirname, '..');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const contracts = read('src/services/apiContracts.ts');
const mappers = read('src/services/apiMappers.ts');
const repository = read('src/services/apiRepository.ts');
const app = read('App.tsx');
const apiLogbook = read('src/ui/ApiLogbook.tsx');
const localLogbook = read('src/ui/FunctionalLogbook.tsx');
const localRepository = read('src/services/iblRepository.ts');
const selector = read('src/services/repositorySelector.ts');
const client = read('src/services/apiClient.ts');
const documents = read('src/ui/DocumentsManager.tsx');
const placement = read('src/ui/PlacementDetails.tsx');
const attendance = read('src/ui/ApiAttendance.tsx');

for (const field of ['interface LogbookDto', 'entryType', 'periodStart', 'periodEnd', 'tasksPerformed', 'skillsAcquired', 'toolsSoftwareUsed', 'challenges', 'solutions', 'hoursWorked', 'reviewerComments', 'revisionNotes']) {
  assert.match(contracts, new RegExp(field), `DTO field: ${field}`);
}
assert.match(mappers, /mapLogbookDto/);
for (const mapping of ['dto\.periodStart', 'dto\.periodEnd', 'dto\.tasksPerformed', 'dto\.skillsAcquired', 'dto\.toolsSoftwareUsed', 'dto\.status', 'dto\.revisionNotes']) {
  assert.match(mappers, new RegExp(mapping), `mapper: ${mapping}`);
}
assert.ok(mappers.includes('numberValue(dto.hoursWorked)'), 'mapper: hoursWorked number conversion');

assert.match(repository, /listLogbooks\(\)/);
assert.match(repository, /request<LogbookDto\[\]>\('\/logbooks\/'\)/);
assert.match(repository, /createLogbook/);
assert.match(repository, /method: 'POST', body: payload/);
assert.match(repository, /getLogbook/);
assert.match(repository, /updateLogbook/);
assert.match(repository, /method: 'PATCH', body: payload/);
assert.match(repository, /submitLogbook/);
assert.match(repository, /`\/logbooks\/\$\{id\}\/submit\//);

assert.match(apiLogbook, /repository\.listLogbooks/);
assert.match(apiLogbook, /repository\.createLogbook/);
assert.match(apiLogbook, /repository\.updateLogbook/);
assert.match(apiLogbook, /repository\.submitLogbook/);
assert.match(apiLogbook, /label="Edit"/);
assert.match(apiLogbook, /existing \? await repository\.updateLogbook/);
assert.match(apiLogbook, /Entry submitted/);
assert.match(apiLogbook, /RefreshControl/);
assert.match(apiLogbook, /Retry/);
assert.match(apiLogbook, /No logbook entries yet/);
assert.match(apiLogbook, /catch \(value\)/);
assert.match(apiLogbook, /The Logbook entry was saved on the server/);
assert.doesNotMatch(apiLogbook, /LocalDemoRepository/);
assert.doesNotMatch(apiLogbook, /fetch\(/);
assert.doesNotMatch(apiLogbook, /axios/);

assert.match(app, /<ApiLogbook /);
assert.match(app, /repositorySelection\.mode === 'API'/);
assert.match(localLogbook, /saved locally on this device/);
assert.match(localRepository, /class LocalDemoRepository/);
assert.match(selector, /return \{ mode: 'LOCAL' \}/);

assert.match(documents, /listDocuments/);
assert.match(placement, /getCurrentPlacement/);
assert.match(attendance, /repository\.listAttendance/);
assert.match(client, /X-IBL-Sync-Token/);

console.log('logbook: 40 checks passed');
