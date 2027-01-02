import OutputAssurance.Transcript

/-!
# Stable installations

An installation is a set `S` of packages. A query is about one package or about none (`about`). The answer to a query about a package
depends only on whether the package is installed: `full` if it is, `bare` if it is not. Installing further packages therefore changes
only answers about these packages. A query is *open* in `S` if it is about a package that `S` lacks.

* `stable_output`: a run without an open query emits the same in every larger installation. No manifest of the larger one is needed.
* `open_prefix`: what a run emits before its first open query is the beginning of the output in every larger installation.
* `asked_mem`: the package of the first open query belongs to every stable installation that contains `S`.
* `grow_least`: starting from `S₀`, install the package of the first open query with what it requires, and repeat. If this stops, the
  result is stable and contained in every stable installation, closed under requirements, that contains `S₀`: the least one.
* `open_tight`: if the first open query has another answer once its package is installed, an observer of the run cannot exclude any
  output after the prefix: some program with the same transcript has it. So the certificate cannot be extended by observation.
* `open_tight_all`: one such program serves for all larger installations that contain the package.
* `grow_stops`: with finitely many packages it stops after at most as many rounds as there are packages.

Not covered: that a real installation behaves in this way (a package only adds its own directory), and that the trace shows every query.
-/

namespace OutputAssurance.Model

variable {F T V O N : Type*}

/-- The answers in the installation `S`. -/
noncomputable def inst (about : Query F T → Option N) (full bare : Query F T → V) (S : Set N) : Query F T → V := by
  classical exact fun q => match about q with
    | none => bare q
    | some n => if n ∈ S then full q else bare q

/-- Queries about packages that `S` lacks. -/
def Open (about : Query F T → Option N) (S : Set N) : Set (Query F T) := {q | ∃ n, about q = some n ∧ n ∉ S}

/-- No open query is issued. -/
def Stable (about : Query F T → Option N) (full bare : Query F T → V) (p : EProg F T V O) (S : Set N) : Prop :=
  p.first (Open about S) (inst about full bare S) = none

variable {about : Query F T → Option N} {full bare : Query F T → V} {S U : Set N}

/-- Queries that are not open in `S` have the same answer in every larger installation. -/
theorem inst_agree (hSU : S ⊆ U) {q : Query F T} (hq : q ∉ Open about S) : inst about full bare U q = inst about full bare S q := by
  classical
  unfold inst
  cases h : about q with
  | none => rfl
  | some n =>
    have hn : n ∈ S := by
      by_contra hc
      exact hq ⟨n, h, hc⟩
    simp [hn, hSU hn]

/-- **Prefix.** What is emitted before the first open query begins the output of every larger installation. -/
theorem open_prefix (hSU : S ⊆ U) (p : EProg F T V O) :
    p.certified (Open about S) (inst about full bare S) <+: p.out (inst about full bare U) := by
  classical
  induction p with
  | done => simp [EProg.certified, EProg.out]
  | emit o k ih => simpa [EProg.certified, EProg.out] using ih
  | ask q k ih =>
    by_cases h : q ∈ Open about S
    · simp [EProg.certified, h]
    · simpa [EProg.certified, EProg.out, h, inst_agree hSU h] using ih (inst about full bare S q)

/-- **Certificate without a manifest.** A run without an open query emits the same in every larger installation. -/
theorem stable_output (hSU : S ⊆ U) (p : EProg F T V O) (h : Stable about full bare p S) :
    p.out (inst about full bare U) = p.out (inst about full bare S) := by
  classical
  unfold Stable at h
  induction p with
  | done => rfl
  | emit o k ih => simpa [EProg.out] using ih (by simpa [EProg.first] using h)
  | ask q k ih =>
    by_cases hq : q ∈ Open about S
    · simp [EProg.first, hq] at h
    · have h' : (k (inst about full bare S q)).first (Open about S) (inst about full bare S) = none := by simpa [EProg.first, hq] using h
      simpa [EProg.out, inst_agree hSU hq] using ih _ h'

/-- **The package asked for first is needed.** It belongs to every stable installation that contains `S`. -/
theorem asked_mem (hSU : S ⊆ U) (p : EProg F T V O) {q : Query F T} {n : N}
    (hq : p.first (Open about S) (inst about full bare S) = some q) (hn : about q = some n) (hU : Stable about full bare p U) : n ∈ U := by
  classical
  unfold Stable at hU
  induction p with
  | done => simp [EProg.first] at hq
  | emit o k ih => exact ih (by simpa [EProg.first] using hq) (by simpa [EProg.first] using hU)
  | ask r k ih =>
    by_cases hr : r ∈ Open about S
    · have : r = q := by simpa [EProg.first, hr] using hq
      subst this
      by_contra hc
      have hrU : r ∈ Open about U := ⟨n, hn, hc⟩
      simp [EProg.first, hrU] at hU
    · have hrU : r ∉ Open about U := fun ⟨m, hm, hmU⟩ => hr ⟨m, hm, fun hmS => hmU (hSU hmS)⟩
      refine ih (inst about full bare S r) (by simpa [EProg.first, hr] using hq) ?_
      have := hU
      simp only [EProg.first, hrU, ite_false, inst_agree hSU hr] at this
      exact this

/-- The first open query is open. -/
theorem first_mem (D : Set (Query F T)) (w : Query F T → V) (p : EProg F T V O) {q : Query F T} (h : p.first D w = some q) : q ∈ D := by
  classical
  induction p with
  | done => simp [EProg.first] at h
  | emit o k ih => exact ih (by simpa [EProg.first] using h)
  | ask r k ih =>
    by_cases hr : r ∈ D
    · have : r = q := by simpa [EProg.first, hr] using h
      exact this ▸ hr
    · exact ih _ (by simpa [EProg.first, hr] using h)

/-- One round: install the package of the first open query with everything it requires (`cl`). A stable installation stays as it is. -/
noncomputable def grow (about : Query F T → Option N) (full bare : Query F T → V) (cl : Set N → Set N) (p : EProg F T V O) (S : Set N) : Set N := by
  classical exact match p.first (Open about S) (inst about full bare S) with
    | none => S
    | some q => match about q with
      | none => S
      | some n => cl (insert n S)

/-- `cl` adds requirements: it is a closure operator. -/
structure Requirements (cl : Set N → Set N) : Prop where
  sub : ∀ S, S ⊆ cl S
  mono : ∀ {S U}, S ⊆ U → cl S ⊆ cl U
  idem : ∀ S, cl (cl S) = cl S

theorem sub_grow {cl : Set N → Set N} (hc : Requirements cl) (p : EProg F T V O) : S ⊆ grow about full bare cl p S := by
  classical
  unfold grow
  split
  · exact subset_rfl
  · split
    · exact subset_rfl
    · exact (Set.subset_insert _ _).trans (hc.sub _)

theorem grow_sub {cl : Set N → Set N} (hc : Requirements cl) (p : EProg F T V O) (hSU : S ⊆ U) (hclU : cl U = U)
    (hU : Stable about full bare p U) : grow about full bare cl p S ⊆ U := by
  classical
  unfold grow
  split
  · exact hSU
  · rename_i q hq
    split
    · exact hSU
    · rename_i n hn
      have hnU : n ∈ U := asked_mem hSU p hq hn hU
      calc cl (insert n S) ⊆ cl U := hc.mono (Set.insert_subset hnU hSU)
        _ = U := hclU

/-- A round changes nothing exactly if the installation is stable. -/
theorem grow_eq_iff {cl : Set N → Set N} (hc : Requirements cl) (p : EProg F T V O) :
    grow about full bare cl p S = S ↔ Stable about full bare p S := by
  classical
  constructor
  · intro h
    unfold Stable
    by_contra hne
    obtain ⟨q, hq⟩ := Option.ne_none_iff_exists'.1 hne
    obtain ⟨n, hn, hnS⟩ := first_mem _ _ p hq
    have : grow about full bare cl p S = cl (insert n S) := by unfold grow; simp [hq, hn]
    rw [this] at h
    exact hnS (h ▸ hc.sub _ (Set.mem_insert n S))
  · intro h
    unfold Stable at h
    unfold grow
    simp [h]

/-- **Least stable installation.** Every round stays inside every stable installation that contains the start; so if a round changes
nothing, the installation reached is stable and the least one. -/
theorem grow_least {cl : Set N → Set N} (hc : Requirements cl) (p : EProg F T V O) (S₀ : Set N) (k : ℕ)
    (hk : grow about full bare cl p ((grow about full bare cl p)^[k] S₀) = (grow about full bare cl p)^[k] S₀) :
    Stable about full bare p ((grow about full bare cl p)^[k] S₀) ∧
      ∀ U, S₀ ⊆ U → cl U = U → Stable about full bare p U → (grow about full bare cl p)^[k] S₀ ⊆ U := by
  refine ⟨(grow_eq_iff hc p).1 hk, fun U hU hcl hst => ?_⟩
  clear hk
  induction k with
  | zero => simpa using hU
  | succ k ih =>
    rw [Function.iterate_succ_apply']
    exact grow_sub hc p ih hcl hst

/-- **It stops.** With finitely many packages, as many rounds as there are packages reach a stable installation. -/
theorem grow_stops [Fintype N] {cl : Set N → Set N} (hc : Requirements cl) (p : EProg F T V O) (S₀ : Set N) :
    Stable about full bare p ((grow about full bare cl p)^[Fintype.card N] S₀) := by
  classical
  set g := grow about full bare cl p with hg
  have key : ∀ k, (∃ j ≤ k, g (g^[j] S₀) = g^[j] S₀) ∨ k + 1 ≤ (g^[k + 1] S₀).ncard := by
    intro k
    induction k with
    | zero =>
      by_cases h : g S₀ = S₀
      · exact Or.inl ⟨0, le_rfl, by simpa using h⟩
      · right
        have hs : S₀ ⊂ g S₀ := lt_of_le_of_ne (sub_grow hc p) (Ne.symm h)
        have := Set.ncard_lt_ncard hs (Set.toFinite _)
        simpa using by omega
    | succ k ih =>
      rcases ih with ⟨j, hj, h⟩ | h
      · exact Or.inl ⟨j, by omega, h⟩
      · by_cases he : g (g^[k + 1] S₀) = g^[k + 1] S₀
        · exact Or.inl ⟨k + 1, le_rfl, he⟩
        · right
          have hs : g^[k + 1] S₀ ⊂ g (g^[k + 1] S₀) := lt_of_le_of_ne (sub_grow hc p) (Ne.symm he)
          have := Set.ncard_lt_ncard hs (Set.toFinite _)
          rw [Function.iterate_succ_apply']
          omega
  have fix : ∀ j k, j ≤ k → g (g^[j] S₀) = g^[j] S₀ → g^[k] S₀ = g^[j] S₀ := by
    intro j k hjk h
    induction k, hjk using Nat.le_induction with
    | base => rfl
    | succ k _ ih => rw [Function.iterate_succ_apply', ih, h]
  rcases key (Fintype.card N) with ⟨j, hj, h⟩ | h
  · rw [fix j _ hj h]
    exact (grow_eq_iff hc p).1 h
  · exfalso
    have := Set.ncard_le_ncard (Set.subset_univ (g^[Fintype.card N + 1] S₀)) (Set.toFinite _)
    rw [Set.ncard_univ, Nat.card_eq_fintype_card] at this
    omega

/-- **Number of rounds.** As many rounds as there are packages outside the start reach a stable installation; with the run that finds no open query these are `|N \ S₀| + 1` runs.
`N` holds the packages that can be installed. A name that cannot be installed is a query about no package (`about q = none`): its answer is the same in every installation considered. -/
theorem grow_stops_outside [Fintype N] {cl : Set N → Set N} (hc : Requirements cl) (p : EProg F T V O) (S₀ : Set N) :
    Stable about full bare p ((grow about full bare cl p)^[(S₀ᶜ).ncard] S₀) := by
  classical
  set g := grow about full bare cl p with hg
  have key : ∀ k, (∃ j ≤ k, g (g^[j] S₀) = g^[j] S₀) ∨ S₀.ncard + k + 1 ≤ (g^[k + 1] S₀).ncard := by
    intro k
    induction k with
    | zero =>
      by_cases h : g S₀ = S₀
      · exact Or.inl ⟨0, le_rfl, by simpa using h⟩
      · right
        have hs : S₀ ⊂ g S₀ := lt_of_le_of_ne (sub_grow hc p) (Ne.symm h)
        have := Set.ncard_lt_ncard hs (Set.toFinite _)
        simpa using by omega
    | succ k ih =>
      rcases ih with ⟨j, hj, h⟩ | h
      · exact Or.inl ⟨j, by omega, h⟩
      · by_cases he : g (g^[k + 1] S₀) = g^[k + 1] S₀
        · exact Or.inl ⟨k + 1, le_rfl, he⟩
        · right
          have hs : g^[k + 1] S₀ ⊂ g (g^[k + 1] S₀) := lt_of_le_of_ne (sub_grow hc p) (Ne.symm he)
          have := Set.ncard_lt_ncard hs (Set.toFinite _)
          rw [Function.iterate_succ_apply']
          omega
  have fix : ∀ j k, j ≤ k → g (g^[j] S₀) = g^[j] S₀ → g^[k] S₀ = g^[j] S₀ := by
    intro j k hjk h
    induction k, hjk using Nat.le_induction with
    | base => rfl
    | succ k _ ih => rw [Function.iterate_succ_apply', ih, h]
  have total : S₀.ncard + (S₀ᶜ).ncard = Nat.card N := Set.ncard_add_ncard_compl S₀ (Set.toFinite _) (Set.toFinite _)
  rcases key (S₀ᶜ).ncard with ⟨j, hj, h⟩ | h
  · rw [fix j _ hj h]
    exact (grow_eq_iff hc p).1 h
  · exfalso
    have := Set.ncard_le_ncard (Set.subset_univ (g^[(S₀ᶜ).ncard + 1] S₀)) (Set.toFinite _)
    rw [Set.ncard_univ] at this
    omega

/-- **The result does not depend on what else is installed.** The least stable installation and every installation that contains it give the same output. -/
theorem least_output {cl : Set N → Set N} (p : EProg F T V O) (k : ℕ) (S₀ : Set N)
    (hst : Stable about full bare p ((grow about full bare cl p)^[k] S₀)) (hU : (grow about full bare cl p)^[k] S₀ ⊆ U) :
    p.out (inst about full bare U) = p.out (inst about full bare ((grow about full bare cl p)^[k] S₀)) := stable_output hU p hst

/-- Up to its first open query a run is the same in every larger installation. -/
theorem open_same (hSU : S ⊆ U) (p : EProg F T V O) :
    p.first (Open about S) (inst about full bare U) = p.first (Open about S) (inst about full bare S) ∧
      p.certified (Open about S) (inst about full bare U) = p.certified (Open about S) (inst about full bare S) := by
  classical
  induction p with
  | done => simp [EProg.first, EProg.certified]
  | emit o k ih => simpa [EProg.first, EProg.certified] using ih
  | ask q k ih =>
    by_cases h : q ∈ Open about S
    · simp [EProg.first, EProg.certified, h]
    · simpa [EProg.first, EProg.certified, h, inst_agree hSU h] using ih (inst about full bare S q)

/-- **Tightness.** A run with an open query `q` about `n`, whose answer changes when `n` is installed, says nothing about the output after the prefix. -/
theorem open_tight (hSU : S ⊆ U) (p : EProg F T V O) {q : Query F T} {n : N} (hq : p.first (Open about S) (inst about full bare S) = some q)
    (hn : about q = some n) (hnU : n ∈ U) (hne : bare q ≠ full q) (z : List O) :
    ∃ p' : EProg F T V O, p'.trace (inst about full bare S) = p.trace (inst about full bare S) ∧
      p'.out (inst about full bare U) = p.certified (Open about S) (inst about full bare S) ++ z := by
  classical
  obtain ⟨hf, hc⟩ := open_same (full := full) (bare := bare) hSU p
  obtain ⟨m, hm, hmS⟩ := first_mem _ _ p hq
  have hmn : m = n := by simpa [hn] using hm.symm
  subst hmn
  obtain ⟨p', h1, -, -, h4⟩ := optimal_transcript (Open about S) (inst about full bare U) p q (hf.trans hq) z
  refine ⟨p', h1 _ ?_, by rw [h4, hc]⟩
  simpa [inst, hn, hmS, hnU] using hne

/-- **Tightness with one witness.** One program serves for all larger installations that contain `n`: it has the same transcript in `S`, and in each of them it emits the prefix
followed by `z`. -/
theorem open_tight_all (p : EProg F T V O) {q : Query F T} {n : N} (hq : p.first (Open about S) (inst about full bare S) = some q)
    (hn : about q = some n) (hne : bare q ≠ full q) (z : List O) :
    ∃ p' : EProg F T V O, p'.trace (inst about full bare S) = p.trace (inst about full bare S) ∧
      ∀ U : Set N, S ⊆ U → n ∈ U → p'.out (inst about full bare U) = p.certified (Open about S) (inst about full bare S) ++ z := by
  classical
  induction p with
  | done => simp [EProg.first] at hq
  | emit o k ih =>
    obtain ⟨k', h1, h2⟩ := ih (by simpa [EProg.first] using hq)
    exact ⟨.emit o k', by simp [EProg.trace, h1], fun U hS hU => by simp [EProg.out, EProg.certified, h2 U hS hU]⟩
  | ask r k ih =>
    by_cases hr : r ∈ Open about S
    · have e : r = q := by simpa [EProg.first, hr] using hq
      subst e
      have hnS : n ∉ S := by
        obtain ⟨m, hm, hmS⟩ := hr
        have : m = n := by simpa [hn] using hm.symm
        exact this ▸ hmS
      have hS : inst about full bare S r = bare r := by simp [inst, hn, hnS]
      refine ⟨.ask r (fun v => if v = bare r then k v else emitAll z), by simp [EProg.trace, hS], fun U _ hU => ?_⟩
      have hF : inst about full bare U r = full r := by simp [inst, hn, hU]
      simp [EProg.out, EProg.certified, hr, hF, Ne.symm hne, out_emitAll]
    · obtain ⟨k', h1, h2⟩ := ih (inst about full bare S r) (by simpa [EProg.first, hr] using hq)
      refine ⟨.ask r (fun v => if v = inst about full bare S r then k' else k v), by simp [EProg.trace, h1], fun U hS hU => ?_⟩
      simp [EProg.out, EProg.certified, hr, inst_agree hS hr, h2 U hS hU]

end OutputAssurance.Model
