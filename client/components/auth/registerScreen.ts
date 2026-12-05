export type RegisterScreen = "agreements" | "providers" | "form";

/** Which signup screen to show. On a person's own computer the
 *  email form shows right away, with the agreement lines on the
 *  same screen. Everywhere else the screens keep their old
 *  order: agreements first, then the sign-up choices, then the
 *  email form. */
export function registerScreen(
  localNode: boolean,
  agreed: boolean,
  showEmailForm: boolean,
): RegisterScreen {
  if (localNode) return "form";
  if (!agreed) return "agreements";
  return showEmailForm ? "form" : "providers";
}
