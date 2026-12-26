import FieldCodes.Reader

/-! Says what a document can hold where a field stands, and every version of it
that a reader could see.

Each `either` is one choice that is made on its own: a tracked change, which a
reader accepts or rejects, or content that Word versions read differently.
Neighboring changes that Word shows as one are one `either`. The comparison test
does that grouping when it writes a document in this form. -/

/-- Content in document order. -/
inductive Content where
  /-- Content that every reader sees. -/
  | plain (marks : List Mark)
  /-- One thing after another. -/
  | both (first second : Content)
  /-- One thing or another. -/
  | either (one other : Content)

/-- Every version that a reader could see. Each `either` can double the number. -/
def Content.versions : Content → List (List Mark)
  | plain marks => [marks]
  | both first second =>
    first.versions.flatMap fun a => second.versions.map fun b => a ++ b
  | either one other => one.versions ++ other.versions
