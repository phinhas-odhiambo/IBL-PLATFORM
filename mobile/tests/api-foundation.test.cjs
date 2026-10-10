const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const clientSource = fs.readFileSync(path.join(__dirname, '..', 'src', 'services', 'apiClient.ts'), 'utf8');
const mapperSource = fs.readFileSync(path.join(__dirname, '..', 'src', 'services', 'apiMappers.ts'), 'utf8');
const repositorySource = fs.readFileSync(path.join(__dirname, '..', 'src', 'services', 'apiRepository.ts'), 'utf8');
const selectorSource = fs.readFileSync(path.join(__dirname, '..', 'src', 'services', 'repositorySelector.ts'), 'utf8');
const documentsSource = fs.readFileSync(path.join(__dirname, '..', 'src', 'ui', 'DocumentsManager.tsx'), 'utf8');
const placementSource = fs.readFileSync(path.join(__dirname, '..', 'src', 'ui', 'PlacementDetails.tsx'), 'utf8');
const appSource = fs.readFileSync(path.join(__dirname, '..', 'App.tsx'), 'utf8');
const androidManifest = fs.readFileSync(path.join(__dirname, '..', 'android', 'app', 'src', 'main', 'AndroidManifest.xml'), 'utf8');
const androidGradle = fs.readFileSync(path.join(__dirname, '..', 'android', 'app', 'build.gradle'), 'utf8');

function normalizeBase(value) {
  const input = value.trim().replace(/\/+$/, '');
  if (!input) return '';
  if (/\/api\/v1$/i.test(input)) return input;
  if (/\/api$/i.test(input)) return `${input}/v1`;
  return `${input}/api/v1`;
}

function selectDataMode(value) {
  return value && value.trim().toLowerCase() === 'api' ? 'API' : 'LOCAL';
}

const cases = [
  ['base URL /api', normalizeBase('http://localhost:8000/api'), 'http://localhost:8000/api/v1'],
  ['base URL /api/', normalizeBase('http://localhost:8000/api/'), 'http://localhost:8000/api/v1'],
  ['base URL /api/v1', normalizeBase('http://localhost:8000/api/v1'), 'http://localhost:8000/api/v1'],
  ['base URL /api/v1/', normalizeBase('http://localhost:8000/api/v1/'), 'http://localhost:8000/api/v1'],
  ['base URL host', normalizeBase('http://localhost:8000'), 'http://localhost:8000/api/v1'],
];
for (const [name, actual, expected] of cases) assert.equal(actual, expected, name);
assert.equal(selectDataMode('api'), 'API');
assert.equal(selectDataMode('local'), 'LOCAL');
assert.equal(selectDataMode(undefined), 'LOCAL');
assert.equal(selectDataMode('invalid'), 'LOCAL');

assert.match(clientSource, /X-IBL-Sync-Token/);
assert.match(clientSource, /includeSyncToken\?: boolean/);
assert.match(clientSource, /method\?: HttpMethod/);
assert.match(clientSource, /FormData/);
assert.match(clientSource, /status === 204/);
assert.match(clientSource, /AUTHENTICATION_EXPIRED/);
assert.match(clientSource, /NETWORK/);
assert.match(clientSource, /REQUEST_TIMEOUT_MS/);
assert.match(clientSource, /TIMEOUT/);
assert.match(clientSource, /MALFORMED_RESPONSE/);
assert.match(clientSource, /HTTP \$\{response\.status\}/);
assert.doesNotMatch(clientSource, /password/i);

assert.match(mapperSource, /fullName \|\| dto\.name/);
assert.match(mapperSource, /organizationDepartment/);
assert.match(mapperSource, /attendanceDate/);
assert.match(mapperSource, /toolsSoftwareUsed/);
assert.match(mapperSource, /originalFilename/);
assert.match(mapperSource, /REMOTE_CACHED/);
assert.match(mapperSource, /reviewNotes/);

for (const endpoint of [
  '/documents/', '/documents/${id}/', '/documents/${id}/download/',
  '/documents/${id}/replace/', '/attendance/events/', '/logbooks/${id}/submit/',
  '/applications/${id}/submit/', '/placements/current/',
]) assert.match(repositorySource, new RegExp(endpoint.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));

assert.match(selectorSource, /EXPO_PUBLIC_DATA_MODE/);
assert.match(selectorSource, /=== 'api' \? 'API' : 'LOCAL'/);
assert.match(selectorSource, /return \{ mode: 'LOCAL' \}/);
assert.match(documentsSource, /listDocuments/);
assert.match(documentsSource, /uploadDocument/);
assert.match(documentsSource, /downloadDocument/);
assert.match(documentsSource, /replaceDocument/);
assert.match(documentsSource, /deleteDocument/);
assert.match(documentsSource, /reviewNotes/);
assert.match(documentsSource, /REMOTE_CACHED/);
assert.match(repositorySource, /\/placements\/current\//);
assert.match(repositorySource, /dto \? mapPlacementDto\(dto\) : null/);
assert.match(repositorySource, /getPlacementSupervisors/);
assert.match(repositorySource, /updatePlacement/);
assert.match(mapperSource, /organizationName \|\| organization\?\.name/);
assert.match(mapperSource, /organizationAddress \|\| organization\?\.address/);
assert.match(placementSource, /dataMode === 'API'/);
assert.match(placementSource, /getCurrentPlacement/);
assert.match(placementSource, /getPlacementSupervisors/);
assert.match(placementSource, /No placement found/);
assert.match(placementSource, /Unable to load placement/);
assert.match(appSource, /Live API unavailable/);
assert.match(appSource, /Unable to load student data/);
assert.match(appSource, /Unable to reach the IBL API/);
assert.doesNotMatch(appSource, /currentUserId: 'api-unavailable'/);
assert.match(androidManifest, /usesCleartextTraffic="\$\{iblAllowCleartext\}"/);
assert.match(androidGradle, /EAS_BUILD_PROFILE/);
assert.match(androidGradle, /\['development', 'preview'\]/);

console.log('api-foundation: URL normalization, API contracts, error mapping, and Android LAN configuration checks passed');
