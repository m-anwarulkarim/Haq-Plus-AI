/** A credential shown exactly once, right after the server issues it. */
export type RevealedSecret = {
  title: string
  description?: string
  publicKey?: string
  secretKey: string
}

export type ActionResult = {
  status: "idle" | "success" | "error"
  message?: string
  /** Client navigates here after a successful mutation (e.g. after deleting). */
  redirectTo?: string
  secret?: RevealedSecret
  fieldErrors?: Record<string, string>
  /** Changes on every submit so identical outcomes still re-trigger toasts. */
  nonce?: number
}

export const IDLE_RESULT: ActionResult = { status: "idle" }
