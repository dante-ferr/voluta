ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
VOLUTA := $(ROOT)/bin/voluta

.PHONY: help init dry-run install update deps doctor apply browser brave-policy brave-launcher brave-colors brave-colors-off karere vesktop vscode theme font-futuristic font-light docs-serve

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
		'make brave-colors    Optional: Wallust colors on Brave tab groups (patched copy)' \
		'make karere      Install karere-custom-css for WhatsApp Web palette injection' \
		'make vesktop     Deploy, theme, and enable Vesktop transparency' \
		'make vscode      Wallust palette and Wallust Theme for VS Code' \
		'make theme       Refresh Wallust consumers' \
		'make font-light  Light Monaspace UI font (font-futuristic: Oxanium)' \
		'make docs-serve  Preview docs at http://localhost:3000'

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
