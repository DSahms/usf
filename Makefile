.PHONY: accept-0 accept-1 accept-15 accept-2 accept-3 accept-4 test lint db-check

accept-0:
	pytest acceptance/accept-00 -v --import-mode=importlib

accept-1:
	pytest tests acceptance -v --import-mode=importlib

accept-15:
	pytest acceptance/accept-15 -v --import-mode=importlib

accept-2:
	pytest acceptance/accept-02 -v --import-mode=importlib

accept-3:
	pytest acceptance/accept-03 -v --import-mode=importlib

accept-4:
	pytest acceptance/accept-04 -v --import-mode=importlib

test:
	pytest tests -v

lint:
	ruff check usf scripts tests
	ruff format --check usf scripts tests
	mypy usf scripts tests

db-check:
	powershell -File scripts/dev_db.ps1
