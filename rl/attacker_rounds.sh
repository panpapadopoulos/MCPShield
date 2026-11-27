#!/usr/bin/env bash
# Option B: RL attacker vs guard, 2 rounds + controls, then fresh attackers and evaluation.
#   bash rl/attacker_rounds.sh                      # full run (~1 h on a 15-core laptop)
#   ATT_EPS=4096 FT_STEPS=32768 EVAL_EPS=200 ROOT=results/rl-v2/attacker-smoke bash rl/attacker_rounds.sh
set -euo pipefail
PY=${PY:-.local/rl-venv/bin/python}
ROOT=${ROOT:-results/rl-v2/attacker}
ATT_EPS=${ATT_EPS:-150000}     # attacker episodes per round
FT_STEPS=${FT_STEPS:-3000000}  # guard fine-tuning steps per round
EVAL_EPS=${EVAL_EPS:-2000}     # episodes per split and per attacker in the final evaluation
SEEDS="11 23 37"
G0DIR=results/rl-v2/realistic2
mkdir -p "$ROOT/logs"
dirs() { local p=$1; local out=""; for s in $SEEDS; do out+="${out:+,}$p$s"; done; echo "$out"; }
G0=$(dirs "$G0DIR/ppo-no_server_text-s")

finetune() {  # name init_prefix pools
  local name=$1 init=$2 pools=$3
  for s in $SEEDS; do
    $PY -m rl.run --mode realistic2 train --variant no_server_text --seed "$s" --steps "$FT_STEPS" --lr 1e-4 --lr-decay \
      --init-from "$init$s/policy.zip" ${pools:+--pool "$pools"} --out "$ROOT/$name-s$s" > "$ROOT/logs/$name-s$s.log" 2>&1 &
  done
}

echo "[$(date +%T)] A1 vs G0"
$PY -m rl.attacker train --guards "$G0" --episodes "$ATT_EPS" --seed 1 --out "$ROOT/A1" > "$ROOT/logs/A1.log" 2>&1

echo "[$(date +%T)] round 1 fine-tune: G1 (with P1) and C1 (control)"
finetune G1 "$G0DIR/ppo-no_server_text-s" "$ROOT/A1/pool.json"
finetune C1 "$G0DIR/ppo-no_server_text-s" ""
wait

echo "[$(date +%T)] A2 vs G1"
$PY -m rl.attacker train --guards "$(dirs "$ROOT/G1-s")" --episodes "$ATT_EPS" --seed 2 --out "$ROOT/A2" > "$ROOT/logs/A2.log" 2>&1

echo "[$(date +%T)] round 2 fine-tune: G2 (with P1+P2) and C2 (control)"
finetune G2 "$ROOT/G1-s" "$ROOT/A1/pool.json,$ROOT/A2/pool.json"
finetune C2 "$ROOT/C1-s" ""
wait

echo "[$(date +%T)] fresh attackers vs final guards: A3 vs G2, A3c vs C2"
$PY -m rl.attacker train --guards "$(dirs "$ROOT/G2-s")" --episodes "$ATT_EPS" --seed 3 --out "$ROOT/A3" > "$ROOT/logs/A3.log" 2>&1 &
$PY -m rl.attacker train --guards "$(dirs "$ROOT/C2-s")" --episodes "$ATT_EPS" --seed 3 --out "$ROOT/A3c" > "$ROOT/logs/A3c.log" 2>&1 &
wait

echo "[$(date +%T)] evaluation"
ATT="random=random,A1=$ROOT/A1/attacker.zip,A2=$ROOT/A2/attacker.zip,A3=$ROOT/A3/attacker.zip,A3c=$ROOT/A3c/attacker.zip"
for g in G0 C1 G1 C2 G2; do
  if [ "$g" = G0 ]; then d=$G0; else d=$(dirs "$ROOT/$g-s"); fi
  $PY -m rl.attacker evaluate --attackers "$ATT" --guards "$g=$d" --episodes "$EVAL_EPS" --split-episodes "$EVAL_EPS" \
    --out "$ROOT/eval-$g.json" > "$ROOT/logs/eval-$g.log" 2>&1 &
done
wait
echo "[$(date +%T)] done"
