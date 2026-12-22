# Audio summary page

The version of the app that runs as a page in Claude, with nothing to install.
`index.html` is the page and `worker.js` turns speech into text in the browser with Whisper base.
Claude writes the summary through the page's `sample` capability, on the viewer's own account.

- `lib/`: `@huggingface/transformers` 4.3.2 (`dist/transformers.web.min.js`, with its ONNX imports
  pointed at `ort.wasm.min.mjs`) and the matching `onnxruntime-web` files.
- `model/`: `onnx-community/whisper-base`, 8-bit. The decoder is split in two because a
  published file can be at most 32 MB: `cat model/decoder0.bin model/decoder1.bin` restores it.

`lib/` and the `.bin` files are not in git; the page in Claude has them. To rebuild them:

```bash
npm i @huggingface/transformers@4.3.2 --ignore-scripts && mkdir -p lib
cp node_modules/onnxruntime-web/dist/{ort.wasm.min.mjs,ort-wasm-simd-threaded.mjs,ort-wasm-simd-threaded.wasm} lib/
sed -E 's#from"onnxruntime-(web/webgpu|common)"#from"./ort.wasm.min.mjs"#g' \
  node_modules/@huggingface/transformers/dist/transformers.web.min.js > lib/transformers.js
B=https://huggingface.co/onnx-community/whisper-base/resolve/main/onnx
curl -L -o model/encoder.bin $B/encoder_model_quantized.onnx
curl -L $B/decoder_model_merged_quantized.onnx | split -b 28000000 -d -a 1 --additional-suffix=.bin - model/decoder
```
