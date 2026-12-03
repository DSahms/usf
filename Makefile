.PHONY: accept-0 accept-1 accept-11 accept-12 accept-13 accept-13c accept-14 accept-15 accept-2 accept-3 accept-4 accept-5 accept-6 accept-7a accept-7b test lint db-check

accept-0:
	python -m pytest acceptance/accept-00 -v --import-mode=importlib

accept-1:
	python -m pytest tests acceptance -v --import-mode=importlib

accept-15:
	python -m pytest acceptance/accept-15 -v --import-mode=importlib

accept-2:
	python -m pytest acceptance/accept-02 -v --import-mode=importlib

accept-3:
	python -m pytest acceptance/accept-03 -v --import-mode=importlib

accept-4:
	python -m pytest acceptance/accept-04 -v --import-mode=importlib

accept-5:
	python -m pytest acceptance/accept-05 -v --import-mode=importlib

accept-6:
	python -m pytest acceptance/accept-06 -v --import-mode=importlib

accept-7a:
	python -m pytest acceptance/accept-07a -v --import-mode=importlib

accept-7b:
	python -m pytest acceptance/accept-07b -v --import-mode=importlib

accept-7.5:
	python -m pytest acceptance/accept-07-5 -v --import-mode=importlib

test:
	pytest tests -v

lint:
	ruff check usf scripts tests
	ruff format --check usf scripts tests
	mypy usf scripts tests

db-check:
	powershell -File scripts/dev_db.ps1

accept-8:
	python -m pytest acceptance/accept-08 --import-mode=importlib -q

accept-9:
	python -m pytest acceptance/accept-09 -v --import-mode=importlib

accept-10:
	python -m pytest acceptance/accept-10 -v --import-mode=importlib

accept-11:
	python -m pytest acceptance/accept-11 -v --import-mode=importlib

accept-12:
	python -m pytest acceptance/accept-12 -v --import-mode=importlib

accept-13:
	python -m pytest acceptance/accept-13 -v --import-mode=importlib

accept-13c:
	python -m pytest acceptance/accept-13c -v --import-mode=importlib

accept-14:
	python -m pytest acceptance/accept-14 -v --import-mode=importlib
