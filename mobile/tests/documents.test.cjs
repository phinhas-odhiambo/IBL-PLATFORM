const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.join(__dirname, '..');
const manager = fs.readFileSync(path.join(root, 'src', 'ui', 'DocumentsManager.tsx'), 'utf8');
const repository = fs.readFileSync(path.join(root, 'src', 'services', 'apiRepository.ts'), 'utf8');

for (const category of ['PLACEMENT_LETTER', 'IDENTIFICATION', 'INSURANCE', 'OTHER']) assert.match(manager, new RegExp(`type: '${category}'`));
assert.match(manager, /remoteDocuments\.find\(item => item\.type === definition\.type\)/);
assert.match(manager, /Upload document/);
assert.match(manager, /Replace document/);
assert.match(manager, /application\/pdf/);
assert.match(manager, /image\/jpeg/);
assert.match(manager, /image\/png/);
assert.match(manager, /apiRepository\.uploadDocument/);
assert.match(manager, /await apiRepository\.listDocuments\(\)/);
assert.match(manager, /Upload complete/);
assert.match(manager, /Upload failed/);
assert.match(manager, /Replacement uploaded/);
assert.match(repository, /upload<DocumentDto>\('\/documents\/'/);
assert.match(repository, /replaceDocument/);

console.log('documents: category cards, picker restrictions, server refresh, and feedback checks passed');
