import { Plugin } from "@opencode/plugin"
import { retryDelay } from "./delay.mjs"

export default Plugin.define({
  id: "sidep-rate-limit",
  async setup(ctx) {
    await ctx.session.hook("retry", (event) => {
      const delay = retryDelay(event)
      if (delay !== undefined) event.decision = { retry: true, delay }
    })
  },
})
