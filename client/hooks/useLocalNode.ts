import { useEffect, useState } from "react";
import { fetchLocalNode } from "../api/localNode";

/** Whether this copy runs on the person's own computer.
 *  `null` while the check is still running. A failed check
 *  counts as not local, so the hosted flow stays the default. */
export function useLocalNode(): boolean | null {
  const [local, setLocal] = useState<boolean | null>(null);
  useEffect(() => {
    let cancelled = false;
    fetchLocalNode()
      .then((value) => { if (!cancelled) setLocal(value); })
      .catch(() => { if (!cancelled) setLocal(false); });
    return () => { cancelled = true; };
  }, []);
  return local;
}
