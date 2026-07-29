.PHONY: install test demo demo-safe

install:
	python -m pip install -e .

test:
	python -m unittest discover -s tests -v

demo:
	surge-budget \
		--current examples/current-deployment.yaml \
		--candidate examples/candidate-deployment.yaml \
		--quota examples/quota-tight.yaml

demo-safe:
	surge-budget \
		--current examples/current-deployment.yaml \
		--candidate examples/candidate-deployment.yaml \
		--quota examples/quota-safe.yaml

