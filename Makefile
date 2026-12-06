.PHONY: setup baseline generate replay package validate harbor report judge test
setup:      ; pip install -e . && pip install -r requirements.lock
baseline:   ; taskforge baseline --repo click
generate:   ; taskforge generate --repo click --n 5        # needs GEMINI_API_KEY (or the relay)
replay:     ; taskforge generate --repo click --mode replay # offline, from cache/llm
package:    ; taskforge package --repo click
harbor:     ; taskforge harbor --repo click                  # exact nop/oracle matrix
report:     ; taskforge report --repo click
test:       ; pytest -q tests/
validate:   test harbor report
# Standardized judge run: only Docker needed on the host.
judge:
	docker build -t taskforge-judge -f Dockerfile.judge .
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v $(PWD):$(PWD) -w $(PWD) taskforge-judge \
	  bash -c "pytest -q tests/ && taskforge harbor --repo click && taskforge report --repo click"
