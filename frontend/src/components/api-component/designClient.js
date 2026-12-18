export async function requestJson(url, options = {}) {
  const response = await fetch(url, { ...options, signal: AbortSignal.timeout(30000) })
  const text = await response.text()
  let body
  try {
    body = JSON.parse(text)
  } catch {
    const message = !response.ok
      ? `Request failed (${response.status}). The server returned ${text.trim() ? 'a non-JSON response' : 'an empty response'}. Check that the backend is running on port 8000 and inspect its logs.`
      : `The server returned ${text.trim() ? 'invalid JSON' : 'an empty response'} (${response.status}). Check the backend logs and try again.`
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  if (!response.ok) {
    const detail = Array.isArray(body?.detail) ? body.detail.map((item) => `${item.loc.join('.')}: ${item.msg}`).join('\n') : body?.detail
    const error = new Error(detail || `Request failed (${response.status}).`)
    error.status = response.status
    throw error
  }
  return body
}

export async function waitForDesign(jobId, { request = requestJson, sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms)) } = {}) {
  let failures = 0
  for (;;) {
    let job
    try {
      job = await request(`/api-component/jobs/${jobId}`)
      failures = 0
    } catch (error) {
      if ((error.status && error.status < 500) || ++failures >= 3) throw error
      await sleep(2000)
      continue
    }
    if (job.status === 'completed') return job.result
    if (job.status === 'failed') {
      const error = new Error(job.error || 'Generation failed.')
      error.jobFailed = true
      throw error
    }
    if (!['queued', 'running'].includes(job.status)) throw new Error('Unexpected job status.')
    await sleep(1500)
  }
}
