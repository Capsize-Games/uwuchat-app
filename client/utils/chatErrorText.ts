const NO_MODEL_TEXT =
  "No AI model is set up yet, so chat can't reply. " +
  "Open Settings, pick AI model, and choose how UwUChat thinks.";

const SLOW_TEXT =
  "That took too long. The model may still be loading. " +
  "Wait a moment, then try again.";

export function friendlyChatError(raw: string): string {
  const text = raw.toLowerCase();
  if (text.includes("llm runtime unavailable")) return NO_MODEL_TEXT;
  if (text.includes("runtime unavailable")) return NO_MODEL_TEXT;
  if (text.includes("timed out") || text.includes("timeout")) {
    return SLOW_TEXT;
  }
  if (text.includes("etimedout") || text.includes("deadline")) {
    return SLOW_TEXT;
  }
  return raw;
}
