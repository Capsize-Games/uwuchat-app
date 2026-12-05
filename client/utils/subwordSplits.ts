/**
 * Repair specific compounds the local GGUF daemon splits mid-word.
 *
 * The daemon re-spaces already-detokenized fragments at every
 * alnum→alnum chunk boundary, which pulls BPE subword continuations
 * apart: "airunner" arrives as "air unner". The durable fix is in the
 * daemon itself (airunnerdesktop, issue #159); this is the stopgap that
 * keeps the UI readable until that image ships, and it should be
 * deleted once it has.
 *
 * Deliberately a fixed list and not a dictionary heuristic. "hugging
 * face" is the corrupted org name and also a grammatical English
 * phrase; nothing in the text distinguishes them, so a general
 * word-list merge would corrupt correct output to fix incorrect output.
 * Only terms UwUchat users actually hit belong here.
 */

/** Corrupted form → the single word it should have been. */
export const SPLIT_COMPOUNDS: Readonly<Record<string, string>> = {
  "air unner": "airunner",
  "hugging face": "huggingface",
  "re po": "repo",
};

/**
 * Rejoin known split compounds in *text*.
 *
 * Idempotent: every replacement's output contains no space, so a second
 * pass finds nothing left to match.
 */
export function normalizeKnownSubwordSplits(text: string): string {
  let out = text;
  for (const [split, joined] of Object.entries(SPLIT_COMPOUNDS)) {
    out = out.split(split).join(joined);
  }
  return out;
}
