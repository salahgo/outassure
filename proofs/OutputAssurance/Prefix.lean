import OutputAssurance.Model

/-!
# What a flagged run still guarantees, and why no observer can guarantee more

Programs now emit outputs while they run. The *certified prefix* of a run in a package is everything emitted before the first
refused query.

* `certified_prefix`: it is a prefix of the output of the complete run, for every state (hence after every edit).
* `certified_all`: without a refusal it is the whole output.
* `prefix_optimal`: let an observer re-run the program on any set `S` of guessed contents for the first refused query that does not
  contain the true content. For every continuation `z` there is a program that the observer cannot distinguish from the given one (same
  runs on every guess, same certified prefix) and whose complete output is the certified prefix followed by `z`. So nothing beyond the
  certified prefix, not even whether anything follows, can be asserted soundly from such observations.
* `clearing_needs_all`: hence a sound observer that certifies more has tried the true content; with `n` possible contents it needs `n` runs.
-/

namespace OutputAssurance.Model

/-- Programs that emit outputs while running. -/
inductive EProg (F T V O : Type*)
  | done : EProg F T V O
  | emit (o : O) (k : EProg F T V O) : EProg F T V O
  | ask (q : Query F T) (k : V → EProg F T V O) : EProg F T V O

variable {F T V O : Type*}

/-- Everything the program emits on state `w`. -/
def EProg.out (w : Query F T → V) : EProg F T V O → List O
  | .done => []
  | .emit o k => o :: k.out w
  | .ask q k => (k (w q)).out w

/-- Queries issued on state `w`. -/
def EProg.reads (w : Query F T → V) : EProg F T V O → List (Query F T)
  | .done => []
  | .emit _ k => k.reads w
  | .ask q k => q :: (k (w q)).reads w

/-- What the run in the package emits before its first refusal. -/
noncomputable def EProg.certified (D : Set (Query F T)) (w : Query F T → V) : EProg F T V O → List O := by
  classical exact fun p => match p with
    | .done => []
    | .emit o k => o :: k.certified D w
    | .ask q k => if q ∈ D then [] else (k (w q)).certified D w

/-- The first refused query. -/
noncomputable def EProg.first (D : Set (Query F T)) (w : Query F T → V) : EProg F T V O → Option (Query F T) := by
  classical exact fun p => match p with
    | .done => none
    | .emit _ k => k.first D w
    | .ask q k => if q ∈ D then some q else (k (w q)).first D w

/-- **Certified prefix.** What a run in the package emits before its first refusal is a prefix of the complete run's output. -/
theorem certified_prefix (D : Set (Query F T)) (w : Query F T → V) (p : EProg F T V O) : p.certified D w <+: p.out w := by
  classical
  induction p with
  | done => simp [EProg.certified, EProg.out]
  | emit o k ih => simpa [EProg.certified, EProg.out] using ih
  | ask q k ih =>
    by_cases h : q ∈ D
    · simp [EProg.certified, h]
    · simpa [EProg.certified, EProg.out, h] using ih (w q)

/-- Without a refusal the whole output is certified. -/
theorem certified_all (D : Set (Query F T)) (w : Query F T → V) (p : EProg F T V O) (h : p.first D w = none) :
    p.certified D w = p.out w := by
  classical
  induction p with
  | done => simp [EProg.certified, EProg.out]
  | emit o k ih => simpa [EProg.certified, EProg.out] using ih (by simpa [EProg.first] using h)
  | ask q k ih =>
    by_cases hq : q ∈ D
    · simp [EProg.first, hq] at h
    · simpa [EProg.certified, EProg.out, hq] using ih (w q) (by simpa [EProg.first, hq] using h)

/-- The state in which query `q` has the guessed answer `v`. -/
noncomputable def guess (w : Query F T → V) (q : Query F T) (v : V) : Query F T → V := by
  classical exact fun r => if r = q then v else w r

/-- A program that emits a given list. -/
def emitAll : List O → EProg F T V O
  | [] => .done
  | o :: l => .emit o (emitAll l)

theorem out_emitAll (w : Query F T → V) (l : List O) : (emitAll l : EProg F T V O).out w = l := by
  induction l with
  | nil => rfl
  | cons o l ih => simp [emitAll, EProg.out, ih]

/-- **Optimality.** No set of guessed contents that misses the true one says anything about what follows the certified prefix. -/
theorem prefix_optimal (D : Set (Query F T)) (w : Query F T → V) (p : EProg F T V O) (q : Query F T)
    (hq : p.first D w = some q) (S : Set V) (hS : w q ∉ S) (z : List O) :
    ∃ p' : EProg F T V O, (∀ v ∈ S, p'.out (guess w q v) = p.out (guess w q v)) ∧
      p'.certified D w = p.certified D w ∧ p'.first D w = some q ∧ p'.out w = p.certified D w ++ z := by
  classical
  induction p with
  | done => simp [EProg.first] at hq
  | emit o k ih =>
    obtain ⟨k', h1, h2, h3, h4⟩ := ih (by simpa [EProg.first] using hq)
    exact ⟨.emit o k', fun v hv => by simp [EProg.out, h1 v hv], by simp [EProg.certified, h2],
      by simpa [EProg.first] using h3, by simp [EProg.out, EProg.certified, h4]⟩
  | ask r k ih =>
    by_cases hr : r ∈ D
    · have e : r = q := by simpa [EProg.first, hr] using hq
      subst e
      refine ⟨.ask r (fun v => if v = w r then emitAll z else k v), ?_, ?_, ?_, ?_⟩
      · intro v hv
        have hne : v ≠ w r := fun h => hS (h ▸ hv)
        simp [EProg.out, guess, hne]
      · simp [EProg.certified, hr]
      · simp [EProg.first, hr]
      · simp [EProg.out, EProg.certified, hr, out_emitAll]
    · have hne : r ≠ q := by
        rintro rfl
        have : ∀ (p : EProg F T V O) s, p.first D w = some s → s ∈ D := by
          intro p
          induction p with
          | done => intro s h; simp [EProg.first] at h
          | emit o k ih => intro s h; exact ih s (by simpa [EProg.first] using h)
          | ask t k ih =>
            intro s h
            by_cases ht : t ∈ D
            · have : t = s := by simpa [EProg.first, ht] using h
              exact this ▸ ht
            · exact ih (w t) s (by simpa [EProg.first, ht] using h)
        exact hr (this _ _ hq)
      obtain ⟨k', h1, h2, h3, h4⟩ := ih (w r) (by simpa [EProg.first, hr] using hq)
      -- only the branch taken on the true answer of `r` changes; guesses for `q` leave the answer of `r` alone
      refine ⟨.ask r (fun v => if v = w r then k' else k v), ?_, ?_, ?_, ?_⟩
      · intro v hv
        have hg : guess w q v r = w r := by simp [guess, hne]
        simp [EProg.out, hg, h1 v hv]
      · simp [EProg.certified, hr, h2]
      · simp [EProg.first, hr, h3]
      · simp [EProg.out, EProg.certified, hr, h4]

/-- An observer sees the certified prefix and the outputs on the guesses `S`, and asserts a list to be a prefix of the complete output. -/
theorem clearing_needs_all (D : Set (Query F T)) (w : Query F T → V) (p : EProg F T V O) (q : Query F T)
    (hq : p.first D w = some q) (S : Set V) (claim : List O)
    (sound : ∀ p' : EProg F T V O, (∀ v ∈ S, p'.out (guess w q v) = p.out (guess w q v)) →
      p'.certified D w = p.certified D w → p'.first D w = some q → claim <+: p'.out w)
    (more : (p.certified D w).length < claim.length) : w q ∈ S := by
  by_contra hS
  obtain ⟨p', h1, h2, h3, h4⟩ := prefix_optimal D w p q hq S hS []
  have := (sound p' h1 h2 h3).length_le
  rw [h4] at this
  simp at this
  omega

end OutputAssurance.Model
