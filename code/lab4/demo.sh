#!/bin/bash
set -euo pipefail
question=$1
shift
runner=("$@")
show() { printf '\n【即将执行的指令】\n%s\n' "$*"; }

# 每题用独立的临时磁盘，保留实验目录里的 DISK。
show 'demo=$(mktemp -d) && cp -pRL nachos test "$demo" && cd "$demo"'
demo=$(mktemp -d)
trap 'rm -rf -- "$demo"' EXIT
cp -pRL nachos test "$demo"
cd "$demo"

run() {
    show "${runner[@]}" ./nachos "$@"
    "${runner[@]}" ./nachos "$@" > result.txt || { cat result.txt; return 1; }
    if [[ $1 == -D ]]; then
        if [[ $question == q4 ]]; then
            grep -E 'file header:|^Name:|^FileHeader contents' result.txt
        else
            sed -n '/^Name: /,/^$/p' result.txt
        fi
        grep -q '^Name: ' result.txt || { cat result.txt; return 1; }
    elif grep -Eiq "error|failed|couldn't|unable|not enough|too large|nothing to append" result.txt; then
        cat result.txt
        return 1
    fi
}

run -f
case "$question" in
    q1)
        run -cp test/big big
        run -D
        show "ls --full-time test/big"
        ls --full-time test/big
        run -ap test/small big
        run -D
        ;;
    q2)
        run -cp test/big big
        run -ap test/small big
        run -D
        show "sleep 1"
        sleep 1
        run -hap test/small big
        run -D
        show "printf '%100s' '' | tr ' ' A > hundred.in"
        printf '%100s' '' | tr ' ' A > hundred.in
        show "printf '0123456789' > ten.in"
        printf '0123456789' > ten.in
        run -cp hundred.in hundred
        run -hap ten.in hundred
        run -D
        ;;
    q3)
        run -ap test/small small
        run -nap small small2
        run -D
        show "sleep 1"
        sleep 1
        run -nap small small2
        run -D
        ;;
    q4)
        run -cp test/big big
        run -D
        show "sleep 1"
        sleep 1
        run -hap test/small big
        run -D
        ;;
    *) exit 2 ;;
esac
