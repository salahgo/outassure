import OutputAssurance.Model

/-!
# Certified islands: outputs after a refusal

A script is a sequence of steps over a store of variables. Step `i` is an adaptive reader of files *and* variables (`Prog`, with
`Query.out x` for "value of variable `x`"); it returns an output and new values for some variables. The complete run and the run in the package start
from the same store.

Taint. `T i` contains the variables on which the two runs may differ before step `i`. A step is *exposed* if its run in the package issues a refused query or
reads a tainted variable. The only assumption about what the package run cannot see is the **frame**: an exposed step changes, in either run, no variable
outside `W i`. Nothing is assumed about steps that are not exposed.

* `islands`: at every step the stores agree outside the taint, and every step that is not exposed has the same output in both runs.

With the trivial frame (an exposed step may change everything) this certifies little beyond the prefix; the frame is what the black-box bound of
`TakeoverPrefix` lacks.
-/

namespace OutputAssurance.Model

variable {F X V O : Type*}

/-- One step: the output and the updates (`none` keeps the old value). -/
abbrev Step (F X V O : Type*) := Prog F X V (O × (X → Option V))

/-- Answers a step receives: files from `w`, variables from the store. -/
def answers (w : Query F X → V) (σ : X → V) : Query F X → V
  | .out x => σ x
  | q => w q

/-- Store after a step. -/
def update (σ : X → V) (u : X → Option V) : X → V := fun x => (u x).getD (σ x)

/-- Store before step `i` when files are answered by `w`. -/
def store (s : ℕ → Step F X V O) (w : Query F X → V) (σ₀ : X → V) : ℕ → X → V
  | 0 => σ₀
  | i + 1 => update (store s w σ₀ i) ((s i).run (answers w (store s w σ₀ i))).2

/-- Output of step `i`. -/
def output (s : ℕ → Step F X V O) (w : Query F X → V) (σ₀ : X → V) (i : ℕ) : O :=
  ((s i).run (answers w (store s w σ₀ i))).1

/-- Exposed, as observed in the package run (`w'`): a refused query or a tainted variable was read. -/
def Exposed (s : ℕ → Step F X V O) (w' : Query F X → V) (σ₀ : X → V) (D : Set (Query F X)) (T : ℕ → Set X) (i : ℕ) : Prop :=
  ∃ q ∈ (s i).reads (answers w' (store s w' σ₀ i)), q ∈ D ∨ ∃ x ∈ T i, q = .out x

/-- **Certified islands.** `w` is the complete state, `w'` the package: they agree on every file query outside `D`. -/
theorem islands (s : ℕ → Step F X V O) (w w' : Query F X → V) (σ₀ : X → V) (D : Set (Query F X)) (T W : ℕ → Set X)
    (hw : ∀ q, (∀ x, q ≠ .out x) → q ∉ D → w' q = w q)
    -- the frame of exposed steps, in both runs
    (frame : ∀ i, Exposed s w' σ₀ D T i → ∀ x ∉ W i,
      store s w σ₀ (i + 1) x = store s w σ₀ i x ∧ store s w' σ₀ (i + 1) x = store s w' σ₀ i x)
    -- propagation: an exposed step adds its frame; any other step may clean variables that it assigns
    (prop₁ : ∀ i, Exposed s w' σ₀ D T i → T i ∪ W i ⊆ T (i + 1))
    (prop₂ : ∀ i, ¬ Exposed s w' σ₀ D T i → ∀ x ∈ T i, x ∉ T (i + 1) →
      (((s i).run (answers w' (store s w' σ₀ i))).2 x).isSome) :
    ∀ i, (∀ x ∉ T i, store s w' σ₀ i x = store s w σ₀ i x) ∧
      (¬ Exposed s w' σ₀ D T i → output s w' σ₀ i = output s w σ₀ i) := by
  -- a step that is not exposed runs identically once the stores agree outside the taint
  have same : ∀ i, (∀ x ∉ T i, store s w' σ₀ i x = store s w σ₀ i x) → ¬ Exposed s w' σ₀ D T i →
      (s i).run (answers w (store s w σ₀ i)) = (s i).run (answers w' (store s w' σ₀ i)) := by
    intro i hs he
    refine (run_eq_of_agree (s i) (w := answers w' (store s w' σ₀ i)) fun q hq => ?_).1
    have hq' : ¬ (q ∈ D ∨ ∃ x ∈ T i, q = .out x) := fun h => he ⟨q, hq, h⟩
    cases q with
    | out x => exact (hs x fun hx => hq' (.inr ⟨x, hx, rfl⟩)).symm
    | info f => exact (hw _ (by simp) fun h => hq' (.inl h)).symm
    | content f => exact (hw _ (by simp) fun h => hq' (.inl h)).symm
  have agree : ∀ i, ∀ x ∉ T i, store s w' σ₀ i x = store s w σ₀ i x := by
    intro i
    induction i with
    | zero => intro x _; rfl
    | succ i ih =>
      intro x hx
      by_cases he : Exposed s w' σ₀ D T i
      · have hT : x ∉ T i := fun h => hx (prop₁ i he (.inl h))
        have hW : x ∉ W i := fun h => hx (prop₁ i he (.inr h))
        rw [(frame i he x hW).1, (frame i he x hW).2]
        exact ih x hT
      · have e := same i ih he
        by_cases hT : x ∈ T i
        · obtain ⟨v, hv⟩ := Option.isSome_iff_exists.1 (prop₂ i he x hT hx)
          have hv' : ((s i).run (answers w (store s w σ₀ i))).2 x = some v := by rw [e]; exact hv
          show (((s i).run (answers w' (store s w' σ₀ i))).2 x).getD _ = (((s i).run (answers w (store s w σ₀ i))).2 x).getD _
          rw [hv, hv']; rfl
        · show (((s i).run (answers w' (store s w' σ₀ i))).2 x).getD _ = (((s i).run (answers w (store s w σ₀ i))).2 x).getD _
          rw [e, ih x hT]
  intro i
  refine ⟨agree i, fun he => ?_⟩
  unfold output
  rw [same i (agree i) he]

end OutputAssurance.Model
