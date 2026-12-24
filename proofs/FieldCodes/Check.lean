import FieldCodes.Content

/-! Checks every version of a document in one pass, without listing them. It
keeps the states a reader can be in, and not the ways it came to them. -/

/-- The states a reader can be in after some content, whichever version it saw.
Equal states are kept once, which is what makes this fast. -/
def Content.after (codes : List (List Char)) : Content → List State → List State
  | plain marks, states => (states.map fun s => marks.foldl (step codes) s).eraseDups
  | both first second, states => second.after codes (first.after codes states)
  | either one other, states =>
    (one.after codes states ++ other.after codes states).eraseDups

/-- Accepts a document if no version of it can end in an unsafe state. -/
def Content.isAccepted (codes : List (List Char)) (content : Content) : Bool :=
  (content.after codes [.reading []]).all State.isSafe
