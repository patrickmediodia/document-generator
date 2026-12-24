import FieldCodes.Check

/-! Answers the comparison test: one document per line in, one verdict per line
out, until the input ends.

A line is a document in postfix order, its words parted by spaces. A word is the
numbers of an instruction's letters, parted by commas, the same after `~` for
blanks in ordinary text, the name of a mark, or
`both` or `either`, which join the last two items. -/

/-- Reads one word of a line, keeping the items read so far on a stack. -/
def push : List Content → String → Option (List Content)
  | second :: first :: rest, "both" => some (.both first second :: rest)
  | other :: one :: rest, "either" => some (.either one other :: rest)
  | stack, "nothing" => some (.plain [] :: stack)
  | stack, "begin" => some (.plain [.begin] :: stack)
  | stack, "separate" => some (.plain [.separate] :: stack)
  | stack, "finish" => some (.plain [.finish] :: stack)
  | stack, "space" => some (.plain [.space ' '] :: stack)
  | stack, "text" => some (.plain [.text] :: stack)
  | stack, word => do
    let blank := word.startsWith "~"
    let digits := if blank then (word.drop 1).toString else word
    let points ← (digits.splitOn ",").mapM String.toNat?
    let mark := if blank then Mark.space else Mark.char
    some (.plain (points.map fun point => mark (Char.ofNat point)) :: stack)

/-- Judges one line. -/
def answer (line : String) : String :=
  match (line.splitOn " ").foldlM push [] with
  | some [content] => if content.isAccepted listedCodes then "accepted" else "refused"
  | _ => "unreadable"

/-- Answers until the input ends. -/
partial def serve (input output : IO.FS.Stream) : IO Unit := do
  let line ← input.getLine
  if line.isEmpty then return
  output.putStrLn (answer line.trimAscii.toString)
  output.flush
  serve input output

/-- Serves the standard streams. -/
def main : IO Unit := do serve (← IO.getStdin) (← IO.getStdout)
