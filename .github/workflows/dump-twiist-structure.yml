name: Dump twiist structure

on:
  workflow_dispatch:

jobs:
  dump:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Print package structure (no values)
        env:
          TWIIST_USERNAME: ${{ secrets.TWIIST_USERNAME }}
          TWIIST_PASSWORD: ${{ secrets.TWIIST_PASSWORD }}
        run: python dump_twiist_structure.py
