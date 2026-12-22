"""Local web page: put in audio, get the text, a conclusion and the key points."""

import json
import os
import tempfile

from flask import Flask, Response, jsonify, request

from summarizer import SummaryError, summarize
from transcriber import transcribe

app = Flask(__name__)
# Only answer to local addresses, so other websites can't reach the app.
app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.post("/transcribe")
def transcribe_route():
    """Stream one JSON object per line: segments, then `done` or `error`."""
    upload = request.files.get("audio")
    if not upload or not upload.filename:
        return jsonify(error="Choose an audio file first."), 400

    fd, path = tempfile.mkstemp(suffix=os.path.splitext(upload.filename)[1])
    os.close(fd)
    upload.save(path)

    def events():
        try:
            for start, progress, text in transcribe(path):
                yield json.dumps({"start": start, "progress": progress, "text": text}) + "\n"
            yield json.dumps({"done": True}) + "\n"
        except Exception:
            app.logger.exception("Transcription failed")
            message = (
                "Could not transcribe this file. Check that it plays and has sound. The first "
                "run also needs internet to download the speech model. Details are in the terminal."
            )
            yield json.dumps({"error": message}) + "\n"

    response = Response(events(), mimetype="application/x-ndjson")
    response.call_on_close(lambda: os.unlink(path))
    return response


@app.post("/summarize")
def summarize_route():
    data = request.get_json()
    text = data.get("text") if isinstance(data, dict) else None
    if not isinstance(text, str) or not text.strip():
        return jsonify(error="There is no text to summarize."), 400
    try:
        return jsonify(summarize(text).model_dump())
    except SummaryError as e:
        return jsonify(error=str(e)), 502


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    print(f"Open http://127.0.0.1:{port} in your browser")
    app.run(host="127.0.0.1", port=port)
