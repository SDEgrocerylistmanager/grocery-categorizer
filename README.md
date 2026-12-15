[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE.md)

# grocery-categorizer

Business logic service of the Grocery List Manager. It is stateless: it assigns each
grocery item to a supermarket department (*Produce, Meat & Fish, Dairy, Bakery, Pantry,
Beverages, Household, Other*), groups the list by department with totals, and builds a
plain-text summary ready for Telegram. It is called by the Grocery Orchestrator.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/categorize` | Department of each item |
| POST | `/summary` | Items grouped by their saved category, totals and Telegram-ready text |
| GET | `/departments` | The 8 departments, to fill the manual category dropdown |
| GET | `/health` | Liveness probe |

The full API is in [openapi.yaml](openapi.yaml) (regenerate it with `make openapi`;
a test fails if it is out of date). The service listens on port **8003** and is meant to
stay on the internal Docker network.

```
curl -X POST localhost:8003/summary -H 'Content-Type: application/json' \
  -d '{"items": [{"name": "bananas", "quantity": 6}, {"name": "sausage"}, {"name": "milk"}]}'
```

Items can carry an optional `category`. In `/categorize`, if present it is used as is
(source `provided`), otherwise it is guessed from the name. Unknown departments are
rejected with 422. `/summary` never categorizes: it only formats the list it receives,
and items without a category are listed under `Other`.

## Intended use

The frontend has a **Categorize** button. When pressed, the orchestrator sends only the
items with no category or in `Other` to `/categorize` and stores the answers, so items in
any other department (guessed before or changed by the user) are never touched. Pressing it
again later categorizes the items added since, and retries those left in `Other` (USDA or
the model may have been unavailable). Next to each item a dropdown, filled from
`GET /departments`, lets the user fix a wrong category by hand; the new value is saved
in the database like any other. The Telegram message is built with `/summary`
from the saved categories (no guessing; items without one go under `Other`), one dashed
block per department:

```
Your grocery list

---- Produce ----
- bananas x6

---- Meat & Fish ----
- sausage x4
```

## How an item is categorized

1. Non-food (soap, shampoo, ...), drinks (juice, soda, ...) and generic words (meat, fish)
   are decided by local keyword rules.
2. Otherwise the **USDA FoodData Central** search API is queried (`Foundation` and
   `SR Legacy` datasets). Among the foods whose description matches the name, the most
   frequent USDA food category wins and is mapped to a department. Descriptions that
   start with the name are preferred ("Apples, raw"). For a single word, if none does,
   the word can appear later, because USDA often puts the general category first
   ("Squash, summer, zucchini, raw", "Nuts, almonds", "Cheese, ricotta"). Then the
   earliest part of the description wins, and the word alone beats the word in a dish
   ("Mollusks, clam" beats "Soup, clam chowder"). The singular ("mussels" → "mussel") is
   tried only when the word as written matches nothing.
3. If USDA fails, times out, has no match or no key is set, local keyword rules are used.
4. If no rule matches and `OLLAMA_URL` is set, a small local language model is asked
   through [Ollama](https://ollama.com) (British names such as "aubergine", brands, ...).
   It can only answer with one of the 8 departments. If it is not reachable it is skipped,
   and not called again for 30 seconds.
5. Otherwise the item goes to `Other`.

Each answer of `/categorize` has a `source` field: `usda`, `keyword`, `llm` or `default`
(`provided` if the caller sent the category). Answers from USDA and the model are cached in memory by name; failures are not cached.

## Configuration

Get a free key at https://fdc.nal.usda.gov/api-key-signup.html and put it in `.env`
(see `.env.example`). Never commit it: keys found in repositories are deactivated.

| Variable | Default | Meaning |
|---|---|---|
| `USDA_API_KEY` | none | Without it only the local keyword rules are used |
| `USDA_BASE_URL` | `https://api.nal.usda.gov/fdc/v1` | USDA API address |
| `USDA_TIMEOUT` | `3` | Seconds before giving up on a USDA call (retried once) |
| `OLLAMA_URL` | none | Ollama address; without it the model is never used |
| `OLLAMA_MODEL` | `llama3.2:3b` | Model to ask; download it first with `ollama pull` |
| `OLLAMA_TIMEOUT` | `20` | Seconds before giving up on the model (the first call also loads it). `grocery-deploy` sets `60` |
| `OLLAMA_NUM_THREAD` | none | CPU threads for the model; none = all the cores Ollama sees. On Apple Silicon set it to the number of performance cores (e.g. `4` on an M2): the efficiency cores slow it down |

Ollama is optional. In the full stack (`grocery-deploy`) it runs as a container and the
categorizer reaches it at `http://ollama:11434`; it can also run on the host, at
`http://host.docker.internal:11434` from Docker (on Linux the service then needs
`extra_hosts: ["host.docker.internal:host-gateway"]`).
At startup the categorizer loads the model in the background, with the same options it uses
for the questions (`OLLAMA_NUM_THREAD` included), and tries again every 10 seconds for about
10 minutes while Ollama is starting or downloading the model. So the first *Categorize* does
not wait for the loading.

## Development

```
make init                              # enable the commit message hook
pip install -r requirements-dev.txt
make test                              # the tests mock USDA and Ollama
make run                               # http://localhost:8003/docs
docker build -t grocery-categorizer .
```

CI runs the tests on every push and pull request. On `master`, if they pass, the image is
published to `ghcr.io/sdegrocerylistmanager/grocery-categorizer:latest`.

## Data source

Food data from [USDA FoodData Central](https://fdc.nal.usda.gov/) (public domain).

## Authors
- Palmieri Filippo @FilizZPalm
- Radice Lorenzo @radix54

## License
Copyright (C) 2026  Palmieri Filippo, Radice Lorenzo

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <http://www.gnu.org/licenses/>.
