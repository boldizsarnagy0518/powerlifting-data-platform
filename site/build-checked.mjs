// Builds the site and fails when a page query failed.
// "evidence build:strict" prints query errors but still ends with exit code 0.

import { spawnSync } from 'node:child_process';

const build = spawnSync('npx evidence build:strict', { shell: true, encoding: 'utf-8' });
const output = `${build.stdout}${build.stderr}`;
console.log(output);

if (build.status !== 0 || output.includes('Error in')) {
	console.error('The site build has errors, see above.');
	process.exit(1);
}
