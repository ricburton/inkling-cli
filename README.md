# inkling

A single-file terminal agent for [Inkling 2 Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini),
Thinking Machines' open-weights model, running fully locally on an Apple Silicon Mac through llama.cpp.

It is an experiment: one Python script, standard library only, that gives the model a small set of tools
and a loop that acts without confirmation prompts.

```
inkling                                  # interactive session
inkling "question or task"               # answer or do one thing, then exit
inkling -i photo.jpg "what is this?"     # include an image
inkling --computer "task"                # also see the screen, use mouse and keyboard
inkling --yes ...                        # compatibility flag; already runs without confirmations
```

## What it can do

| Tool | What it does | Asks first |
| --- | --- | --- |
| `run_shell` | run a zsh command | no |
| `write_file`, `edit_file` | create or change files | no |
| `read_file`, `list_dir` | look at files and folders | no |
| `web_search`, `fetch_url` | DuckDuckGo search, read a page as text | no |
| `screenshot`, `click`, `type_text`, `press_key`, `scroll` | screen control, `--computer` only | no |

Actions run immediately, including when stdin is closed. `--computer` enables screen control without
a startup question; `--yes` remains accepted for existing commands but is no longer needed.

The model runs on your machine. Only web searches and page fetches leave it.

## Status

- Files, shell and web: working in simple tests.
- Reading screenshots: working.
- Mouse and keyboard control: **unproven**. The one end-to-end test (clicking Calculator buttons) did not
  complete; the model fell back to AppleScript and looped. Treat `--computer` as a starting point.

## Setup

Needs macOS on Apple Silicon and Python 3. `--computer` also needs `pyobjc` (`pip install pyobjc`) and
Screen Recording plus Accessibility permission for your terminal.

Put these in one folder and point `INKLING_HOME` at it:

- `Inkling-2-Mini-IQ4_NL.gguf` and `mmproj-Inkling-2-Mini-BF16.gguf` from
  [ggml-org/Inkling-2-Mini-GGUF](https://huggingface.co/ggml-org/Inkling-2-Mini-GGUF) (about 18 GB)
- an unpacked llama.cpp macOS arm64 release new enough for the model (b12608 works), as `llama-*/llama-server`

Then:

```
export INKLING_HOME=/path/to/that/folder
ln -s "$PWD/inkling" ~/.local/bin/inkling
```

The script starts `llama-server` on port 8091 when it runs and stops it on exit. The log is at
`~/Library/Logs/inkling.log`.

## Safety

Thinking Machines' model card says Inkling 2 Mini can get stuck in reasoning loops, may delete or overwrite
files without confirmation, and may not report its work accurately. It recommends turn limits, confirmation
before destructive actions, and a sandbox. This script keeps turn limits and stop controls:

- every shell command and file change is shown and runs without waiting for approval
- 40 steps per task, and a run stops if the same step repeats four times
- real tool output is printed, so you are not relying on the model's own summary
- in `--computer` mode, pushing the pointer into the top-left corner stops it, and it refuses to type into
  the terminal it is running from

It is **not sandboxed**: it runs as you, with your access, and does not ask before acting. Screen control
still requires `--computer` and macOS permissions. Web pages are passed to the model as text and could try
to steer it. Use at your own risk.
