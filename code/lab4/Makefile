# NOTE: this is a GNU Makefile.  You must use "gmake" rather than "make".
#
# Makefile for the file system assignment
#    Defines set up assuming multiprogramming and virtual memory done first.
#    If not, use the "bare bones"  defines below. 
#
# Copyright (c) 1992 The Regents of the University of California.
# All rights reserved.  See copyright.h for copyright notice and limitation 
# of liability and disclaimer of warranty provisions.

ifndef MAKEFILE_FILESYS
define MAKEFILE_FILESYS
yes
endef

# You can re-order the assignments.  If filesys comes before userprog, 
# just re-order and comment the includes below as appropriate.

include ../threads/Makefile.local
include ../lab4/Makefile.local
#include ../userprog/Makefile.local
include ../filesys/Makefile.local

include ../Makefile.common

endif # MAKEFILE_FILESYS

$(ofiles): | $(obj_dir)
$(dfiles): | $(depends_dir)
$(program): | $(bin_dir)
$(obj_dir) $(bin_dir) $(depends_dir):
	mkdir -p $@

RUNNER ?=
.PHONY: check
check: $(program)
	python3 verify_lab4.py --runner "$(RUNNER)"

.PHONY: q1 q2 q3 q4
q1 q2 q3 q4: $(program)
	@bash demo.sh $@ $(RUNNER)
