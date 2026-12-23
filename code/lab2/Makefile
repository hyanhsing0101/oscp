# NOTE: this is a GNU Makefile.  You must use "gmake" rather than "make".
#
# Makefile for the threads assignment.  The threads assignment must
#  be done first!
#
# Copyright (c) 1992 The Regents of the University of California.
# All rights reserved.  See copyright.h for copyright notice and limitation 
# of liability and disclaimer of warranty provisions.

ifndef MAKEFILE_THREADS
define MAKEFILE_THREADS
yes
endef

include Makefile.local
include ../Makefile.common

endif # MAKEFILE_THREADS

# 自动建立构建目录；顺序依赖不参与链接。
$(ofiles): | $(obj_dir)
$(dfiles): | $(depends_dir)
$(program): | $(bin_dir)
$(obj_dir) $(bin_dir) $(depends_dir):
	mkdir -p $@

# x86 环境直接 make check；ARM 测试环境加 RUNNER=qemu-i386。
RUNNER ?=
.PHONY: check
check: $(program)
	python3 verify_lab2.py --runner "$(RUNNER)"

.PHONY: q1 q2 q3 q4
q1:
	@mkdir -p ../threads/$(obj_dir) ../threads/$(depends_dir) ../threads/$(bin_dir)
	@$(call demo,$(MAKE) -C ../threads)
	@$(call demo,$(RUNNER) ../threads/nachos)

q2 q3 q4: $(program)
q2:
	@$(call demo,$(RUNNER) ./nachos)
	@$(call demo,$(RUNNER) ./nachos -lab2 equal)
	@$(call demo,$(RUNNER) ./nachos -rs 7 -lab2 nonpreempt)

q3: SHELL := /bin/bash
q3: .SHELLFLAGS := -eo pipefail -c
q3:
	@$(call demo,$(RUNNER) ./nachos -d t)
	@$(call demo,$(RUNNER) ./nachos -d t -yield-all | grep -c 'Switching from thread')
	@$(call demo,$(RUNNER) ./nachos -d t | grep -c 'Switching from thread')
	@$(call demo,$(RUNNER) ./nachos -d t | grep -c 'looped')

q4:
	@$(call demo,$(RUNNER) ./nachos -lab2 boundary)

demo = printf '\n【即将执行的指令】\n%s\n' "$(strip $(1))"; $(1)
