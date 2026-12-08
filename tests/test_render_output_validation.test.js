'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const bridgePath = path.join(__dirname, '..', 'android', 'app', 'src', 'main', 'assets', 'studio-bridge.js');
const source = fs.readFileSync(bridgePath, 'utf8');
const start = source.indexOf('async function executeRenderPipeline');
const end = source.indexOf('// ── Unified Agent Hub', start);
const pipeline = source.slice(start, end);

test('render completion requires FFprobe validation of video, audio, and duration', () => {
  assert.ok(pipeline.includes("'-show_entries', 'format=duration:stream=codec_type,codec_name,width,height'"));
  assert.ok(pipeline.includes("streams.find((stream) => stream.codec_type === 'video')"));
  assert.ok(pipeline.includes("streams.find((stream) => stream.codec_type === 'audio')"));
  assert.ok(pipeline.includes('!Number.isFinite(duration) || duration <= 0'));
  const validateAt = pipeline.indexOf('FFprobe tidak dapat memvalidasi video akhir');
  const publishAt = pipeline.indexOf('proj.output_file =');
  const doneAt = pipeline.indexOf("job.status = 'done'");
  assert.ok(validateAt >= 0 && publishAt > validateAt && doneAt > validateAt);
});

test('failed render removes a partial final output instead of leaving it for Gallery', () => {
  const catchAt = pipeline.indexOf('} catch (err) {');
  const cleanupAt = pipeline.indexOf('fs.rmSync(finalOutPath, { force: true })', catchAt);
  const errorAt = pipeline.indexOf("job.status = 'error'", catchAt);
  assert.ok(catchAt >= 0 && cleanupAt > catchAt && errorAt > cleanupAt);
});

test('render job snapshots are durable and running jobs recover as interrupted', () => {
  assert.ok(source.includes('function persistRenderJob(job)'));
  assert.ok(source.includes('fs.renameSync(tempPath, manifestPath)'));
  assert.ok(source.includes('function readPersistedRenderJob(workspace)'));
  assert.ok(source.includes("job.status = 'interrupted'"));
  assert.ok(source.includes('renderJobs.get(cleanName) || readPersistedRenderJob(cleanName)'));
  assert.ok(pipeline.includes('persistRenderJob(job)'));
});
