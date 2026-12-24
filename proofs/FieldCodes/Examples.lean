import FieldCodes.Check

/-! Shows the check on small documents, so that a reader can see what it means.
The build fails if one of them stops being true. -/

/-- The letters of an instruction. -/
def text (letters : String) : Content := .plain (letters.toList.map .char)

/-- A field with this instruction. -/
def field (instruction : Content) : Content :=
  .both (.plain [.begin]) (.both instruction (.plain [.finish]))

/-- A tracked change, which can be accepted or rejected. -/
def tracked (content : Content) : Content := .either content (.plain [])

/-- The check with the listed codes. -/
def accepts (content : Content) : Bool := content.isAccepted listedCodes

-- A listed code, in any case and with switches.
#guard accepts (field (text " page \\* MERGEFORMAT"))
-- A code that fetches content.
#guard !accepts (field (text "INCLUDETEXT x"))
-- A whole field as a tracked change.
#guard accepts (tracked (field (text "PAGE")))
-- Rejecting the change leaves a code that fetches content.
#guard !accepts (field (.both (tracked (text "DATE ")) (text "INCLUDETEXT x")))
-- Ordinary text in a code.
#guard !accepts (field (.both (text "PAGE ") (.plain [.text])))
-- A blank splits a code in two.
#guard !accepts (field (.both (text "PA") (.both (.plain [.space ' ']) (text "GE"))))
-- The address is allowed, and the value of `\o` is not an address.
#guard accepts (field (text " HYPERLINK \"https://a.invalid\" \\o \"file:x\""))
-- A non-breaking space does not part a switch from its value.
#guard !accepts (field (text " HYPERLINK \\o\u00a0\"file:x\""))
-- Inside quotes it can stand.
#guard accepts (field (text " HYPERLINK \"https://a.invalid\" \\o \"a\u00a0b\""))
-- The same space written as ordinary text does not part them either.
#guard !accepts (field (.both (text "HYPERLINK \\o ")
  (.both (.plain [.space '\u00a0']) (text "\"file:x\""))))
-- A shared folder.
#guard !accepts (field (text " HYPERLINK \\\\server"))
-- An address that stops inside its scheme.
#guard !accepts (field (text " HYPERLINK \"htt\""))
