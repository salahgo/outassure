PY ?= python3
export PYTHONPATH := $(CURDIR)/src
export OUTASSURE_WORK ?= $(CURDIR)/work
.PHONY: help checksums verify test images sample-check limits-check cran-check proofs
help: ## list targets
	@grep -E '^[a-z-]+:.*##' Makefile | awk -F':.*##' '{printf "  %-14s %s\n", $$1, $$2}'
verify: test ## regenerate results and plots, then cross-check estimates from individual records
	$(PY) experiments/verify.py
	$(PY) experiments/check_estimates.py
checksums: ## compare all files with SHA256SUMS
	sha256sum --quiet -c SHA256SUMS && echo "all files unchanged"
test: ## unit tests
	$(PY) -m pytest -q -p no:cacheprovider tests
images: ## build the container images
	docker build -t outassure/base:1 -f docker/base.Dockerfile docker
	docker build -t outassure/r:1 -f docker/r.Dockerfile docker
sample-check: ## 40 generated programs end to end
	mkdir -p $(OUTASSURE_WORK) && $(PY) experiments/generated.py 40 1 $(OUTASSURE_WORK)/generated.jsonl
limits-check: ## scripts that show known limits of the certificates
	$(PY) experiments/islands/boundary.py
	$(PY) experiments/islands/adversarial153.py
cran-check: ## six sampled CRAN packages from download to certificate
	$(PY) experiments/cran/check.py
proofs: ## check the Lean development and its axioms
	cd proofs && export PATH="$$HOME/.elan/bin:$$PATH" && lake exe cache get && lake build && bash check_axioms.sh
