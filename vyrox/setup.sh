#!/bin/sh
# One-time setup for a fresh session. Run from the vyrox folder.
set -e
python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
mkdir -p models
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  [ -s models/$f ] || curl -sL -o models/$f https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/$f
done
echo setup ok
