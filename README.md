# Superstore

Online ordering for a single supermarket, in the style of a food-delivery app. Customers see what the store has on its shelves, fill a basket, pay and follow their order to the door. It is one mobile-first web app: a Django backend and a React frontend.

## Why it exists

Many supermarkets have no up-to-date website. An order is placed by sending a list over WhatsApp, or through a courier app whose rider then messages the customer from the aisle. A typical order goes like this:

1. The shopper reaches the shelf and finds an item is finished. They send a photo of something else and wait for the customer to reply.
2. The customer says no and asks for a refund. The shopper reads the reply as "cancel the order", and the conversation turns into an argument.
3. The shopper offers a "replacement" that has nothing to do with what was ordered, priced in a chat message ("Big 700, Small 200").
4. A friendly sign-off is misread as a product name, and the customer is offered a product they never asked for.

Every step depends on someone typing, reading and answering in real time, in free text, while the order waits. Nothing records what was agreed: what was out of stock, what was swapped, what was removed or what is owed back.

## What it is for

Superstore replaces that chat with the store's own app:

- **The shelf, online.** Customers browse the store's own products with prices and availability that the store keeps current, so fewer items are found missing at the shelf.
- **Decided up front, not in a chat.** For each item the customer says what should happen if it is missing, so the shopper does not have to ask.
- **Choices, not messages.** When the shopper does need an answer, the customer gets a clear choice with the product, its photo and its price, and answers with one tap.
- **The money is always clear.** Removed items and price differences are worked out by the system and shown on the order, not negotiated.
- **One record.** The store, the shopper and the customer all see the same order and its status, from basket to doorstep.

These are the aims. Each feature is defined with the owner as a ticket in `board/features.yaml` before it is built, and the details are settled there.

## What is here

| Path | Holds |
|---|---|
| `board/features.yaml` | The feature map: every ticket, its requirement, its risk level and whether it is ready to build |
| `backend/` | The Django project: the API, the admin and background jobs |
| `frontend/` | The React app. `src/api/schema.d.ts` is generated from the backend; do not edit it |
| `compose.yml` | Postgres 18 and Redis for a developer's machine |
| `deploy/`, `compose.openship.yml`, `openship.json` | Staging on Openship; `deploy/README.md` explains them |
| `docs/adr/` | Decisions about the system, each with its reason |
| `docs/workflow/adr/` | Decisions about how the system is built |
| `tools/` | Repository tooling: the feature-map validator and the path rules |
| `.github/workflows/` | The checks that run on every pull request and on `main` |

## Running it

It needs [uv](https://docs.astral.sh/uv/), Node 26 (`frontend/.nvmrc`) and Docker. Django and Vite run directly on your machine; only Postgres and Redis run in Docker.

```sh
cp backend/.env.example backend/.env
make up        # start Postgres and Redis
make migrate
make run       # the backend, http://localhost:8050
make web       # the frontend's dev server
```

| Address | Serves |
|---|---|
| `/healthz/` | Whether the database and Redis answer |
| `/api/v1/docs/` | The API documentation, for superusers |
| The value of `DJANGO_ADMIN_PATH` | Django's admin, for superusers |

`make worker` starts the background-job worker. `make down` stops Postgres and Redis. After changing the API, run `make api-types` to regenerate the frontend's types.

## Checks

```sh
make check
```

This runs the linter, the type checker and the tests for the tools, the backend and the frontend, the feature-map validator, a check that every model change has a migration, Django's deployment check against the production settings, the frontend build (with accessibility lint rules), a check that the frontend's API types match the backend, and the browser tests. The backend's tests run the role tests in `tests/` (the acceptance and challenge tests) as well as the backend's own, and they need `make up` first.

The browser tests are the role tests that drive a real browser. [Playwright](https://playwright.dev/python/) runs Chromium on a phone-sized screen, 360 px wide, that takes taps. A test asks for Playwright's `page`, fills the database through the models, then opens a screen by its address: the backend and the built shop answer on one address, so the shop's screens and the admin's sign-in are both reachable. A test fails when a screen it opens throws a script error, fails to load its code or gets a server error from the backend, whatever the test itself checks. `make browser-check` builds the shop, downloads the browser the first time and runs only these tests; `make backend-test` leaves them out. In the pipeline they run in the Backend check, and a failed test's screenshot and trace are kept with the run.

## How work is done

Work is tracked as tickets in `board/features.yaml`. A ticket is built only once its `status` is `ready`.

`main` is protected: every change arrives through a pull request whose checks pass. A pull request belongs to one role, named in its branch (`build-FR-07`), and may change only that role's files. `tools/src/superstore_tools/path_rules.py` defines the areas.

| Role | May change |
|---|---|
| `spec` | `tests/acceptance/`, `tests/rules/` |
| `build` | `backend/`, `frontend/` |
| `challenge` | `tests/challenge/`, by adding files only |
| `ticket` | `board/features.yaml` |

The pipeline, the tools and the deployment files are changed by the repository owner only.
