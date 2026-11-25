#!/bin/bash
# Pretends to be the simulator: records its arguments and behaves as FAKE_MODE says.
echo "$@" > out.dat; echo $$ >> out.dat; date +%s%N >> out.dat
case "$FAKE_MODE" in
  crash) exit 3;; incomplete) exit 2;; hang) sleep 100;; slow) sleep 2;;
esac
exit 0
