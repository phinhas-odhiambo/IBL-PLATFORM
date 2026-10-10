const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.join(__dirname, '..');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const contracts = read('src/services/apiContracts.ts');
const mappers = read('src/services/apiMappers.ts');
const repository = read('src/services/apiRepository.ts');
const client = read('src/services/apiClient.ts');

for (const field of ['interface ApplicationDto', 'studentId', 'organizationId', 'title', 'startDate', 'expectedEndDate', 'status', 'submittedAt', 'revisionReason', 'rejectionReason']) {
  assert.match(contracts, new RegExp(field), `Application DTO field: ${field}`);
}
assert.match(mappers, /mapApplicationDto/);
assert.match(mappers, /studentId: dto\.studentId \|\| ''/);
for (const route of ['/applications/', '`/applications/${id}/`', '`/applications/${id}/submit/`']) assert.match(repository, new RegExp(route.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')), `Application route: ${route}`);
assert.match(repository, /createApplication\(payload: ApplicationRequest\)/);
assert.match(repository, /updateApplication\(id: string/);
assert.match(repository, /submitApplication\(id: string\)/);
assert.match(repository, /method: 'POST', body: payload/);
assert.match(repository, /method: 'PATCH', body: payload/);
assert.match(client, /class ApiClient/);
assert.doesNotMatch(repository, /fetch\(/);
assert.doesNotMatch(repository, /axios/);

console.log('application: mobile API contract, mapper, repository, and HTTP-boundary checks passed');
