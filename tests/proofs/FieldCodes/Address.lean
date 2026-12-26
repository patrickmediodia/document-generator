import FieldCodes.Codes

/-! Judges the address of a link, one character at a time. It is allowed if it
starts with `#`, a place in the document, or with a listed scheme. -/

/-- Whether a character parts two words. These are the blanks that a document can
hold: the space, the tab, the line ends and the Unicode spaces. -/
def isBlank (c : Char) : Bool :=
  [0x09, 0x0A, 0x0D, 0x20, 0x85, 0xA0, 0x1680, 0x2028, 0x2029, 0x202F, 0x205F,
    0x3000].contains c.toNat || (0x2000 ≤ c.toNat && c.toNat ≤ 0x200A)

/-- How far an address has been judged. -/
inductive Seen where
  /-- Allowed, whatever follows. -/
  | safe
  /-- The start of a scheme. -/
  | start (letters : List Char)
  deriving DecidableEq

/-- Adds a character to an address. `none` refuses it. A field that takes no
address, as `links` says, is refused one. -/
def judge (links : Bool) : Seen → Char → Option Seen
  | .safe, _ => some .safe
  | .start letters, c =>
    if !links then none
    else if letters.isEmpty && isBlank c then some (.start [])
    else if (letters.isEmpty && c == '#') || (c == ':' && schemes.contains letters) then some .safe
    else
      let longer := letters ++ [c.toLower]
      if schemes.any longer.isPrefixOf then some (.start longer) else none

/-- Whether an address can end here. -/
def Seen.isWhole : Seen → Bool
  | safe => true
  | start letters => letters.isEmpty
