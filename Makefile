ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
VOLUTA := $(ROOT)/bin/voluta
# Arch python-pillow lives in the system Python; Homebrew/Conda python3 on PATH often lacks it.
PYTHON := /usr/bin/python3
QMLFORMAT ?= /usr/lib/qt6/bin/qmlformat

.PHONY: help init dry-run install update deps doctor apply browser brave-policy brave-launcher brave-colors brave-colors-off karere vesktop vscode bb theme font-futuristic font-light docs-serve preview-login test syntax check

help:
	@printf '%s\n' \
		'make init        Create personal settings' \
		'make dry-run     Preview install' \
		'make install     Install Voluta' \
		'make update      Deploy the current checkout' \
		'make deps        Install or repair dependencies' \
		'make doctor      Check the installation' \
		'make apply       Activate enabled integrations' \
		'make browser     Enable Brave/Prismwing/Gallery publishing' \
		'make brave-policy    Optional: hide Brave Rewards, Wallet, VPN and Leo (sudo)' \
		'make brave-launcher  Optional: Voluta Brave entry with extensions preloaded' \
		'make brave-colors    Optional: patched Brave: Wallust tab groups, short vertical tabs' \
		'make karere      Install karere-custom-css for WhatsApp Web palette injection' \
		'make vesktop     Deploy, theme, and enable Vesktop transparency' \
		'make vscode      Wallust palette and Wallust Theme for VS Code' \
		'make bb          Deploy, theme, and activate the Voluta palette in bb' \
		'make theme       Refresh Wallust consumers' \
		'make font-light  Light Monaspace UI font (font-futuristic: Oxanium)' \
		'make docs-serve  Preview docs at http://localhost:3000' \
		'make preview-login  Open the login/lock screen in a window' \
		'make test        Run the unit tests (system Python)' \
		'make check       Syntax checks (shell, Python, Lua, QML) and tests'

init:
	$(VOLUTA) init

dry-run:
	$(VOLUTA) install --dry-run

install:
	$(VOLUTA) install

update:
	$(VOLUTA) update

deps:
	$(VOLUTA) deps

doctor:
	$(VOLUTA) doctor

apply:
	$(VOLUTA) apply

browser:
	$(VOLUTA) browser

brave-policy:
	$(VOLUTA) brave-policy

brave-launcher:
	$(VOLUTA) brave-launcher

brave-colors:
	@python3 $(ROOT)/brave/groups.py prepare
	@python3 $(ROOT)/brave/groups.py install

brave-colors-off:
	@python3 $(ROOT)/brave/groups.py uninstall

karere:
	$(VOLUTA) karere

vesktop:
	$(VOLUTA) vesktop

vscode:
	$(VOLUTA) vscode

bb:
	$(VOLUTA) bb

theme:
	$(VOLUTA) theme refresh

docs-serve:
	@command -v mdbook >/dev/null || { \
		echo 'mdBook is not installed. Install from https://github.com/rust-lang/mdBook/releases or with cargo install mdbook' >&2; \
		exit 1; \
	}
	@echo 'Documentation server at http://localhost:3000'
	mdbook serve $(ROOT)/docs

font-futuristic:
	$(VOLUTA) font futuristic

font-light:
	$(VOLUTA) font light

preview-login:
	$(ROOT)/tools/preview-login.sh

# Both suites always run; the target fails if either does.
test:
	@cd $(ROOT) && status=0; \
	$(PYTHON) -m unittest discover -s tests || status=1; \
	$(PYTHON) -m unittest discover -s hypr/scripts/tests || status=1; \
	exit $$status

# Parse-only checks over tracked files; qmlformat fails on QML syntax errors.
syntax:
	@cd $(ROOT) && status=0; \
	for file in $$(git ls-files '*.sh'); do \
		if head -n1 "$$file" | grep -q bash; then bash -n "$$file"; else sh -n "$$file"; fi || status=1; \
	done; \
	$(PYTHON) -m compileall -q $$(git ls-files '*.py') >/dev/null || status=1; \
	for file in $$(git ls-files '*.lua'); do luac -p "$$file" || status=1; done; \
	for file in $$(git ls-files '*.qml'); do $(QMLFORMAT) "$$file" >/dev/null || { echo "QML syntax: $$file" >&2; status=1; }; done; \
	if [ $$status -eq 0 ]; then echo 'Syntax checks passed'; else exit 1; fi

check: syntax test
