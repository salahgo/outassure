import OutputAssurance.Dependence

/-!
# The assurance hierarchy

The certificates of the island analysis depend on the frames only through the taint. For fixed observations (which steps were refused a query, what each step
read, what it assigns outright) let `taint W` be the taint computed with frames `W`.

* `mono`: smaller frames give less taint and certify more steps: certificates are antitone in the frame.
* `prefix_always`: the steps before the first refusal are certified under *every* frame.
* `universal_frame`: if an exposed step may change everything, no later step that reads the store is certified, as long as every step in between reads the store too.
  Observation alone therefore corresponds to the largest frame, and program knowledge to smaller ones.
* `analysis_sound`: the certificates computed this way are sound if the inputs over-approximate what happened and the frames hold.
* `Exposed_of`: the abstraction used here refines the operational notion of `TakeoverIslands`.
-/

namespace OutputAssurance.Model

open Classical in
/-- Taint before step `i`: refused steps `r`, observed reads `R`, outright assignments `A`, frames `W`. -/
noncomputable def taint {X : Type*} (r : ℕ → Prop) (R A W : ℕ → Set X) : ℕ → Set X
  | 0 => ∅
  | i + 1 => if r i ∨ (R i ∩ taint r R A W i).Nonempty then taint r R A W i ∪ W i else taint r R A W i \ A i

/-- Exposed under frames `W`. -/
def exposed {X : Type*} (r : ℕ → Prop) (R A W : ℕ → Set X) (i : ℕ) : Prop := r i ∨ (R i ∩ taint r R A W i).Nonempty

variable {X : Type*} {r : ℕ → Prop} {R A W W' : ℕ → Set X}

theorem taint_succ (i : ℕ) : taint r R A W (i + 1) =
    open Classical in if exposed r R A W i then taint r R A W i ∪ W i else taint r R A W i \ A i := by
  simp only [taint, exposed]
  congr

/-- **Monotonicity.** Larger frames give more taint and expose more steps. -/
theorem mono (h : ∀ i, W i ⊆ W' i) : ∀ i, taint r R A W i ⊆ taint r R A W' i ∧ (exposed r R A W i → exposed r R A W' i) := by
  classical
  have key : ∀ i, taint r R A W i ⊆ taint r R A W' i → (exposed r R A W i → exposed r R A W' i) := by
    intro i ht he
    rcases he with he | ⟨x, hx, hx'⟩
    · exact .inl he
    · exact .inr ⟨x, hx, ht hx'⟩
  intro i
  induction i with
  | zero => exact ⟨by simp [taint], key 0 (by simp [taint])⟩
  | succ i ih =>
    have hs : taint r R A W (i + 1) ⊆ taint r R A W' (i + 1) := by
      rw [taint_succ, taint_succ]
      by_cases he : exposed r R A W i
      · rw [ite_eq_left he, ite_eq_left (ih.2 he)]
        exact Set.union_subset_union ih.1 (h i)
      · rw [ite_eq_right he]
        by_cases he' : exposed r R A W' i
        · rw [ite_eq_left he']
          exact fun x hx => .inl (ih.1 hx.1)
        · rw [ite_eq_right he']
          exact fun x hx => ⟨ih.1 hx.1, hx.2⟩
    exact ⟨hs, key _ hs⟩

/-- **The prefix is certified under every frame.** -/
theorem prefix_always (i : ℕ) (h : ∀ j ≤ i, ¬ r j) : ¬ exposed r R A W i := by
  classical
  have ht : ∀ j ≤ i, taint r R A W j = ∅ := by
    intro j
    induction j with
    | zero => intro _; rfl
    | succ j ih =>
      intro hj
      have e := ih (by omega)
      rw [taint_succ, ite_eq_right, e]
      · simp
      · rintro (h' | ⟨x, -, hx⟩)
        · exact h j (by omega) h'
        · rw [e] at hx; exact hx
  rintro (h' | ⟨x, -, hx⟩)
  · exact h i le_rfl h'
  · rw [ht i le_rfl] at hx; exact hx

/-- **The largest frame certifies nothing after a refusal** that depends on the store. -/
theorem universal_frame (hW : ∀ i, W i = Set.univ) {k i : ℕ} (hk : r k) (hki : k < i) (hR : ∀ j, k < j → j ≤ i → (R j).Nonempty) :
    exposed r R A W i := by
  classical
  have ht : ∀ j, k < j → j ≤ i → taint r R A W j = Set.univ := by
    intro j
    induction j with
    | zero => intro h; omega
    | succ j ih =>
      intro h1 h2
      have he : exposed r R A W j := by
        rcases Nat.lt_or_ge k j with h | h
        · obtain ⟨x, hx⟩ := hR j h (by omega)
          exact .inr ⟨x, hx, by rw [ih h (by omega)]; trivial⟩
        · have : j = k := by omega
          exact .inl (this ▸ hk)
      rw [taint_succ, ite_eq_left he, hW]
      simp
  obtain ⟨x, hx⟩ := hR i hki le_rfl
  exact .inr ⟨x, hx, by rw [ht i hki le_rfl]; trivial⟩

/-- The computed notion covers the operational one: if `r` holds for every refused step and `R i` contains the variables step `i` read, a step that is exposed in the
sense of `TakeoverIslands` is exposed here. -/
theorem Exposed_of {F V O : Type*} (s : ℕ → Step F X V O) (w' : Query F X → V) (σ₀ : X → V) (D : Set (Query F X))
    (hr : ∀ i, (∃ q ∈ (s i).reads (answers w' (store s w' σ₀ i)), q ∈ D) → r i)
    (hR : ∀ i x, Query.out x ∈ (s i).reads (answers w' (store s w' σ₀ i)) → x ∈ R i) (i : ℕ)
    (h : Exposed s w' σ₀ D (taint r R A W) i) : exposed r R A W i := by
  obtain ⟨q, hq, hD | ⟨x, hx, rfl⟩⟩ := h
  · exact .inl (hr i ⟨q, hq, hD⟩)
  · exact .inr ⟨x, hR i x hq, hx⟩

/-- **Soundness of the computed certificates.** The analysis is given over-approximations: `r` covers every refused step, `R i` every variable step `i` read, `A i` only variables it
assigned, and `W i` the frame of every step that is exposed in the operational sense. Then every step it certifies has the output of the complete run. -/
theorem analysis_sound {F V O : Type*} (s : ℕ → Step F X V O) (w w' : Query F X → V) (σ₀ : X → V) (D : Set (Query F X))
    (hw : ∀ q, (∀ x, q ≠ .out x) → q ∉ D → w' q = w q)
    (hr : ∀ i, (∃ q ∈ (s i).reads (answers w' (store s w' σ₀ i)), q ∈ D) → r i)
    (hR : ∀ i x, Query.out x ∈ (s i).reads (answers w' (store s w' σ₀ i)) → x ∈ R i)
    (hA : ∀ i, ∀ x ∈ A i, (((s i).run (answers w' (store s w' σ₀ i))).2 x).isSome)
    (frame : ∀ i, Exposed s w' σ₀ D (taint r R A W) i → ∀ x ∉ W i,
      store s w σ₀ (i + 1) x = store s w σ₀ i x ∧ store s w' σ₀ (i + 1) x = store s w' σ₀ i x)
    (i : ℕ) (hi : ¬ exposed r R A W i) : output s w' σ₀ i = output s w σ₀ i := by
  classical
  refine (islands s w w' σ₀ D (taint r R A W) W hw frame ?_ ?_ i).2 fun h => hi (Exposed_of s w' σ₀ D hr hR i h)
  · intro j hj
    rw [taint_succ, ite_eq_left (Exposed_of s w' σ₀ D hr hR j hj)]
  · intro j _ x hx hx'
    by_cases he : exposed r R A W j
    · rw [taint_succ, ite_eq_left he] at hx'
      exact absurd (.inl hx) hx'
    · rw [taint_succ, ite_eq_right he] at hx'
      exact hA j x (by by_contra h; exact hx' ⟨hx, h⟩)

end OutputAssurance.Model
