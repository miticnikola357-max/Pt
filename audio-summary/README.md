# Audio Summary

Put in a recording and get the full text, a conclusion, the most important points and any to-dos.
It works in many languages, and the summary comes back in the language of the recording.

## Set up (once)

You need Python 3.10 or newer. In this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Then sign in to Claude, which writes the summary (paid per use):

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

## Run

```bash
python app.py
```

Open http://127.0.0.1:5000, then choose a file, drop one in, or record with the microphone.
The first recording takes longer because the speech model (about 500 MB) is downloaded.

## Settings

| Variable | Default | What it does |
|---|---|---|
| `WHISPER_MODEL` | `small` | `tiny` and `base` are faster; `medium`, `turbo` and `large-v3` are more accurate |
| `PORT` | `5000` | Change it if the port is taken (on a Mac, AirPlay often uses 5000) |

## Privacy

The audio stays on your computer. The text is sent to the Claude API to be summarized.
The model used, Claude Opus 5.6, requires 30-day data retention.

## Tests

```bash
pip install pytest && python -m pytest
```
