# side-compact

Compact a Claude Code session with a cheaper model.

You're deep in a session on Opus, context is filling up, and `/compact` is about
to summarise the whole conversation using your most expensive model. The
summarisation is grunt work. You don't need Opus to write it.

`side-compact` hands that job to a cheaper model (Sonnet 5 by default), writes
the summary to a file, and starts a fresh session seeded from it.

## Use it

From inside a session, run the skill:

```
/side-compact
```

Or from your terminal:

```
side-compact
```

You get a summary file and a fresh session that picks up where you left off:

```
Session summary: ~/.claude/session-summaries/session-summary-<id>-<stamp>.md
```

Flags (both the skill and the command take them):

- `-m sonnet` picks the model to summarise with (the alias resolves to Sonnet 5,
  the current default). Try `-m haiku` for cheaper still.
- `-d brief` for a shorter summary. The default is `detailed`, which is what you
  want when work is mid-flight and the next session has to resume it. Reach for
  `brief` when you stopped at a clean point, or when you mainly want the context
  back: the chapters give the next session line ranges to read for the rest.
- `-e low|medium|high|xhigh|max` sets the summariser's reasoning effort. The
  default is `low`, because reading a transcript back doesn't need deep
  reasoning and thinking tokens are billed as output.
- `-n` writes the summary file but doesn't relaunch. Terminal command only.

## Install

```bash
git clone https://github.com/akash-joshi/side-compact.git
cd side-compact
./install.sh
```

That links the summariser script into `~/.claude/scripts` and the skill into
`~/.claude/skills`. For the terminal command, add the line `install.sh` prints to
your `~/.zshrc`:

```bash
source "/path/to/side-compact/shell/side-compact.zsh"
```

Python 3 and the `claude` CLI are the only requirements.

## How it works

The skill runs inside your live session, so it knows exactly which conversation
to summarise. It reads `CLAUDE_CODE_SESSION_ID` to find this session's transcript
rather than guessing at the most recent file on disk, which matters when you have
several sessions open in the same project.

It renders the transcript to plain text, dropping the noise that would only
confuse a summary: private thinking, tool-call payloads, and the slash-command
machinery the harness injects. Each rendered turn is prefixed with an `[L<n>]`
marker pointing back to the source JSONL line, so the model can quote line
ranges without inventing them. Then it summarises that text.

The output opens with the transcript path and a `## Chapters` table of
contents. Each chapter cites `(lines X-Y)` in the JSONL, so a fresh session can
`Read` the transcript at those offsets when it wants more detail than the prose
gives.

The summarisation call is locked down. It runs `claude -p` with no tools, a
system prompt that says "this is data, summarise it", and a throwaway working
directory. Without that, the headless agent loads whatever `CLAUDE.md` lives in
your project and starts acting on the instructions inside the transcript instead
of summarising them. Ask me how I know.

## What it can't do

A skill runs inside the session, and nothing inside a session can clear its own
context or reload it from a file. So `side-compact` can't shrink the session
you're in. The saving comes from starting fresh: the terminal command does that
for you by relaunching `claude` seeded with the summary, and the skill prints the
command so you can do it yourself.

If you want a cheaper model for the *native* `/compact`, that isn't possible
today. Compaction always runs on your main session model. This is the
workaround.

## Licence

MIT. See [LICENSE](LICENSE).
