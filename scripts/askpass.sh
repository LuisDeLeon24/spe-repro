#!/usr/bin/env bash
case "$1" in *sername*) echo x-access-token ;; *) printf "%s" "$GITHUB_TOKEN" ;; esac
