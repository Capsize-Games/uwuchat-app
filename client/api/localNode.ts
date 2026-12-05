const INVITE_REQUIRED_URL = "/api/v1/auth/invite-required";

/** True only when the public signup check says this copy of the
 *  app runs on the person's own computer. Anything else — missing
 *  field, wrong shape, older server — counts as not local, so the
 *  hosted flow stays the default. */
export function parseLocalNode(data: unknown): boolean {
  if (typeof data !== "object" || data === null) return false;
  return (data as { local_node?: unknown }).local_node === true;
}

const CHECK_TIMEOUT_MS = 5000;

/** Ask the signup check whether this copy runs locally. If the
 *  check hangs or fails, the answer is "not local" after a few
 *  seconds, so a stuck check can never leave a blank screen. */
export async function fetchLocalNode(): Promise<boolean> {
  const stop = new AbortController();
  const timer = setTimeout(
    () => stop.abort(),
    CHECK_TIMEOUT_MS,
  );
  try {
    const response = await fetch(INVITE_REQUIRED_URL, {
      signal: stop.signal,
    });
    return parseLocalNode(await response.json());
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}
