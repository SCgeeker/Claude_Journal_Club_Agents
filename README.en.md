# Claude Lit Workflow

**Language**: [繁體中文](README.md) ｜ English

![License](https://img.shields.io/badge/license-MIT-blue) ![Python](https://img.shields.io/badge/python-3.10%2B-blue)

A Zotero-first reading workflow toolkit — highlight and comment in the Zotero reader, then turn your highlights into Markdown cards for Obsidian and similar note apps; it can also build academic slide decks from a Zotero item or from your own Zotero notes. Drive it via CLI, Zotero right-click actions, or an MCP server.

## Features

- **Highlight suggestions** — passages worth highlighting (verified verbatim against the PDF), saved as a Zotero note to consult while reading
- **Summary notes and slide decks** — build a deck from a Zotero item and save the summary as a Zotero note on it; long papers are processed in batches
- **Notes to slides** — build a deck (Markdown or PPTX) with your own Zotero notes as the only source, optionally saved back as a Zotero note; notes from several papers are each covered and compared
- **Highlights to cards** — Zotero highlights and comments → one Markdown card each (verbatim quote, page, link back), written straight into your vault
- **Zotero right-click actions** — run everything from inside Zotero via Actions & Tags, no terminal needed
- **MCP server** — exposes the tools over the Model Context Protocol; any MCP-capable LLM platform can call it (stdio + Streamable HTTP)
- **Multi-provider** — Google Gemini / OpenAI / Anthropic / Ollama / NVIDIA NIM

## Design

```text
Zotero item (PDF)
  │
  ├─► before reading: zotero-lit highlights  →  highlight suggestions (Zotero note)
  │                   slides --zotero        →  slide deck + summary note
  │
  ├─► while reading:  highlight and comment in the Zotero reader (you)
  │
  └─► after reading:  zotero-lit cards       →  Markdown cards → note app (Obsidian / ProgramVerse)
                      slides --from-note     →  slide deck from your Zotero notes
```

Cards come from the passages you highlighted and the comments you wrote; knowledge management (search, links, graphs) is handled by the note app.

## Quick Start

```bash
git clone https://github.com/SCgeeker/claude_lit_workflow.git
cd claude_lit_workflow
uv sync

cp .env.example .env   # Windows: copy .env.example .env; fill in at least one API key
uv run setup           # auto-detect available providers and show suggestions
```

Usage (`ITEM` is a Zotero item key, a `zotero://select` link or a citekey):

```bash
uv run zotero-lit highlights ITEM --note          # highlight suggestions, saved as a Zotero note
uv run slides --zotero ITEM --zotero-note         # slide deck + summary saved as a Zotero note
uv run zotero-lit cards ITEM --profile act        # highlights → vault cards
uv run slides --from-note NOTEKEY --format both   # Markdown and PPTX decks from your own Zotero note
uv run zotero-lit actions                         # generate the Zotero right-click actions import file
```

## LLM Providers

Put any provider's API key in `.env`:

| Provider | Env var | Recommended model |
|----------|---------|-------------------|
| Google Gemini | `GOOGLE_API_KEY` | gemini-2.5-flash |
| Anthropic Claude | `ANTHROPIC_API_KEY` | claude-haiku-4-5 |
| OpenAI | `OPENAI_API_KEY` | gpt-4o-mini |
| Ollama (local) | `OLLAMA_URL` | llama3.2 |
| NVIDIA NIM | `NVIDIA_API_KEY` | nvidia/nemotron-3-ultra-550b-a55b (default, verified 2026-12-13) |

`--llm-provider auto` picks an available one. NVIDIA NIM (OpenAI-compatible) is enabled with `--llm-provider nvidia`; NVIDIA retires models regularly; on a 410 error, pick another one via `NVIDIA_SLIDES_MODEL` / `NVIDIA_ZETTEL_MODEL` or `--model`.

## CLI Commands

| Command | Purpose |
|---------|---------|
| `uv run setup` | Detect LLM connectivity, show setup suggestions |
| `uv run guide` | Print the tool usage guide (paste into any LLM) |
| `uv run guide "request" --provider X` | Have a chosen LLM reply with the CLI command for your "request" |
| `uv run slides --zotero ITEM --zotero-note` | Take the PDF from Zotero, build a deck and save the summary as a Zotero note on that item |
| `uv run slides --from-note NOTE... [--zotero-note]` | Build a deck from one or more Zotero notes only (no PDF); `--zotero-note` also saves it as a Zotero note |
| `uv run zotero-lit highlights ITEM --note` | Highlight suggestions (verified verbatim against the PDF), saved as a Zotero note for the reader |
| `uv run zotero-lit cards ITEM --out <vault inbox>` | Turn your Zotero reader highlights and comments into Markdown cards |
| `uv run zotero-lit cards ITEM... --profile act` | Write cards straight into the vault's ACT layout (`{citekey}/{citekey}.md` + `cards/`) |
| `uv run zotero-lit actions` | Generate the import file for Zotero right-click actions (Actions & Tags) |
| `uv run mcp-server` | Start the MCP server (stdio; `--transport http` for Streamable HTTP) |

Full options: run `uv run <command> --help`, or `uv run guide` to print every option and style; behavior specs live in `openspec/`.

## Zotero Reading Flow

Highlight and comment in the Zotero reader first, then turn the annotations into cards. `ITEM` is a Zotero item key, a `zotero://select` link or a citekey; the PDF and citekey come straight from your local Zotero, with no `.bib` export.

1. **Before reading**: `uv run zotero-lit highlights ITEM --note` lists passages worth highlighting. Every passage is matched verbatim against the PDF and dropped if not found; saved as a child note, it shows in the reader sidebar. For an overview, `uv run slides --zotero ITEM --zotero-note` builds a slide deck and saves its summary as a note too.
2. **While reading**: highlight in the Zotero reader and write your thoughts in the annotation comment. Colors can carry meaning (e.g. yellow = claim).
3. **After reading**: `uv run zotero-lit cards ITEM --out <vault inbox> --color-label yellow=claim`. One card per annotation: verbatim quote, page, a `zotero://open-pdf` link back to the reader, and your comment, plus a `{citekey}-index.md`. Re-runs keep existing cards (`--force` overwrites); cards whose annotation was deleted in Zotero are reported, not deleted. Re-running `--zotero-note` / `--note` overwrites the previous generated note only if you have not edited it; otherwise a new note is created.

4. **After note-taking**: `uv run slides --from-note NOTE [NOTE ...]` builds a deck from the notes you wrote in Zotero (merged in the given order, keeping headings, lists and math). Notes from several papers are grouped under a source heading (author, year, title), and the deck covers and compares every paper. With `--zotero-note` the deck is also saved as a child note of the first source note's parent item (tag `claude-lit/notes-slides`; source notes are never modified and summary notes never overwritten; it overwrites its own earlier note only for the same sources and if unedited). It warns if a source note was generated by this tool and not yet edited, or if a note holds images it cannot read. To use individual PDF highlights, first turn them into a note with Zotero's "Add Note from Annotations".

**Deck format**: `slides` defaults to `comprehensive` (6–8 points per slide; lower it with `--detail`), and the last slide is content (conclusion or limitations), with no Q&A, thank-you or discussion-question pages.

**Input for summaries and decks**: `slides --zotero` shares the layout-aware extraction with highlight suggestions. References are stripped from the body text only, so figure captions and table notes placed after the body, and appendices after the references, still reach the model. The single-pass limit defaults to 120,000 characters; lower it with `--max-chars` or `SLIDES_MAX_CHARS` for models with a smaller context. Longer papers are split at page or paragraph boundaries into batches; each batch is condensed first and the results are merged into one deck or summary, with the batch count in the warnings. A batch whose condensed notes hit the model's output limit is split and redone; if any batch fails, nothing is written. Papers needing more than 6 batches (usually whole books) stop before any model call, with a suggestion to build the deck from notes instead.

PDF extraction infers the layout from page geometry: single, two and three columns are supported, full-width blocks such as the title and abstract come first, and body text flows around mid-page full-width figures. Publisher cover pages, download watermarks and manuscript line numbers are kept out of the body text. Pages whose layout cannot be determined reliably are listed in the warnings. Only PDFs with copyable text are supported: scanned PDFs (including those with an OCR text layer) and PDFs whose fonts cannot be decoded (text extracted as `(cid:N)`) are rejected with an error; watermarked drafts (Accepted Article, preprints, etc.) are processed with a warning suggesting the published version. `scripts/eval_layout.py` measures extraction quality on your own Zotero library (journal PDFs stay out of version control).

Setup: Zotero Settings → Advanced → enable "Allow other applications on this computer to communicate with Zotero". Writing notes needs a key: on Zotero 10+ run `uv run zotero-lit auth`; on older versions set `ZOTERO_API_KEY` + `ZOTERO_LIBRARY_ID` (see `.env.example`). Citekey order: Zotero's native field → `Citation Key:` in Extra → Better BibTeX → `Author-Year`. Card and index templates live in `templates/markdown/zotero_annotation_*.jinja2`.

**Vault profiles**: `--profile act` uses `config/vault_profiles.yaml` to write cards into ProgramVerse's ACT layout (path from `PROGRAMVERSE_DIR` in `.env`): a main note `{citekey}/{citekey}.md` with `concept/anno`, `conn`, `geared` and `card_count`, and cards named `cards/{citekey}-NNN.md` whose frontmatter holds the verbatim quote as `description` and the Zotero annotation key as `zotero_annotation`. Re-runs update only the card list between markers and `card_count`; new highlights get the next number and existing cards are never renumbered; fields and text you wrote stay untouched. If the main note already exists but was not created by this tool (no markers), nothing is written and an error is reported. An `ideaverse` profile writes to the `+/` inbox.

**Run from a Zotero right-click** ([Actions & Tags](https://github.com/windingwind/zotero-actions-tags) plugin) in two steps:

1. In this repo, run `uv run zotero-lit actions`. It writes `output/zotero-actions/claude-lit-actions.yml` with this machine's project location filled in (`uv` is found at run time, or set it with `--uv`).
2. In Zotero → Settings → Actions & Tags, click Import and pick that file. You get five right-click actions: summary note, highlight candidates, cards (item menu and reader menu), and notes to slides. Run "notes to slides" with Zotero notes selected; it also saves the deck as a Zotero note and the popup shows where the file was written. If the selection includes individual PDF highlights, Zotero does not run plugin actions at all; use "Add Note from Annotations" first.

Delete any actions you created by hand first, or the menu shows duplicates. After moving or updating the project, regenerate and import again; the fixed keys overwrite the old actions. The actions call the CLI with `--json` (stdout is a single line of JSON). Details, test checklist and troubleshooting: [`scripts/zotero-actions/`](scripts/zotero-actions/README.md).

## MCP Server

Any MCP-capable LLM platform (Claude Desktop / Claude Code / Cursor, etc.) can call it:

```bash
uv run mcp-server                                  # stdio (local client)
uv run mcp-server --transport http --port 8765     # Streamable HTTP (remote platforms)

# Register with Claude Code:
claude mcp add lit-workflow -- uv --directory /path/to/claude_lit_workflow run mcp-server
```

Provides 7 tools (generate_slides / generate_zettel / zotero_highlight_guide / zotero_annotation_cards / check_setup / list_options / read_output), 6 resources (templates, styles, custom requirements, sanitized settings), and 2 prompts (fully rendered prompts, both no longer developed). `generate_slides` takes `zotero_item` (an item) or `zotero_notes` (a list of note keys) as its source. Generation runs on the server-side LLM; the API key stays in the server process and is never sent over the protocol. Long-running generation emits progress notifications (set client tool timeout ≥ 360s).

## No longer developed (still available)

With Zotero as the starting point for reading and note-taking, the features below get no new features or quality fixes but keep working. Running them prints one line on stderr (stdout, `--json`, exit codes and output files are unchanged), and MCP results note it in `warnings`. Removal will be decided separately; existing cards and knowledge-base data are not affected.

| Feature | Use instead |
|---------|-------------|
| `uv run zettel` (model-generated cards from PDF / URL / knowledge base) | `uv run zotero-lit cards ITEM` (cards from your Zotero highlights) |
| `uv run slides --pdf` / `--url` / `--from-kb` / `--analyze-first` / topic only | `uv run slides --zotero ITEM` or `--from-note NOTE` |
| MCP `generate_zettel`, `zettel-prompt` | `zotero_annotation_cards` |
| MCP `slides-prompt` (errors on `zotero_item`), `generate_slides` with PDF / URL / topic | `generate_slides` with `zotero_item` or `zotero_notes` |

```bash
uv run slides --pdf paper.pdf --style teaching             # legacy source, still works
uv run zettel --pdf paper.pdf --detail comprehensive
uv run zettel --pdf paper.pdf --no-ground                  # disable verbatim grounding (on by default)
```

> **Grounding gate (zettel, on by default)**: each card's core must trace back verbatim to the source; cards that cannot be located are **erased**, and CJK cards that cannot be located are **quarantined** in `_needs_cjk_check/`. A `{card_id}.grounding.json` sidecar records provenance. Disable with `--no-ground`.

## Templates & Config (cwd Override)

The package ships a default set of templates and config (`src/claude_lit/resources/`, bundled in the wheel). At runtime resolution order is: **explicit path > `templates/` and `config/` in the current working directory > package built-in**.

- Working in the repo: edit `templates/` and `config/custom_*.md` directly — changes take effect without reinstalling.
- Installed via wheel elsewhere with no override files: the built-in defaults are used automatically.
- User customization files (`config/custom_slides.md`, `custom_zettel.md`) hold your domain terminology; `--no-custom` skips them, `--custom-file` points to another file.

## Note-App Integration (Obsidian QuickAdd)

Templater user scripts (`*_wrapper.js`) plus `workflow-config.json` let Obsidian QuickAdd trigger generation directly:

- **Program_verse** — full pipeline: slides + zettel + import + guide
- **Ideaverse_Growing** — slides only, output to the vault's `+/`

Each wrapper reads the config, collects parameters via suggesters, and calls this tool with `exec("uv run …")`, setting `PYTHONIOENCODING=utf-8` so Chinese output is not garbled.

## Citekey (Output Filenames)

Output filenames use `Author-Year` (e.g. `Barsalou-1999`). If you use Zotero or another reference manager, pass `--citekey` to set your own key directly:

```bash
uv run zettel --pdf paper.pdf --citekey Barsalou-1999
```

Without it, the key is resolved automatically from DOI / CrossRef.

## Output Layout

```text
output/
├── slides/
│   └── {citekey}_{date}.md
└── zettelkasten_notes/
    └── zettel_{citekey}_{date}_{model}/
        ├── zettel_index.md
        └── zettel_cards/{citekey}-NNN.md
```

## Tech Stack

Python 3.10+ / uv ｜ pydantic ｜ Jinja2 (prompt templates) ｜ FastMCP (MCP server) ｜ LLMs: Gemini / OpenAI / Anthropic / Ollama / NVIDIA NIM

Specs and change history live in `openspec/` (spec-driven development; specs are the source of truth for behavior).

## License

MIT License — see [LICENSE](LICENSE). Copyright (c) 2025-2026 Sau-Chin Chen.

---

**Version**: 0.12.0 ｜ **Updated**: 2026-12-13 (Zotero first: layout-aware summaries, batched long papers, notes to slides; zettel and non-Zotero sources no longer developed)
