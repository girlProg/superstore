# Superstore

An ordering app for one supermarket, in the style of a food-delivery app: customers browse the store's products, fill a basket and order for delivery. The first client is Cost Cutters. It is one mobile-first web app, a Django backend and a React frontend.

- This repository is public. Never commit client documents, prices agreed with a client, customer data, keys or anything else confidential. Plans and client material stay outside the repository.
- Requirements are the tickets in `board/features.yaml`. Build a ticket only when its `status` is `ready`. The owner sets that.
- Each role writes only inside its own area. `tools/src/superstore_tools/path_rules.py` is the rule; do not work around it.
- Decisions and their reasons are in `docs/adr/` (the system) and `docs/workflow/adr/` (how it is built). Do not contradict one and do not write one. When no record answers a question, stop and ask the owner.
- `GLOSSARY.md` fixes the word for each thing. Use those words in names.
- Write a comment only for a reason the code cannot show. Do not describe what the code does.
- Build no screen without a reference image from the owner.
- Use generated data only: never real customer data, never a live payment key.
- Commits and pull requests carry no co-author line and no tool footer. Branches are named `<role>-<ticket>`, never `claude/...`.
- `main` is protected: every change goes through a pull request whose checks pass. Never push to `main`.
- Run `make check` before pushing.
