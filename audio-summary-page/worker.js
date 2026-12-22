// Speech to text with Whisper, inside the viewer's browser. No audio leaves the page.
import { env, AutoTokenizer, AutoProcessor, WhisperForConditionalGeneration, Tensor } from "./lib/transformers.js";

const RATE = 16000;
const here = path => new URL(path, import.meta.url).href;
// Big files are stored in parts, since one published file can hold at most 32 MB.
const FILES = {
  "onnx/encoder_model_quantized.onnx": ["model/encoder.bin"],
  "onnx/decoder_model_merged_quantized.onnx": ["model/decoder0.bin", "model/decoder1.bin"],
};
const WASM = "lib/ort-wasm-simd-threaded.wasm";
const TOTAL = 91159467; // bytes of the four files above, for the progress bar

let got = 0;
async function bytes(paths) {
  const parts = [];
  for (const path of paths) {
    const res = await fetch(here(path));
    if (!res.ok) throw new Error(`${path}: ${res.status}`);
    const reader = res.body.getReader();
    for (let r; !(r = await reader.read()).done;) {
      parts.push(r.value);
      got += r.value.length;
      postMessage({ type: "loading", value: Math.min(got / TOTAL, 1) });
    }
  }
  return new Blob(parts).arrayBuffer();
}

// Serve the library's model requests from this page's own files.
env.allowLocalModels = false;
env.useBrowserCache = false;
env.useCustomCache = true;
env.customCache = {
  async match(url) {
    const name = String(url).split("/whisper/resolve/main/")[1];
    if (!name) return undefined;
    if (FILES[name]) return new Response(await bytes(FILES[name]));
    const res = await fetch(here("model/" + name));
    return res.ok ? res : new Response(null, { status: 404 });
  },
  async put() {},
};

let ready;
async function load() {
  got = 0;
  env.backends.onnx.wasm.numThreads = 1;
  env.backends.onnx.wasm.wasmPaths = { mjs: here("lib/ort-wasm-simd-threaded.mjs"), wasm: here(WASM) };
  env.backends.onnx.wasm.wasmBinary = await bytes([WASM]);
  const tokenizer = await AutoTokenizer.from_pretrained("local/whisper");
  const processor = await AutoProcessor.from_pretrained("local/whisper");
  const model = await WhisperForConditionalGeneration.from_pretrained("local/whisper", { dtype: "q8", device: "wasm" });
  return { tokenizer, processor, model };
}

function loudness(audio, from, to) {
  let sum = 0;
  for (let i = from; i < to; i++) sum += audio[i] * audio[i];
  return Math.sqrt(sum / Math.max(to - from, 1));
}

// Whisper hears 30 seconds at a time: cut at the quietest moment from 18 to 29 seconds in.
function cutPoint(audio, start) {
  if (audio.length - start <= 29 * RATE) return audio.length;
  const step = RATE / 5;
  let best = start + 29 * RATE, quietest = Infinity;
  for (let i = start + 18 * RATE; i < start + 29 * RATE; i += step) {
    const level = loudness(audio, i, i + step);
    if (level < quietest) { quietest = level; best = i + step / 2; }
  }
  return best;
}

// The loudest fifth of a second tells whether anyone speaks in this stretch.
function silent(audio) {
  for (let i = 0; i < audio.length; i += RATE / 5)
    if (loudness(audio, i, Math.min(i + RATE / 5, audio.length)) > 0.004) return false;
  return true;
}

async function detectLanguage(model, input_features) {
  const { decoder_start_token_id: start, lang_to_id } = model.generation_config;
  const { logits } = await model({
    input_features,
    decoder_input_ids: new Tensor("int64", BigInt64Array.from([BigInt(start)]), [1, 1]),
  });
  let best = "<|en|>";
  for (const [token, id] of Object.entries(lang_to_id))
    if (logits.data[id] > logits.data[lang_to_id[best]]) best = token;
  return best.slice(2, -2);
}

onmessage = async ({ data: { audio, language } }) => {
  try {
    ready ??= load();
    const { tokenizer, processor, model } = await ready.catch(e => { ready = null; throw e; });
    postMessage({ type: "started" });
    for (let start = 0; start < audio.length;) {
      const end = cutPoint(audio, start), piece = audio.slice(start, end);
      let text = "";
      if (piece.length > RATE / 5 && !silent(piece)) {
        const { input_features } = await processor(piece);
        language ||= await detectLanguage(model, input_features);
        const ids = await model.generate({ input_features, language, task: "transcribe", max_new_tokens: 400, no_repeat_ngram_size: 6 });
        text = tokenizer.batch_decode(ids, { skip_special_tokens: true })[0].trim();
      }
      postMessage({ type: "text", start: start / RATE, text, language, value: end / audio.length });
      start = end;
    }
    postMessage({ type: "done" });
  } catch (e) {
    console.error(e);
    postMessage({ type: "error", stage: ready ? "speech" : "load", message: String(e?.message ?? e) });
  }
};
