import FieldCodes.Check

/-! Proves that the one-pass check is right: it accepts a document exactly when
every version of it is safe, however many versions there are.

Read the statement of `accepted_iff_every_version_safe`. Lean checks the proof,
so its steps need no reading. -/

/-- The one pass finds the states that reading each version alone would find. -/
theorem mem_after (codes : List (List Char)) (content : Content) :
    ∀ (states : List State) (final : State),
      final ∈ content.after codes states ↔
        ∃ start ∈ states, ∃ version ∈ content.versions,
          version.foldl (step codes) start = final := by
  induction content with
  | plain marks => simp [Content.after, Content.versions]
  | both first second first_ih second_ih =>
    intro states final
    simp only [Content.after, Content.versions, second_ih, first_ih,
      List.mem_flatMap, List.mem_map]
    constructor
    · rintro ⟨_, ⟨start, hs, a, ha, rfl⟩, b, hb, rfl⟩
      exact ⟨start, hs, a ++ b, ⟨a, ha, b, hb, rfl⟩, List.foldl_append⟩
    · rintro ⟨start, hs, _, ⟨a, ha, b, hb, rfl⟩, rfl⟩
      exact ⟨_, ⟨start, hs, a, ha, rfl⟩, b, hb, List.foldl_append.symm⟩
  | either one other one_ih other_ih =>
    intro states final
    simp only [Content.after, Content.versions, List.mem_eraseDups,
      List.mem_append, one_ih, other_ih]
    constructor
    · rintro (⟨s, hs, v, hv, h⟩ | ⟨s, hs, v, hv, h⟩)
      · exact ⟨s, hs, v, .inl hv, h⟩
      · exact ⟨s, hs, v, .inr hv, h⟩
    · rintro ⟨s, hs, v, hv | hv, h⟩
      · exact .inl ⟨s, hs, v, hv, h⟩
      · exact .inr ⟨s, hs, v, hv, h⟩

/-- **Main result.** A document is accepted exactly when every version that a
reader could see is safe. -/
theorem accepted_iff_every_version_safe (codes : List (List Char)) (content : Content) :
    content.isAccepted codes = true ↔
      ∀ version ∈ content.versions, versionIsSafe codes version = true := by
  simp only [Content.isAccepted, List.all_eq_true, mem_after, versionIsSafe]
  constructor
  · intro h version hv
    exact h _ ⟨_, List.mem_singleton.mpr rfl, version, hv, rfl⟩
  · rintro h _ ⟨_, hs, version, hv, rfl⟩
    rw [List.mem_singleton.mp hs]
    exact h version hv

/--
info: 'accepted_iff_every_version_safe' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in -- Fails the build if the proof is unfinished or assumes more.
#print axioms accepted_iff_every_version_safe
