import Mathlib

/-!
# Takeover packages: faithful or flagged

Model. A program is an adaptive reader: which query it issues next may depend on every earlier answer. A query asks
for the metadata of a file (existence, size, time), the content of a file, or the output of another task. The
randomness of a run is fixed (a seed is part of the program), so a program is deterministic.

A package drops the content of the files in `D` but keeps all metadata. A content read of a dropped file is answered
with an arbitrary value `bot` (the kernel's refusal, which the program may ignore) and is *flagged*.

Not covered: that the operating system delivers metadata and refusals as modelled, and that the trace records them.
-/

namespace OutputAssurance.Model

/-- Queries: metadata of a file, content of a file, output of a task. -/
inductive Query (F T : Type*)
  | info (f : F)
  | content (f : F)
  | out (t : T)

/-- Adaptive programs. -/
inductive Prog (F T V O : Type*)
  | ret (o : O) : Prog F T V O
  | ask (q : Query F T) (k : V → Prog F T V O) : Prog F T V O

variable {F T V O : Type*}

/-- Result of a program when queries are answered by `w`. -/
def Prog.run (w : Query F T → V) : Prog F T V O → O
  | .ret o => o
  | .ask q k => (k (w q)).run w

/-- Queries issued when answered by `w`. -/
def Prog.reads (w : Query F T → V) : Prog F T V O → List (Query F T)
  | .ret _ => []
  | .ask q k => q :: (k (w q)).reads w

/-- Locality is a theorem of the model: answers that agree on the queries issued give the same run. -/
theorem run_eq_of_agree (p : Prog F T V O) {w w' : Query F T → V} (h : ∀ q ∈ p.reads w, w' q = w q) :
    p.run w' = p.run w ∧ p.reads w' = p.reads w := by
  induction p with
  | ret o => exact ⟨rfl, rfl⟩
  | ask q k ih =>
    have hq : w' q = w q := h q (by simp [Prog.reads])
    have hk : ∀ r ∈ (k (w q)).reads w, w' r = w r := fun r hr => h r (by simp [Prog.reads, hr])
    obtain ⟨h1, h2⟩ := ih (w q) hk
    constructor
    · simp only [Prog.run, hq]; exact h1
    · simp only [Prog.reads, hq]; rw [h2]

/-- What the program sees in the package: queries in `D` are refused with `bot`, all others are answered truthfully. -/
noncomputable def shadow (D : Set (Query F T)) (bot : V) (w : Query F T → V) : Query F T → V := by
  classical exact fun q => if q ∈ D then bot else w q

/-- The run in the package is flagged if it issues a refused query. -/
def Flagged (p : Prog F T V O) (D : Set (Query F T)) (bot : V) (w : Query F T → V) : Prop :=
  ∃ q ∈ p.reads (shadow D bot w), q ∈ D

/-- **Exactness.** The run in the package is flagged iff the run on the complete state issues a refused query. -/
theorem flagged_iff (p : Prog F T V O) (D : Set (Query F T)) (bot : V) (w : Query F T → V) :
    Flagged p D bot w ↔ ∃ q ∈ p.reads w, q ∈ D := by
  classical
  constructor
  · intro h
    by_contra hn
    push Not at hn
    have := (run_eq_of_agree p (w := w) (w' := shadow D bot w)
      (fun q hq => by simp [shadow, hn q hq])).2
    obtain ⟨q, hq, hD⟩ := h
    rw [this] at hq
    exact hn q hq hD
  · intro h
    by_contra hn
    have hn' : ∀ q ∈ p.reads (shadow D bot w), q ∉ D := fun q hq hD => hn ⟨q, hq, hD⟩
    have := (run_eq_of_agree p (w := shadow D bot w) (w' := w)
      (fun q hq => by simp [shadow, hn' q hq])).2
    obtain ⟨q, hq, hD⟩ := h
    rw [this] at hq
    exact hn' q hq hD

/-- **Faithful or flagged.** An unflagged run in the package returns the result of the complete state. The state `w`
is arbitrary, so this holds after any edit of the package. -/
theorem faithful_or_flagged (p : Prog F T V O) (D : Set (Query F T)) (bot : V) (w : Query F T → V)
    (h : ¬ Flagged p D bot w) : p.run (shadow D bot w) = p.run w := by
  classical
  have h' : ∀ q ∈ p.reads w, q ∉ D := fun q hq hD => h ((flagged_iff p D bot w).2 ⟨q, hq, hD⟩)
  exact (run_eq_of_agree p (fun q hq => by simp [shadow, h' q hq])).1

/-- An edit replaces the answers of the queries in `E`. -/
noncomputable def edit (E : Set (Query F T)) (e w : Query F T → V) : Query F T → V := by
  classical exact fun q => if q ∈ E then e q else w q

/-- Editing the package equals packaging the edited state, with the edited files no longer dropped. -/
theorem edit_shadow (D E : Set (Query F T)) (bot : V) (e w : Query F T → V) :
    edit E e (shadow D bot w) = shadow (D \ E) bot (edit E e w) := by
  classical
  funext q
  by_cases hE : q ∈ E <;> by_cases hD : q ∈ D <;> simp [edit, shadow, hE, hD]

/-! ## What any package must carry -/

/-- A packaging scheme: what is shipped for a state, and an evaluator that returns a result or flags (`none`). -/
structure Scheme (F T V : Type*) where
  Pkg : Type*
  pack : (Query F T → V) → Pkg
  eval : Pkg → Prog F T V V → Option V

/-- Sound: an unflagged result is the result of the complete state. -/
def Scheme.Sound (S : Scheme F T V) : Prop :=
  ∀ w p v, S.eval (S.pack w) p = some v → v = p.run w

/-- Exact on metadata: programs that read no content are not flagged. -/
def Scheme.MetaExact (S : Scheme F T V) : Prop :=
  ∀ w p, (∀ q ∈ p.reads w, ∃ f, q = .info f) → (S.eval (S.pack w) p).isSome

/-- **Metadata are necessary.** A sound scheme that does not flag content-free programs determines the metadata of
every file, including the files it does not ship. -/
theorem metadata_necessary (S : Scheme F T V) (hs : S.Sound) (he : S.MetaExact) {w w' : Query F T → V}
    (h : S.pack w = S.pack w') (f : F) : w (.info f) = w' (.info f) := by
  let p : Prog F T V V := .ask (.info f) .ret
  have hr : ∀ u : Query F T → V, ∀ q ∈ p.reads u, ∃ f, q = .info f := by
    intro u q hq
    simp only [p, Prog.reads, List.mem_cons, List.not_mem_nil, or_false] at hq
    exact ⟨f, hq⟩
  obtain ⟨v, hv⟩ := Option.isSome_iff_exists.1 (he w p (hr w))
  have h1 : v = w (.info f) := hs w p v hv
  have h2 : v = w' (.info f) := hs w' p v (h ▸ hv)
  exact h1.symm.trans h2

/-- **Flags are unavoidable.** If two states with the same package differ in a query, a sound scheme flags the program
that reads it. No scheme that leaves out content serves every edit. -/
theorem flag_unavoidable (S : Scheme F T V) (hs : S.Sound) {w w' : Query F T → V} (h : S.pack w = S.pack w')
    (q : Query F T) (hne : w q ≠ w' q) : S.eval (S.pack w) (.ask q .ret) = none := by
  by_contra hn
  obtain ⟨v, hv⟩ := Option.ne_none_iff_exists'.1 hn
  exact hne ((hs w _ v hv).symm.trans (hs w' (.ask q .ret) v (h ▸ hv)))

/-! ## Inheriting evidence along a workflow -/

/-- Outputs of a workflow: task `t` runs `prog t` on the files and the outputs of the other tasks. -/
def Solves (prog : T → Prog F T V V) (w : Query F T → V) : Prop :=
  ∀ t, w (.out t) = (prog t).run w

/-- Task `t` reads outputs only of tasks of smaller rank. -/
def Acyclic (prog : T → Prog F T V V) (rank : T → ℕ) : Prop :=
  ∀ t (w : Query F T → V) s, Query.out s ∈ (prog t).reads w → rank s < rank t

/-- One admissible way for the successor to obtain a value for each task (`none` is a flag).
`w₀` is the recorded state, `w` the complete edited state, `D` the dropped files. -/
inductive Obtains (prog : T → Prog F T V V) (w₀ w : Query F T → V) (D : Set (Query F T)) (val : T → Option V)
    (t : T) (v : V) : Prop
  /-- inherited: every recorded read is an unchanged file (manifest digests) or an obtained, unchanged output -/
  | inherit (hv : v = w₀ (.out t))
      (hf : ∀ q ∈ (prog t).reads w₀, (∀ s, q ≠ .out s) → w q = w₀ q)
      (ho : ∀ s, Query.out s ∈ (prog t).reads w₀ → val s = some (w₀ (.out s)))
  /-- re-executed in the package on obtained inputs without a flag; `u` answers what the package answers -/
  | rerun (u : Query F T → V) (hv : v = (prog t).run u)
      (hu : ∀ q ∈ (prog t).reads u, (∀ s, q ≠ .out s) → q ∉ D ∧ u q = w q)
      (ho : ∀ s, Query.out s ∈ (prog t).reads u → val s = some (u (.out s)))

/-- **Sound inheritance.** Whatever mixture of inherited and re-executed results the successor uses, every value
obtained without a flag is the value a complete re-execution of the edited original would give. -/
theorem inheritance_sound {prog : T → Prog F T V V} {rank : T → ℕ} (hr : Acyclic prog rank)
    {w₀ w : Query F T → V} {D : Set (Query F T)} {val : T → Option V}
    (h₀ : Solves prog w₀) (h : Solves prog w)
    (hval : ∀ t v, val t = some v → Obtains prog w₀ w D val t v) :
    ∀ t v, val t = some v → v = w (.out t) := by
  suffices H : ∀ n t, rank t = n → ∀ v, val t = some v → v = w (.out t) from fun t => H _ t rfl
  intro n
  induction n using Nat.strong_induction_on with
  | _ n ih =>
    intro t ht v hv
    cases hval t v hv with
    | inherit e hf ho =>
      have : (prog t).run w = (prog t).run w₀ := by
        refine (run_eq_of_agree _ fun q hq => ?_).1
        cases q with
        | out s => exact (ih _ (ht ▸ hr t w₀ s hq) s rfl _ (ho s hq)).symm
        | info f => exact hf _ hq (by simp)
        | content f => exact hf _ hq (by simp)
      rw [e, h₀ t, h t, this]
    | rerun u e hu ho =>
      have : (prog t).run w = (prog t).run u := by
        refine (run_eq_of_agree _ fun q hq => ?_).1
        cases q with
        | out s => exact (ih _ (ht ▸ hr t u s hq) s rfl _ (ho s hq)).symm
        | info f => exact (hu _ hq (by simp)).2.symm
        | content f => exact (hu _ hq (by simp)).2.symm
      rw [e, h t, this]

/-! ## Completing a package from the original

When the original is reachable, the successor requests the *first* refused query of a run, adds it, and runs again. -/

/-- The first refused query of the run in the package, if any. -/
noncomputable def firstRefused (D : Set (Query F T)) (w : Query F T → V) : Prog F T V O → Option (Query F T) := by
  classical exact fun p => match p with
    | .ret _ => none
    | .ask q k => if q ∈ D then some q else firstRefused D w (k (w q))

/-- The first refusal is the first dropped query of the complete run: nothing the complete run does not read is requested. -/
theorem firstRefused_eq (D : Set (Query F T)) [DecidablePred (· ∈ D)] (w : Query F T → V) (p : Prog F T V O) :
    firstRefused D w p = (p.reads w).find? (fun q => decide (q ∈ D)) := by
  induction p with
  | ret o => simp [firstRefused, Prog.reads]
  | ask q k ih =>
    by_cases h : q ∈ D
    · simp [firstRefused, Prog.reads, h]
    · simp [firstRefused, Prog.reads, h, ih]

/-- Requests of the completion loop with at most `n` rounds. -/
noncomputable def complete (w : Query F T → V) (p : Prog F T V O) : ℕ → Set (Query F T) → List (Query F T)
  | 0, _ => []
  | n + 1, D => match firstRefused D w p with
    | none => []
    | some q => q :: complete w p n (D \ {q})

/-- **Exact completion, no needless request.** Every requested query is dropped and read by the complete run, and none is
requested twice. -/
theorem complete_sound (w : Query F T → V) (p : Prog F T V O) (n : ℕ) (D : Set (Query F T)) :
    (∀ q ∈ complete w p n D, q ∈ p.reads w ∧ q ∈ D) ∧ (complete w p n D).Nodup := by
  classical
  induction n generalizing D with
  | zero => simp [complete]
  | succ n ih =>
    unfold complete
    cases h : firstRefused D w p with
    | none => simp
    | some q =>
      rw [firstRefused_eq] at h
      have hq : q ∈ D := by simpa using List.find?_some h
      have hr : q ∈ p.reads w := List.mem_of_find?_eq_some h
      obtain ⟨h1, h2⟩ := ih (D \ {q})
      refine ⟨?_, List.nodup_cons.2 ⟨fun hm => (h1 q hm).2.2 rfl, h2⟩⟩
      intro r hrm
      rcases List.mem_cons.1 hrm with rfl | hm
      · exact ⟨hr, hq⟩
      · exact ⟨(h1 r hm).1, (h1 r hm).2.1⟩

/-- **Exact completion, termination.** After as many rounds as the complete run has queries, every dropped query it reads has
been requested; the next run is therefore not flagged (`flagged_iff`). -/
theorem complete_total (w : Query F T → V) (p : Prog F T V O) (D : Set (Query F T)) :
    ∀ q ∈ p.reads w, q ∈ D → q ∈ complete w p (p.reads w).length D := by
  classical
  -- count the dropped entries of the list of reads; each round removes at least one
  suffices H : ∀ n (D : Set (Query F T)), ((p.reads w).filter (fun q => decide (q ∈ D))).length ≤ n →
      ∀ q ∈ p.reads w, q ∈ D → q ∈ complete w p n D from
    H _ D (List.length_filter_le _ _)
  intro n
  induction n with
  | zero =>
    intro D hn q hq hD
    have : q ∈ (p.reads w).filter (fun q => decide (q ∈ D)) := List.mem_filter.2 ⟨hq, by simpa using hD⟩
    exact absurd (List.length_pos_of_mem this) (by omega)
  | succ n ih =>
    intro D hn q hq hD
    unfold complete
    cases h : firstRefused D w p with
    | none =>
      rw [firstRefused_eq] at h
      exact absurd hD (by simpa using List.find?_eq_none.1 h q hq)
    | some r =>
      rw [firstRefused_eq] at h
      have hrD : r ∈ D := by simpa using List.find?_some h
      have hr : r ∈ p.reads w := List.mem_of_find?_eq_some h
      by_cases hqr : q = r
      · simp [hqr]
      · refine List.mem_cons_of_mem _ (ih (D \ {r}) ?_ q hq ⟨hD, hqr⟩)
        have hlt : ((p.reads w).filter (fun q => decide (q ∈ D \ {r}))).length <
            ((p.reads w).filter (fun q => decide (q ∈ D))).length := by
          have hsub : (p.reads w).filter (fun q => decide (q ∈ D \ {r})) =
              ((p.reads w).filter (fun q => decide (q ∈ D))).filter (fun q => decide (q ≠ r)) := by
            rw [List.filter_filter]
            congr 1
            funext x
            simp [and_comm]
          rw [hsub]
          exact List.length_filter_lt_length_iff_exists.2
            ⟨r, List.mem_filter.2 ⟨hr, by simpa using hrD⟩, by simp⟩
        exact Nat.le_of_lt_succ (lt_of_lt_of_le (by convert hlt) hn)

end OutputAssurance.Model
