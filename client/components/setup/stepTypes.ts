import type { UserProfile } from "../../api/user";

type Step = "name" | "language" | "verify-email";
type Saved = Pick<
  UserProfile,
  "display_name" | "preferred_language"
>;

/** All steps in order — subscribe is last and optional. */
const STEPS: Step[] = ["name", "language", "verify-email"];

/** Steps to show. On a person's own computer there is no email
 *  check, so that step is left out. */
function visibleStepsFor(localNode: boolean): Step[] {
  if (!localNode) return STEPS;
  return STEPS.filter((step) => step !== "verify-email");
}

/** Determine which step to start on based on saved profile data. */
function initialStep(
  user: Saved | null,
  localNode = false,
): Step {
  if (!user) return "name";
  if (!user.display_name) return "name";
  if (!user.preferred_language) return "language";
  return localNode ? "language" : "verify-email";
}

export type { Step };
export { STEPS, initialStep, visibleStepsFor };
