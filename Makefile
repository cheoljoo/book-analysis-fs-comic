CORP ?= 005930 000660 352820

.PHONY: report test
report:
	uv run python src/main.py $(CORP)
test:
	uv run python -m unittest discover -s tests -v
