import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {verifyCurrentRelease} from './apply_rc4.mjs';

const read=name=>JSON.parse(readFileSync(join(process.argv[2],name),'utf8'));
const pointer=read('football/current.json');
const manifest=read(pointer.manifest);
verifyCurrentRelease(manifest);
assert.equal(pointer.asOf,manifest.asOf);
assert.equal('rc4-'+pointer.publication,manifest.snapshotId);
for(const change of [
  {asOf:manifest.bandHorizonEnd}, {snapshotRows:manifest.snapshotRows+1},
  {sourcePricesSha256:''}, {bandHorizonEnd:manifest.asOf},
  {movementRows:manifest.snapshotRows+1}
])assert.throws(()=>verifyCurrentRelease({...manifest,...change}),/unexpected_verified_index_release/);
console.log(manifest.snapshotId,manifest.snapshotRows,'snapshots',manifest.movementRows,'movements');
