import FieldCodes.Instruction

/-! Reads one version of a document from left to right, keeping the open fields,
and refuses it if a field is not allowed. This is the model's idea of how Word
reads fields. It has not been checked against Word itself. -/

/-- One thing Word reads. -/
inductive Mark where
  /-- The start of a field. -/
  | begin
  /-- The end of the instruction and the start of the result. -/
  | separate
  /-- The end of a field. -/
  | finish
  /-- One letter of an instruction. -/
  | char (letter : Char)
  /-- A tab, a break, a paragraph end or one blank of ordinary text. -/
  | space (blank : Char)
  /-- Ordinary text or a symbol. -/
  | text

/-- What the reader knows: the open fields, innermost first, or a refusal. -/
inductive State where
  /-- Still reading, with these fields open. -/
  | reading (fields : List Field)
  /-- Something is not allowed. -/
  | refused
  deriving DecidableEq

/-- The most fields that can be open at once. -/
def maxOpen : Nat := 20

/-- Reads one mark. -/
def step (codes : List (List Char)) : State → Mark → State
  | .refused, _ => .refused
  | .reading [], mark =>
    match mark with
    | .begin => .reading [.blank]
    | .space _ | .text => .reading []
    | _ => .refused
  | .reading (field :: outer), mark =>
    let replace : Option Field → State
      | some next => .reading (next :: outer)
      | none => .refused
    match mark with
    | .begin =>
      if outer.length + 1 < maxOpen then
        match field.nest codes with
        | some next => .reading (.blank :: next :: outer)
        | none => .refused
      else .refused
    | .separate => if field.isHarmless codes then .reading (.result :: outer) else .refused
    | .finish => if field.isHarmless codes then .reading outer else .refused
    | .char letter => if field = .result then .refused else replace (field.read codes letter)
    | .space blank =>
      if field = .result then .reading (field :: outer) else replace (field.read codes blank)
    | .text => if field = .result then .reading (field :: outer) else .refused

/-- Whether the document can end here: every field has ended. -/
def State.isSafe : State → Bool
  | reading fields => fields.isEmpty
  | refused => false

/-- Whether one version of a document is allowed. -/
def versionIsSafe (codes : List (List Char)) (version : List Mark) : Bool :=
  (version.foldl (step codes) (.reading [])).isSafe
