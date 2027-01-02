PY ?= python3
export PYTHONPATH := $(CURDIR)/src
export OUTASSURE_WORK ?= $(CURDIR)/work
.PHONY: help checksums verify test images census-check stable-check stable-fuzz attack-check sample-check limits-check cran-check proofs
help: ## list targets
	@grep -E '^[a-z-]+:.*##' Makefile | awk -F':.*##' '{printf "  %-14s %s\n", $$1, $$2}'
verify: test ## regenerate all results and plots from the records, then count the main results with separate code
	$(PY) experiments/census/verify.py
	$(PY) experiments/census/check_census.py
	$(PY) experiments/verify.py
	$(PY) experiments/check_estimates.py
checksums: ## compare all files with SHA256SUMS
	sha256sum --quiet -c SHA256SUMS && echo "all files unchanged"
test: ## unit tests
	$(PY) -m pytest -q -p no:cacheprovider tests
images: ## build the container images
	docker build -t outassure/base:1 -f docker/base.Dockerfile docker
	docker build -t outassure/r:1 -f docker/r.Dockerfile docker
census-check: ## tests of the census programs and of the command `stable`, then seven packages from the download to the final verdicts
	mkdir -p $(OUTASSURE_WORK)/census
	$(PY) experiments/census/test_hide.py
	$(PY) experiments/census/test_absent.py
	$(PY) experiments/census/test_stable.py
	$(PY) experiments/census/replay.py
stable-check: ## stable installations of the examples of six packages, from the download, against the records
	$(PY) experiments/census/stable_check.py
stable-fuzz: ## random tests of the command `stable`
	$(PY) experiments/census/fuzz_stable.py
attack-check: ## programs that try to evade the monitor
	$(PY) experiments/attack164.py
sample-check: ## 40 generated programs end to end
	mkdir -p $(OUTASSURE_WORK) && $(PY) experiments/generated.py 40 1 $(OUTASSURE_WORK)/generated.jsonl
limits-check: ## scripts that show known limits of the older step certificates
	$(PY) experiments/islands/boundary.py
	$(PY) experiments/islands/adversarial153.py
cran-check: ## printed output of six CRAN packages from download to certificate
	$(PY) experiments/cran/check.py
proofs: ## check the Lean development and its axioms
	cd proofs && export PATH="$$HOME/.elan/bin:$$PATH" && lake exe cache get && lake build && bash check_axioms.sh
