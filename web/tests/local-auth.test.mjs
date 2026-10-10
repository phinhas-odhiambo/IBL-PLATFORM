import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const read = file => fs.readFileSync(path.join(here, '..', file), 'utf8');
const app = read('src/App.tsx');
const auth = read('src/localAuth.ts');
const shell = read('src/components/AppShell.tsx');
const api = read('src/api.ts');

for (const label of ['Staff email', 'Password', 'Create Account', 'Invalid email or password']) assert.match(app, new RegExp(label), `login UI: ${label}`);
for (const label of ['Full name', 'Staff email address', 'Phone number', 'Confirm password', 'Back to Login']) assert.match(app, new RegExp(label), `create account UI: ${label}`);
for (const validation of ['fullName', 'email', 'phone', 'password', 'confirmPassword', 'Passwords do not match']) assert.match(auth, new RegExp(validation), `validation: ${validation}`);
assert.match(auth, /normalizeEmail/);
assert.match(auth, /SESSION_STORAGE_KEY/);
assert.doesNotMatch(auth, /password.*localStorage/i);
assert.doesNotMatch(auth, /PBKDF2|SHA-256|passwordVerifier|ACCOUNT_STORAGE_KEY|DUPLICATE_EMAIL/);
assert.doesNotMatch(app, /sessionStorage/);
assert.match(app, /getLocalSession/);
assert.match(app, /clearLocalSession/);
assert.match(app, /Navigate to="\/login"/);
assert.match(shell, /session\.fullName/);
assert.match(shell, /onLogout/);
assert.match(api, /credentials: 'include'/);
assert.match(api, /X-CSRFToken/);
assert.match(api, /ibl:unauthorized/);
assert.match(app, /api\.login/);
assert.match(app, /api\.createFacultyAccount/);
assert.match(app, /api\.logout/);
assert.match(api, /\/faculty\/accounts\//);

console.log('local-auth: local account, validation, route guard, session, and API-boundary checks passed');
