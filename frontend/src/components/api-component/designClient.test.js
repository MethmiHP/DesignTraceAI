import { test } from 'node:test'
import assert from 'node:assert/strict'
import { requestJson, waitForDesign } from './designClient.js'

test('reports empty and non-JSON responses with their HTTP status', async (t) => {
  for (const [body, status, message] of [
    ['', 500, /empty response.*backend.*8000/],
    ['<html>Bad gateway</html>', 502, /non-JSON response/],
    ['', 200, /empty response/],
    ['{"result":', 200, /invalid JSON/],
  ]) {
    t.mock.method(globalThis, 'fetch', async () => new Response(body, { status }))
    await assert.rejects(requestJson('/api-component/jobs'), (error) => {
      assert.equal(error.status, status)
      assert.match(error.message, message)
      return true
    })
    t.mock.restoreAll()
  }
})

test('preserves JSON results and backend validation errors', async (t) => {
  t.mock.method(globalThis, 'fetch', async () => Response.json({ job_id: 'job-1' }, { status: 202 }))
  assert.deepEqual(await requestJson('/api-component/jobs'), { job_id: 'job-1' })
  t.mock.restoreAll()
  t.mock.method(globalThis, 'fetch', async () => Response.json({ detail: [
    { loc: ['body', 'project_id'], msg: 'Field required' },
  ] }, { status: 422 }))
  await assert.rejects(requestJson('/api-component/jobs'), { message: 'body.project_id: Field required', status: 422 })
})

test('waits beyond three minutes without submitting another job', async () => {
  let polls = 0
  let elapsed = 0
  const result = await waitForDesign('job-1', {
    request: async (url) => {
      assert.equal(url, '/api-component/jobs/job-1')
      return ++polls <= 130 ? { status: 'running' } : { status: 'completed', result: { api_operations: [] } }
    },
    sleep: async (ms) => { elapsed += ms },
  })
  assert.ok(elapsed > 180000)
  assert.deepEqual(result, { api_operations: [] })
})

test('reports failed jobs and retries transient polling errors', async () => {
  let calls = 0
  await assert.rejects(waitForDesign('job', {
    request: async () => {
      if (++calls === 1) throw new TypeError('connection interrupted')
      return { status: 'failed', error: 'Generation failed' }
    }, sleep: async () => {},
  }), /Generation failed/)
  assert.equal(calls, 2)
})
