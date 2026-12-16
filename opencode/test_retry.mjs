import test from "node:test"
import assert from "node:assert/strict"
import { retryDelay } from "./sidep-rate-limit/delay.mjs"

const delay = (message, attempt = 2, decision = { retry: true, delay: 500 }, status = 429) =>
  retryDelay({ attempt, error: { status, message }, decision }, () => 0)

test("temporary provider rate limits without HTTP status use the stated delay", () => {
  const request = { error: { type: "provider.rate-limit", message: "Please try again in 19.133s." },
    attempt: 2, decision: { retry: false } }
  assert.equal(retryDelay(request, () => 0), 20133)
  assert.equal(delay("try again in 369ms", 2, { retry: false }), 16000)
  assert.equal(delay("retry after 1m 10s"), 71000)
})
test("backoff grows, adds jitter and respects a longer provider delay", () => {
  assert.equal(delay("", 3), 31000)
  assert.equal(delay("", 10), 121000)
  assert.equal(delay("", 2, { retry: true, delay: 210000 }), 211000)
  assert.equal(retryDelay({ attempt: 2, error: {status: 429}, decision: {retry:true,delay:0}}, () => 0.5), 18000)
})
test("unrelated errors and exhausted accounts retain the host decision", () => {
  assert.equal(delay("try again in 30s", 2, {retry:false}, 403), undefined)
  assert.equal(delay("insufficient_quota", 2, {retry:false}), undefined)
  assert.equal(delay("retry after 1 hour", 2, {retry:false}), undefined)
  assert.equal(delay("", 2, {retry:false}), undefined)
})
