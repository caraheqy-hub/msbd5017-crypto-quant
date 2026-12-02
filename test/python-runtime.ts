import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {resolvePython} from '../scripts/run-chain-tools.js';

describe('Trusted Python interpreter selection (no EVM or Python execution)',function(){
 it('honors the explicit absolute interpreter and rejects invalid overrides',function(){
  const previous=process.env.RUN_DELIVERY_PYTHON;
  const folder=mkdtempSync(join(tmpdir(),'python-runtime-'));
  const interpreter=join(folder,'python.exe');writeFileSync(interpreter,'selection fixture only');
  try{
   process.env.RUN_DELIVERY_PYTHON=interpreter;assert.equal(resolvePython(),interpreter);
   process.env.RUN_DELIVERY_PYTHON='relative-python.exe';assert.throws(resolvePython,/INVALID_TRUSTED_PYTHON_PATH/);
   process.env.RUN_DELIVERY_PYTHON=join(folder,'missing.exe');assert.throws(resolvePython,/INVALID_TRUSTED_PYTHON_PATH/);
   delete process.env.RUN_DELIVERY_PYTHON;assert.ok(resolvePython());
  }finally{if(previous===undefined)delete process.env.RUN_DELIVERY_PYTHON;else process.env.RUN_DELIVERY_PYTHON=previous;}
 });
});
