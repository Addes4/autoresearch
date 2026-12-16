// OpenCode numbers the first retry as attempt 2. Times are milliseconds.
export function retryDelay({ error, attempt, decision }, random = Math.random) {
  if (error.type !== "provider.rate-limit" && error.status !== 429) return
  const message = error.message ?? ""
  if (/insufficient[_ ]quota|billing|payment required|out of credits|daily limit|monthly limit|spend limit/i.test(message)) return

  // Keep the host's Retry-After floor. Some providers only send a duration in text.
  const hint = message.match(/(?:try again|retry) (?:in|after)\s+((?:\d+(?:\.\d+)?\s*(?:milliseconds?|ms|seconds?|s|minutes?|m|hours?|h)\s*)+)/i)
  let suggested = 0
  if (hint) {
    for (const [, value, unit] of hint[1].matchAll(/(\d+(?:\.\d+)?)\s*(milliseconds?|ms|seconds?|s|minutes?|m|hours?|h)/gi)) {
      const scale = /^(ms|millisecond)/i.test(unit) ? 1 : /^s/i.test(unit) ? 1000 : /^m/i.test(unit) ? 60000 : 3600000
      suggested += Number(value) * scale
    }
  }
  // Only extend a terminal decision for an explicitly temporary, short throttle.
  if (!decision.retry && (!suggested || suggested > 300000)) return
  const backoff = Math.min(120000, 15000 * 2 ** Math.max(0, attempt - 2))
  const floor = Math.max(backoff, suggested, decision.retry ? decision.delay : 0)
  return Math.ceil(floor + 1000 + random() * 4000)
}
