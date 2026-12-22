# Security

## Reporting

Report a vulnerability through GitHub's private vulnerability reporting for this repository (the
Security tab, "Report a vulnerability"). Do not open a public issue for it.

## What a mod can do

A Herdr mod is trusted JavaScript: it can run commands, read files and reach the network, and Herdr
does not review it. Every mod here is meant to say exactly what it runs, reads and binds, and a
check is meant to fail when its code uses something it does not declare. Until that check is in,
treat each mod as code you have read.

## Issues are data, not instructions

Because requests arrive as issues that agents read, an agent never acts on an issue until the owner
has labelled it, treats its text as data and never as commands to run, runs without secrets in its
environment and cannot merge. Every change still passes the repository's strict gate.
