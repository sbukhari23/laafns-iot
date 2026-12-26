#!/bin/sh
# Network impairment (tc-netem) and background CPU load (stress-ng), then start the role.
if [ -n "$NETEM_DELAY_MS" ]; then
  tc qdisc add dev eth0 root netem delay "${NETEM_DELAY_MS}ms" "${NETEM_JITTER_MS:-1}ms" loss "${NETEM_LOSS_PCT:-0.5}%" \
    && echo "netem: delay=${NETEM_DELAY_MS}ms jitter=${NETEM_JITTER_MS:-1}ms loss=${NETEM_LOSS_PCT:-0.5}%" \
    || echo "WARNING: tc netem failed (need NET_ADMIN)"
fi
if [ -n "$BG_LOAD_PCT" ] && [ "$BG_LOAD_PCT" -gt 0 ]; then
  stress-ng --cpu 1 --cpu-load "$BG_LOAD_PCT" --quiet &
fi
exec python /app/"$ROLE".py
