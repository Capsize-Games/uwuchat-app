import { useAuth } from "./useAuth";
import { useLocalNode } from "./useLocalNode";

/** Whether dev-mode controls may render at all.
 *
 *  True only for a superuser on a Local Node copy of the app.
 *  Everything else — hosted build, ordinary account, check still
 *  running or failed — renders nothing, so the hosted UI is
 *  unchanged. The server enforces the same gate on every call;
 *  this only decides visibility. */
export function useDevMode(): boolean {
  const { user } = useAuth();
  const localNode = useLocalNode();
  return Boolean(user?.is_superuser) && localNode === true;
}
