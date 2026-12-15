#!/bin/bash
# 15/12 (Daniele: «non deve più capitare»): un agente del deploy è rimasto 1 h 47 fermo su una shell che aspettava stdin
# (heredoc rotto -> `cat` senza input) e la API è andata in timeout. Elenca (e con --uccidi chiude) le shell degli agenti
# piu' vecchie di N minuti (default 15) il cui figlio aspetta input (cat/read/python senza argomenti) o è fermo.
MIN=${MIN:-15}; UCCIDI=0; [ "$1" = "--uccidi" ] && UCCIDI=1
ps -axo pid=,etime=,command= | grep "shell-snapshots/snapshot-zsh" | grep -v grep | while read -r pid et cmd; do
  s=$(echo "$et" | awk -F'[-:]' '{n=NF; t=$n+60*$(n-1); if(n>=3)t+=3600*$(n-2); if(n>=4)t+=86400*$(n-3); print t}')
  [ "$s" -lt $((MIN*60)) ] && continue
  for c in $(pgrep -P "$pid"); do
    cc=$(ps -o command= -p "$c")
    case "$cc" in cat|cat\ -|read*|python3|python|bash|zsh|sh) echo "BLOCCATA da ${et}: shell $pid -> figlio $c '$cc'"; [ $UCCIDI = 1 ] && kill "$c" "$pid";; esac
  done
done
