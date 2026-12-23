import OutputAssurance.Prefix
import OutputAssurance.Hierarchy

/-!
# Limits for observers of whole transcripts, and permanent abstention

`prefix_optimal` speaks about outputs on substitutes for the first missing answer. Here the observer sees complete transcripts (every query with its answer, every output, in
order), on any environments whatsoever, the incomplete one included, as long as none of them gives the true answer to the first refused query. Environments may differ from the
complete one in other answers too, and may be chosen depending on earlier transcripts.

* `optimal_transcript`: a program with the same transcripts on all such environments whose complete output continues the certified prefix by any given `z`.
* `claim_limit`: a sound assertion about the complete output cannot exclude any continuation of the certified prefix.
* `adaptive`: choosing the environments adaptively does not help.
* `absorbing`: a location that every step reads and none overwrites turns the taint recurrence into permanent abstention; this is what the implementation does after an unbounded effect.
* `recovery`: without such a location the recurrence can certify again after the taint was the whole store.
-/

namespace OutputAssurance.Model

variable {F T V O : Type*}

/-- What an observer of an execution sees. -/
inductive Event (F T V O : Type*)
  | out (o : O) : Event F T V O
  | answer (q : Query F T) (v : V) : Event F T V O

/-- The transcript of a program on state `w`. -/
def EProg.trace (w : Query F T → V) : EProg F T V O → List (Event F T V O)
  | .done => []
  | .emit o k => .out o :: k.trace w
  | .ask q k => .answer q (w q) :: (k (w q)).trace w

/-- **Optimality for whole transcripts.** -/
theorem optimal_transcript (D : Set (Query F T)) (w : Query F T → V) (p : EProg F T V O) (q : Query F T)
    (hq : p.first D w = some q) (z : List O) :
    ∃ p' : EProg F T V O, (∀ w' : Query F T → V, w' q ≠ w q → p'.trace w' = p.trace w') ∧
      p'.certified D w = p.certified D w ∧ p'.first D w = some q ∧ p'.out w = p.certified D w ++ z := by
  classical
  induction p with
  | done => simp [EProg.first] at hq
  | emit o k ih =>
    obtain ⟨k', h1, h2, h3, h4⟩ := ih (by simpa [EProg.first] using hq)
    exact ⟨.emit o k', fun w' hw => by simp [EProg.trace, h1 w' hw], by simp [EProg.certified, h2],
      by simpa [EProg.first] using h3, by simp [EProg.out, EProg.certified, h4]⟩
  | ask r k ih =>
    by_cases hr : r ∈ D
    · have e : r = q := by simpa [EProg.first, hr] using hq
      subst e
      refine ⟨.ask r (fun v => if v = w r then emitAll z else k v), ?_, ?_, ?_, ?_⟩
      · intro w' hw
        simp [EProg.trace, hw]
      · simp [EProg.certified, hr]
      · simp [EProg.first, hr]
      · simp [EProg.out, EProg.certified, hr, out_emitAll]
    · obtain ⟨k', h1, h2, h3, h4⟩ := ih (w r) (by simpa [EProg.first, hr] using hq)
      refine ⟨.ask r (fun v => if v = w r then k' else k v), ?_, ?_, ?_, ?_⟩
      · intro w' hw
        by_cases hv : w' r = w r
        · simp [EProg.trace, hv, h1 w' hw]
        · simp [EProg.trace, hv]
      · simp [EProg.certified, hr, h2]
      · simp [EProg.first, hr, h3]
      · simp [EProg.out, EProg.certified, hr, h4]

/-- **Limit of observation.** The observer sees the transcripts on the environments `E`, none of which contains the true answer to the first refused query, and asserts that the complete
output lies in `C`. If the assertion holds for every program with these transcripts, `C` contains every continuation of the certified prefix. -/
theorem claim_limit (D : Set (Query F T)) (w : Query F T → V) (p : EProg F T V O) (q : Query F T)
    (hq : p.first D w = some q) (E : Set (Query F T → V)) (hE : ∀ w' ∈ E, w' q ≠ w q) (C : Set (List O))
    (sound : ∀ p' : EProg F T V O, (∀ w' ∈ E, p'.trace w' = p.trace w') → p'.out w ∈ C) (z : List O) :
    p.certified D w ++ z ∈ C := by
  obtain ⟨p', h1, -, -, h4⟩ := optimal_transcript D w p q hq z
  exact h4 ▸ sound p' fun w' hw => h1 w' (hE w' hw)

/-- Environments chosen one after the other, each depending on the transcripts so far. -/
def history (next : List ((Query F T → V) × List (Event F T V O)) → (Query F T → V)) (p : EProg F T V O) :
    ℕ → List ((Query F T → V) × List (Event F T V O))
  | 0 => []
  | n + 1 => history next p n ++ [(next (history next p n), p.trace (next (history next p n)))]

/-- **Adaptive choice does not help.** Unless some chosen environment contains the true answer, an indistinguishable program produces the same history. -/
theorem adaptive (D : Set (Query F T)) (w : Query F T → V) (p : EProg F T V O) (q : Query F T)
    (hq : p.first D w = some q) (next : List ((Query F T → V) × List (Event F T V O)) → (Query F T → V))
    (hn : ∀ n, next (history next p n) q ≠ w q) (z : List O) :
    ∃ p' : EProg F T V O, (∀ n, history next p' n = history next p n) ∧ p'.out w = p.certified D w ++ z := by
  obtain ⟨p', h1, -, -, h4⟩ := optimal_transcript D w p q hq z
  refine ⟨p', fun n => ?_, h4⟩
  induction n with
  | zero => rfl
  | succ n ih => simp only [history]; rw [ih, h1 _ (hn n)]

variable {X : Type*} {r : ℕ → Prop} {R A W : ℕ → Set X}

/-- **Permanent abstention.** -/
theorem absorbing {star : X} (hR : ∀ i, star ∈ R i) (hA : ∀ i, star ∉ A i) {k : ℕ} (hk : exposed r R A W k) (hW : star ∈ W k) :
    ∀ i, k < i → exposed r R A W i := by
  classical
  have ht : ∀ i, k < i → star ∈ taint r R A W i := by
    intro i
    induction i with
    | zero => intro h; omega
    | succ i ih =>
      intro h
      rw [taint_succ]
      rcases Nat.lt_or_ge k i with h' | h'
      · by_cases he : exposed r R A W i
        · rw [ite_eq_left he]; exact .inl (ih h')
        · rw [ite_eq_right he]; exact ⟨ih h', hA i⟩
      · have : i = k := by omega
        subst this
        rw [ite_eq_left hk]; exact .inr hW
  exact fun i hi => .inr ⟨star, hR i, ht i hi⟩

/-- **Recovery.** Step 0 is refused and may change everything; step 1 reads nothing and overwrites `x`; step 2 reads only `x`. The recurrence certifies steps 1 and 2. -/
theorem recovery (x : X) :
    let r : ℕ → Prop := fun i => i = 0
    let R : ℕ → Set X := fun i => if i = 2 then {x} else ∅
    let A : ℕ → Set X := fun i => if i = 1 then {x} else ∅
    let W : ℕ → Set X := fun _ => Set.univ
    exposed r R A W 0 ∧ ¬ exposed r R A W 1 ∧ ¬ exposed r R A W 2 := by
  classical
  intro r R A W
  have h0 : exposed r R A W 0 := .inl rfl
  have h1 : ¬ exposed r R A W 1 := by simp [exposed, r, R]
  refine ⟨h0, h1, ?_⟩
  have t2 : x ∉ taint r R A W 2 := by
    rw [taint_succ, ite_eq_right h1]
    simp [A]
  rintro (h | ⟨y, hy, hy'⟩)
  · simp [r] at h
  · have : y = x := by simpa [R] using hy
    exact t2 (this ▸ hy')

end OutputAssurance.Model
