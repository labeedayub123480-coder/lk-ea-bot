#!/bin/bash
# usage: render_batch.sh <dir> ; renders s*.json as short, l*.json as long, skips done
cd /home/user/vyrox/pipeline; . ../.venv/bin/activate
for f in "$1"/*.json; do b=$(basename $f .json); k=short; [[ $b == l* ]] && k=long
  slug=$(python3 -c "import json;print(json.load(open('$f'))['slug'])")
  [ -f ../output/${slug}_$k/final.mp4 ] && continue
  echo "== $b $k"; python produce.py "$f" $k 2>&1 | tail -2
done; echo ALLDONE
