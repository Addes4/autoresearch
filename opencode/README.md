# Retry short provider throttles

[OpenCode hook](sidep-rate-limit/index.ts) · [Delay calculation](sidep-rate-limit/delay.mjs) · [Offline tests](test_retry.mjs)

This is the plugin used in [Conjecture Lab at revision 1390aca](https://github.com/Addes4/conjecture-lab/tree/1390aca67b5083de32664dc5976f8714d3ccc295/.opencode/plugins/sidep-rate-limit). The copy here is inert. It does not configure other repositories or change Codex limits.

The hook receives the error, attempt number and host decision. It handles a provider rate-limit event or HTTP 429. It waits for the longest of the provider’s suggested duration, the host’s existing retry delay and an increasing backoff. The backoff starts at 15 seconds, doubles and caps at 120 seconds. The hook adds one to five seconds of jitter. A longer provider delay takes priority over that cap.

For example, on the first retry a hint of 19.133 seconds wins over a 15-second backoff. The resulting wait is about 20.1 to 24.1 seconds. When the host has declined to retry, the hook only changes that decision for an explicit, positive retry hint of at most five minutes. Recognized quota and billing messages leave the host decision unchanged.

## Test and use

Run `node --test opencode/test_retry.mjs` from the root. The tests simulate events with a controlled random value. They exercise the delay calculation, not a live provider or the host’s session lifecycle.

For a compatible OpenCode setup, review both files and place the folder under `.opencode/plugins/sidep-rate-limit/` in the target project. The entry point requires the `@opencode/plugin` interface with a session retry hook. Check for an existing installation first. The copy in Conjecture Lab is already in place. Do not load a duplicate or overwrite a local version.

The hook cannot restart a terminated session, detect whether a remote job started, or extend an account’s quota. Keep [checkpoints](../templates/checkpoint.md) and check existing jobs before retrying. Do not change accounts or providers to get around limits.
