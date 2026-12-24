import FieldCodes.Address

/-! Reads the instruction of one field, one character at a time: its code, then
its arguments. A code must be listed, and the arguments of `HYPERLINK` that are
addresses must be allowed. -/

/-- Where the reading of the arguments stands. A switch is a backslash and one
character, and some switches take the next argument as their value. -/
inductive Mode where
  /-- Between arguments. -/
  | gap
  /-- Between a switch and the value it takes. -/
  | value
  /-- After a backslash that starts an argument. -/
  | slash
  /-- After a backslash and one character. -/
  | switch (letter : Char)
  /-- In a bare argument. -/
  | bare
  /-- After a backslash in a bare argument. -/
  | escape
  /-- In a quoted argument. -/
  | quoted
  /-- After a backslash in a quoted argument. -/
  | quotedEscape
  deriving DecidableEq

/-- How far the reading of one open field has come. -/
inductive Field where
  /-- No letter of the code yet. -/
  | blank
  /-- The letters of the code so far. -/
  | word (letters : List Char)
  /-- The arguments of a link, or the switches of a field without a code. -/
  | args (links : Bool) (mode : Mode) (seen : Seen)
  /-- Nothing more in the instruction can matter. -/
  | listed
  /-- Past the separator, where the field's result stands. -/
  | result
  deriving DecidableEq

/-- Whether an instruction can end here. -/
def Field.isHarmless (codes : List (List Char)) : Field → Bool
  | blank => true
  | word letters => codes.contains letters
  | listed | result => true
  | args links mode seen =>
    match mode with
    | .slash | .escape | .quotedEscape => (judge links seen '\\').isSome
    | .bare | .quoted => seen.isWhole
    | _ => true

/-- A character of a bare argument. -/
def bareArgument (links : Bool) (seen : Seen) (c : Char) : Option Field :=
  (judge links seen c).map (.args links .bare)

/-- A character that no argument holds yet. -/
def between (links : Bool) (mode : Mode) (c : Char) : Option Field :=
  let seen : Seen := if mode = .value then .safe else .start []
  if isBlank c then some (.args links mode seen)
  else if c == '"' then some (.args links .quoted seen)
  else if c == '\\' then
    some (.args links (if mode = .value then .escape else .slash) seen)
  else bareArgument links seen c

/-- Whether a switch takes the next argument as its value. -/
def takesValue (links : Bool) (letter : Char) : Bool :=
  (if links then ['l', 'o', 't', '*'] else ['*', '@', '#']).contains letter.toLower

/-- Ends a bare argument that began with a backslash, or ended with one. -/
def endAtSlash (links : Bool) (seen : Seen) (c : Char) : Option Field :=
  (judge links seen '\\').bind fun next =>
    if next.isWhole then between links .gap c else none

/-- Whether a character is a blank that Word could read as part of an argument of
a link: any but the space, the tab and the line ends. -/
def isUnusualBlank (c : Char) : Bool :=
  isBlank c && ![0x09, 0x0A, 0x0D, 0x20].contains c.toNat

/-- Whether the reading stands inside quotes. -/
def Mode.isQuoted : Mode → Bool
  | quoted | quotedEscape => true
  | _ => false

/-- Reads a character of the arguments. -/
def argument (links : Bool) (mode : Mode) (seen : Seen) (c : Char) : Option Field :=
  let ends := isBlank c || c == '"'
  if links && !mode.isQuoted && isUnusualBlank c then none else
  match mode with
  | .gap | .value => between links mode c
  | .quoted =>
    if c == '\\' then some (.args links .quotedEscape seen)
    else if c == '"' then (if seen.isWhole then some (.args links .gap (.start [])) else none)
    else (judge links seen c).map (.args links .quoted)
  | .quotedEscape => (judge links seen c).map (.args links .quoted)
  | .switch letter =>
    if ends then
      between links (if takesValue links letter then .value else .gap) c
    else if takesValue links letter && !links then some (.args links .bare .safe)
    else (judge links seen letter).bind fun next => bareArgument links next c
  | .slash =>
    if ends then endAtSlash links seen c
    else if c.isAlpha || ['*', '#', '@', '!'].contains c then
      some (.args links (.switch c) seen)
    else bareArgument links seen c
  | .escape =>
    if ends then endAtSlash links seen c else bareArgument links seen c
  | .bare =>
    if ends then (if seen.isWhole then between links .gap c else none)
    else if c == '\\' then some (.args links .escape seen)
    else bareArgument links seen c

/-- Reads one character of an instruction. `none` refuses it. -/
def Field.read (codes : List (List Char)) (c : Char) : Field → Option Field
  | blank =>
    if isBlank c then some blank
    else if c == '=' then some listed
    else if c == '\\' then some (args false .slash (.start []))
    else extend []
  | word letters =>
    if isBlank c || c == '\\' || c == '"' then
      if codes.contains letters then
        if letters = "HYPERLINK".toList then argument true .gap (.start []) c
        else some listed
      else none
    else extend letters
  | args links mode seen => argument links mode seen c
  | listed => some listed
  | result => some result
where
  /-- Adds a letter, if a listed code starts that way. -/
  extend (letters : List Char) : Option Field :=
    let longer := letters ++ [c.toUpper]
    if codes.any longer.isPrefixOf then some (word longer) else none

/-- Puts a nested field into the one around it. It cannot supply any part of the
code, and counts as one unknown character of an argument. -/
def Field.nest (codes : List (List Char)) : Field → Option Field
  | blank | word _ => none
  | listed => some listed
  | result => some result
  | args links mode seen => Field.read codes (Char.ofNat 0) (args links mode seen)
